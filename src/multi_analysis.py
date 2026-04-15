"""
多指标和多科室聚合分析模块
支持同时分析多个感染类型（UTI/CLABSI/VAP）和多个科室，计算各科室综合SPC状态，生成告警汇总
"""
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from collections import defaultdict

from .data_models import InfectionMetric, MetricType
from .spc_engine import ControlChartResult, run_spc_analysis, WERuleViolation


@dataclass
class DepartmentMetricResult:
    """
    单个科室单指标SPC结果

    Attributes:
        department: 科室名称
        metric_type: 感染类型
        spc_result: SPC分析结果
    """
    department: str
    metric_type: MetricType
    spc_result: ControlChartResult


@dataclass
class DepartmentSPCReport:
    """
    科室SPC综合报告

     Attributes:
        department: 科室名称
        metric_results: 各感染类型的SPC结果字典
        total_violations: 总UCL/LCL违规数
        total_rules_violations: 总Western Electric规则违反数
        risk_score: 综合风险评分（0-100）
    """
    department: str
    metric_results: Dict[MetricType, DepartmentMetricResult] = field(default_factory=dict)
    total_violations: int = 0
    total_rules_violations: int = 0
    risk_score: float = 0.0

    def compute_all_metrics(self, metrics: List[InfectionMetric], window_size: int = 5) -> None:
        """
        对该科室所有感染类型计算SPC

        Args:
            metrics: 该科室的所有院感指标数据（按日期排序）
            window_size: SPC窗口大小
        """
        # 按感染类型分组
        metrics_by_type: Dict[MetricType, List[InfectionMetric]] = defaultdict(list)
        for m in metrics:
            if m.department == self.department:
                metrics_by_type[m.metric_type].append(m)

        # 对每种感染类型运行SPC分析
        for metric_type, type_metrics in metrics_by_type.items():
            if len(type_metrics) >= window_size:
                spc_result = run_spc_analysis(type_metrics, window_size=window_size)
                self.metric_results[metric_type] = DepartmentMetricResult(
                    department=self.department,
                    metric_type=metric_type,
                    spc_result=spc_result
                )

    def aggregate_alerts(self) -> Tuple[int, int]:
        """
        汇总所有violations和规则违反

        Returns:
            (total_violations, total_rules_violations) 元组
        """
        self.total_violations = 0
        self.total_rules_violations = 0

        for result in self.metric_results.values():
            self.total_violations += len(result.spc_result.violation_indices)
            self.total_rules_violations += len(result.spc_result.rules_violations)

        return self.total_violations, self.total_rules_violations

    def get_risk_score(self) -> float:
        """
        基于violation数量和严重程度计算风险评分（0-100）

        计算方法：
        - 每个UCL/LCL violation: 10分
        - 每个Western Electric规则违反: 5分
        - 最高不超过100分
        - 如果某指标数据不足无法计算SPC，该指标按正常处理（不加不减）

        Returns:
            风险评分（0-100）
        """
        # 计算基本分数
        violation_score = self.total_violations * 10
        rules_score = self.total_rules_violations * 5

        # 检查是否有CRITICAL级别的违规（超过UCL超过50%）
        critical_bonus = 0
        for result in self.metric_results.values():
            if result.spc_result.violation_indices:
                # 计算距离控制限的偏离程度
                range_val = result.spc_result.ucl - result.spc_result.lcl
                for val in result.spc_result.violation_values:
                    if val > result.spc_result.ucl:
                        excess = (val - result.spc_result.ucl) / range_val * 100
                        if excess > 50:
                            critical_bonus = max(critical_bonus, 20)

        raw_score = float(violation_score + rules_score + critical_bonus)
        self.risk_score = min(100.0, raw_score)
        return self.risk_score

    def get_top_violation_type(self) -> Optional[Tuple[MetricType, int]]:
        """
        获取违规最多的感染类型

        Returns:
            (MetricType, violation_count) 或 None
        """
        if not self.metric_results:
            return None

        max_type = None
        max_count = 0
        for metric_type, result in self.metric_results.items():
            count = len(result.spc_result.violation_indices) + len(result.spc_result.rules_violations)
            if count > max_count:
                max_count = count
                max_type = metric_type

        if max_type and max_count > 0:
            return (max_type, max_count)
        return None

    def to_dict(self) -> Dict:
        """转换为字典便于序列化"""
        return {
            "department": self.department,
            "total_violations": self.total_violations,
            "total_rules_violations": self.total_rules_violations,
            "risk_score": self.risk_score,
            "metric_results": {
                mt.value: {
                    "violations": len(res.spc_result.violation_indices),
                    "rules_violations": len(res.spc_result.rules_violations),
                    "overall_mean": res.spc_result.overall_mean,
                    "ucl": res.spc_result.ucl,
                    "lcl": res.spc_result.lcl,
                }
                for mt, res in self.metric_results.items()
            },
            "top_violation_type": (
                self.get_top_violation_type()[0].value,
                self.get_top_violation_type()[1]
            ) if self.get_top_violation_type() else None
        }


class MetricsOverview:
    """
    全院SPC概览

    对所有科室+所有指标批量运行SPC，生成汇总数据
    """

    def __init__(self, window_size: int = 5):
        """
        Args:
            window_size: SPC窗口大小
        """
        self.window_size = window_size
        self.overview_data: Dict[str, Dict[MetricType, DepartmentMetricResult]] = {}
        self.department_reports: Dict[str, DepartmentSPCReport] = {}
        self._departments: List[str] = []

    def compute_all(self, metrics: List[InfectionMetric]) -> None:
        """
        对所有科室+所有指标批量运行SPC

        Args:
            metrics: 全部院感指标数据（按日期排序）
        """
        # 提取所有科室
        self._departments = list(set(m.department for m in metrics))

        # 对每个科室生成综合报告
        for dept in self._departments:
            dept_metrics = [m for m in metrics if m.department == dept]
            dept_report = DepartmentSPCReport(department=dept)
            dept_report.compute_all_metrics(dept_metrics, window_size=self.window_size)
            dept_report.aggregate_alerts()
            dept_report.get_risk_score()
            self.department_reports[dept] = dept_report

            # 构建 overview_data
            self.overview_data[dept] = dept_report.metric_results

    def get_top_risk_departments(self, n: int = 5) -> List[DepartmentSPCReport]:
        """
        获取风险评分最高的N个科室

        Args:
            n: 返回数量

        Returns:
            按风险评分降序排列的DepartmentSPCReport列表
        """
        sorted_reports = sorted(
            self.department_reports.values(),
            key=lambda r: r.risk_score,
            reverse=True
        )
        return sorted_reports[:n]

    def get_all_departments(self) -> List[str]:
        """获取所有科室名称列表"""
        return self._departments

    def get_department_report(self, department: str) -> Optional[DepartmentSPCReport]:
        """
        获取指定科室的报告

        Args:
            department: 科室名称

        Returns:
            DepartmentSPCReport 或 None
        """
        return self.department_reports.get(department)

    def get_summary_stats(self) -> Dict:
        """
        获取汇总统计信息

        Returns:
            包含总科室数、总告警数、平均风险评分等统计信息的字典
        """
        if not self.department_reports:
            return {
                "total_departments": 0,
                "total_violations": 0,
                "total_rules_violations": 0,
                "avg_risk_score": 0.0,
                "max_risk_score": 0.0,
                "departments_with_alerts": 0
            }

        total_violations = sum(r.total_violations for r in self.department_reports.values())
        total_rules = sum(r.total_rules_violations for r in self.department_reports.values())
        risk_scores = [r.risk_score for r in self.department_reports.values()]
        departments_with_alerts = sum(
            1 for r in self.department_reports.values()
            if r.total_violations > 0 or r.total_rules_violations > 0
        )

        return {
            "total_departments": len(self.department_reports),
            "total_violations": total_violations,
            "total_rules_violations": total_rules,
            "avg_risk_score": round(sum(risk_scores) / len(risk_scores), 2),
            "max_risk_score": max(risk_scores),
            "departments_with_alerts": departments_with_alerts
        }

    def get_risk_matrix(self) -> Dict[str, Dict[str, float]]:
        """
        获取科室×感染类型风险评分矩阵

        Returns:
            {科室: {感染类型: 风险评分}} 的嵌套字典
        """
        matrix = {}
        for dept, metric_results in self.overview_data.items():
            matrix[dept] = {}
            for metric_type, result in metric_results.items():
                # 风险评分 = violation数*10 + rules数*5，最高100
                score = min(100, len(result.spc_result.violation_indices) * 10 +
                           len(result.spc_result.rules_violations) * 5)
                matrix[dept][metric_type.value] = score
        return matrix

    def to_dict(self) -> Dict:
        """转换为字典便于序列化"""
        return {
            "window_size": self.window_size,
            "departments": self._departments,
            "summary_stats": self.get_summary_stats(),
            "top_risk_departments": [
                r.to_dict() for r in self.get_top_risk_departments(5)
            ],
            "risk_matrix": self.get_risk_matrix()
        }