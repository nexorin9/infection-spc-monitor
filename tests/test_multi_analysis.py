"""
多指标和多科室聚合分析模块测试
"""
import pytest
from datetime import date, timedelta
from collections import defaultdict

from src.data_models import InfectionMetric, MetricType
from src.multi_analysis import (
    DepartmentSPCReport,
    DepartmentMetricResult,
    MetricsOverview
)


def generate_test_metrics(
    departments: list,
    months: int = 12,
    base_rate: float = 5.0,
    seed: int = 42
) -> list:
    """
    生成测试用合成数据

    Args:
        departments: 科室列表
        months: 月份数
        base_rate: 基础发生率（‰）
        seed: 随机种子

    Returns:
        InfectionMetric 列表
    """
    import random
    random.seed(seed)

    metrics = []
    start_date = date(2024, 1, 1)

    for dept in departments:
        for month in range(months):
            for metric_type in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                # 基础发生率
                rate = base_rate + random.uniform(-1, 1)
                # 住院患者日数
                patient_days = random.randint(800, 1500)
                # 计算病例数
                cases = int(rate * patient_days / 1000)

                metrics.append(InfectionMetric(
                    department=dept,
                    metric_type=metric_type,
                    date=start_date + timedelta(days=30 * month),
                    cases=cases,
                    patient_days=patient_days,
                    rate=round(rate, 4)
                ))

    return metrics


def generate_metrics_with_outbreak(
    departments: list,
    outbreak_dept: str,
    outbreak_type: MetricType,
    outbreak_start: int = 5,
    outbreak_duration: int = 3,
    seed: int = 42
) -> list:
    """
    生成带有暴发场景的测试数据

    Args:
        departments: 科室列表
        outbreak_dept: 暴发科室
        outbreak_type: 暴发感染类型
        outbreak_start: 暴发起始月（0索引）
        outbreak_duration: 暴发持续月数
        seed: 随机种子

    Returns:
        InfectionMetric 列表
    """
    import random
    random.seed(seed)

    metrics = []
    start_date = date(2024, 1, 1)

    for dept in departments:
        for month in range(12):
            for metric_type in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                # 基础发生率
                rate = 5.0 + random.uniform(-1, 1)

                # 如果是暴发科室+暴发类型，注入暴发
                if dept == outbreak_dept and metric_type == outbreak_type:
                    if outbreak_start <= month < outbreak_start + outbreak_duration:
                        rate = rate * 3  # 发生率翻3倍

                patient_days = random.randint(800, 1500)
                cases = int(rate * patient_days / 1000)

                metrics.append(InfectionMetric(
                    department=dept,
                    metric_type=metric_type,
                    date=start_date + timedelta(days=30 * month),
                    cases=cases,
                    patient_days=patient_days,
                    rate=round(rate, 4)
                ))

    return metrics


class TestDepartmentSPCReport:
    """DepartmentSPCReport 类测试"""

    def test_compute_all_metrics(self):
        """测试对科室所有感染类型计算SPC"""
        departments = ["ICU", "神外"]
        metrics = generate_test_metrics(departments, months=12)

        report = DepartmentSPCReport(department="ICU")
        report.compute_all_metrics(metrics, window_size=5)

        # ICU 应该有 UTI, CLABSI, VAP 三个指标的结果
        assert len(report.metric_results) == 3
        assert MetricType.UTI in report.metric_results
        assert MetricType.CLABSI in report.metric_results
        assert MetricType.VAP in report.metric_results

        # 每个结果应该有 SPC 结果
        for mt, result in report.metric_results.items():
            assert isinstance(result, DepartmentMetricResult)
            assert result.department == "ICU"
            assert result.metric_type == mt
            assert hasattr(result.spc_result, 'overall_mean')
            assert hasattr(result.spc_result, 'ucl')
            assert hasattr(result.spc_result, 'lcl')

    def test_aggregate_alerts(self):
        """测试告警汇总"""
        departments = ["ICU"]
        metrics = generate_test_metrics(departments, months=12, seed=123)

        report = DepartmentSPCReport(department="ICU")
        report.compute_all_metrics(metrics, window_size=5)
        total_violations, total_rules = report.aggregate_alerts()

        assert isinstance(total_violations, int)
        assert isinstance(total_rules, int)
        assert total_violations >= 0
        assert total_rules >= 0

    def test_get_risk_score(self):
        """测试风险评分计算"""
        departments = ["ICU", "神外"]
        metrics = generate_test_metrics(departments, months=12)

        report = DepartmentSPCReport(department="ICU")
        report.compute_all_metrics(metrics, window_size=5)
        report.aggregate_alerts()
        risk_score = report.get_risk_score()

        assert 0 <= risk_score <= 100
        assert isinstance(risk_score, float)

    def test_risk_score_with_outbreak(self):
        """测试暴发数据应该有更高的风险评分"""
        departments = ["ICU", "普通外科"]

        # 普通数据
        normal_metrics = generate_test_metrics(["普通外科"], months=12, seed=100)
        normal_report = DepartmentSPCReport(department="普通外科")
        normal_report.compute_all_metrics(normal_metrics, window_size=5)
        normal_report.aggregate_alerts()
        normal_score = normal_report.get_risk_score()

        # 暴发数据
        outbreak_metrics = generate_metrics_with_outbreak(
            ["ICU"], "ICU", MetricType.VAP, outbreak_start=5, outbreak_duration=3, seed=100
        )
        outbreak_report = DepartmentSPCReport(department="ICU")
        outbreak_report.compute_all_metrics(outbreak_metrics, window_size=5)
        outbreak_report.aggregate_alerts()
        outbreak_score = outbreak_report.get_risk_score()

        # 暴发场景应该有更高的风险评分
        assert outbreak_score >= normal_score

    def test_get_top_violation_type(self):
        """测试获取违规最多的感染类型"""
        departments = ["ICU"]
        metrics = generate_test_metrics(departments, months=12)

        report = DepartmentSPCReport(department="ICU")
        report.compute_all_metrics(metrics, window_size=5)
        report.aggregate_alerts()

        top_type = report.get_top_violation_type()
        # 可能返回 None（如果没有任何违规）或元组
        if top_type is not None:
            assert isinstance(top_type[0], MetricType)
            assert isinstance(top_type[1], int)
            assert top_type[1] >= 0

    def test_to_dict(self):
        """测试转换为字典"""
        departments = ["ICU"]
        metrics = generate_test_metrics(departments, months=12)

        report = DepartmentSPCReport(department="ICU")
        report.compute_all_metrics(metrics, window_size=5)
        report.aggregate_alerts()
        report.get_risk_score()

        report_dict = report.to_dict()

        assert isinstance(report_dict, dict)
        assert report_dict["department"] == "ICU"
        assert "total_violations" in report_dict
        assert "total_rules_violations" in report_dict
        assert "risk_score" in report_dict
        assert "metric_results" in report_dict


class TestMetricsOverview:
    """MetricsOverview 类测试"""

    def test_compute_all_single_department(self):
        """测试单个科室的全量计算"""
        metrics = generate_test_metrics(["ICU"], months=12)

        overview = MetricsOverview(window_size=5)
        overview.compute_all(metrics)

        assert "ICU" in overview.overview_data
        assert "ICU" in overview.department_reports
        assert len(overview.overview_data["ICU"]) == 3  # UTI, CLABSI, VAP

    def test_compute_all_multiple_departments(self):
        """测试多科室全量计算"""
        departments = ["ICU", "神外", "呼吸科", "泌尿科"]
        metrics = generate_test_metrics(departments, months=12)

        overview = MetricsOverview(window_size=5)
        overview.compute_all(metrics)

        assert len(overview.department_reports) == 4
        assert len(overview.overview_data) == 4

        for dept in departments:
            assert dept in overview.department_reports
            assert dept in overview.overview_data

    def test_get_top_risk_departments(self):
        """测试获取高风险科室"""
        departments = ["ICU", "神外", "呼吸科"]
        metrics = generate_metrics_with_outbreak(
            departments, "ICU", MetricType.VAP, outbreak_start=5, outbreak_duration=3, seed=100
        )

        overview = MetricsOverview(window_size=5)
        overview.compute_all(metrics)

        top_depts = overview.get_top_risk_departments(n=2)

        assert len(top_depts) <= 2
        # 验证返回的是 DepartmentSPCReport 对象
        for report in top_depts:
            assert isinstance(report, DepartmentSPCReport)

        # 验证按风险评分降序排列
        if len(top_depts) >= 2:
            assert top_depts[0].risk_score >= top_depts[1].risk_score

    def test_get_all_departments(self):
        """测试获取所有科室"""
        departments = ["ICU", "神外", "呼吸科"]
        metrics = generate_test_metrics(departments, months=12)

        overview = MetricsOverview(window_size=5)
        overview.compute_all(metrics)

        all_depts = overview.get_all_departments()
        assert len(all_depts) == 3
        for dept in departments:
            assert dept in all_depts

    def test_get_department_report(self):
        """测试获取指定科室报告"""
        departments = ["ICU", "神外"]
        metrics = generate_test_metrics(departments, months=12)

        overview = MetricsOverview(window_size=5)
        overview.compute_all(metrics)

        icu_report = overview.get_department_report("ICU")
        assert icu_report is not None
        assert icu_report.department == "ICU"

        # 不存在的科室应返回 None
        nonexistent = overview.get_department_report("不存在的科室")
        assert nonexistent is None

    def test_get_summary_stats(self):
        """测试汇总统计"""
        departments = ["ICU", "神外", "呼吸科"]
        metrics = generate_test_metrics(departments, months=12, seed=42)

        overview = MetricsOverview(window_size=5)
        overview.compute_all(metrics)

        stats = overview.get_summary_stats()

        assert isinstance(stats, dict)
        assert stats["total_departments"] == 3
        assert "total_violations" in stats
        assert "total_rules_violations" in stats
        assert "avg_risk_score" in stats
        assert "max_risk_score" in stats
        assert "departments_with_alerts" in stats
        assert 0 <= stats["avg_risk_score"] <= 100
        assert 0 <= stats["max_risk_score"] <= 100

    def test_get_risk_matrix(self):
        """测试风险矩阵"""
        departments = ["ICU", "神外"]
        metrics = generate_test_metrics(departments, months=12)

        overview = MetricsOverview(window_size=5)
        overview.compute_all(metrics)

        matrix = overview.get_risk_matrix()

        assert isinstance(matrix, dict)
        for dept in departments:
            assert dept in matrix
            assert isinstance(matrix[dept], dict)
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                assert mt.value in matrix[dept]
                assert 0 <= matrix[dept][mt.value] <= 100

    def test_to_dict(self):
        """测试完整对象序列化为字典"""
        departments = ["ICU", "神外"]
        metrics = generate_test_metrics(departments, months=12, seed=42)

        overview = MetricsOverview(window_size=5)
        overview.compute_all(metrics)

        overview_dict = overview.to_dict()

        assert isinstance(overview_dict, dict)
        assert overview_dict["window_size"] == 5
        assert "departments" in overview_dict
        assert "summary_stats" in overview_dict
        assert "top_risk_departments" in overview_dict
        assert "risk_matrix" in overview_dict

    def test_empty_metrics(self):
        """测试空数据"""
        overview = MetricsOverview(window_size=5)
        overview.compute_all([])

        assert len(overview.department_reports) == 0
        assert len(overview.overview_data) == 0

        stats = overview.get_summary_stats()
        assert stats["total_departments"] == 0
        assert stats["total_violations"] == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])