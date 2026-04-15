"""
合成数据生成器
生成正常院感指标时间序列，并支持注入漂移/暴发模式用于测试SPC检测能力
"""
import csv
import random
from datetime import date
from pathlib import Path
from typing import List, Optional

from src.data_models import InfectionMetric, MetricType, Department


# 各感染类型的基线发生率（‰）和标准差
BASELINE_RATES = {
    MetricType.UTI: {"mean": 5.0, "std": 1.5},
    MetricType.CLABSI: {"mean": 2.0, "std": 0.8},
    MetricType.VAP: {"mean": 3.0, "std": 1.0},
}


def generate_normal_metrics(
    departments: List[Department],
    start_date: date,
    months: int,
    seed: Optional[int] = None
) -> List[InfectionMetric]:
    """
    生成正常波动院感指标时间序列

    Args:
        departments: 科室列表
        start_date: 起始日期（通常为每月1日）
        months: 月份数（6-12）
        seed: 随机种子（用于复现）

    Returns:
        InfectionMetric 列表
    """
    if seed is not None:
        random.seed(seed)

    metrics = []
    year, month = start_date.year, start_date.month

    for dept in departments:
        for m in range(months):
            # 计算当前月份
            current_month = month + m
            current_year = year
            if current_month > 12:
                current_month -= 12
                current_year += 1
            current_date = date(current_year, current_month, 1)

            for metric_type in MetricType:
                baseline = BASELINE_RATES[metric_type]
                # 住院患者日数（模拟：ICU 800-1200，其他科室 2000-4000）
                if dept.category == "ICU":
                    patient_days = random.randint(800, 1200)
                else:
                    patient_days = random.randint(2000, 4000)

                # 正常波动：均值 ± 2倍标准差范围内
                rate = max(0.0, random.gauss(baseline["mean"], baseline["std"]))
                cases = max(0, int(round(rate * patient_days / 1000)))

                metric = InfectionMetric(
                    department=dept.name,
                    metric_type=metric_type,
                    date=current_date,
                    cases=cases,
                    patient_days=patient_days,
                    rate=round(rate, 4)
                )
                metrics.append(metric)

    return metrics


def inject_drift(
    metrics: List[InfectionMetric],
    department: str,
    drift_pct: float,
    metric_type: Optional[MetricType] = None
) -> List[InfectionMetric]:
    """
    在指定科室注入均值漂移（模拟轻微趋势）

    Args:
        metrics: 原始指标列表
        department: 目标科室名
        drift_pct: 漂移百分比（如 0.05 表示每月增加5%）
        metric_type: 可选，指定感染类型；None表示所有类型

    Returns:
        修改后的 InfectionMetric 列表（保持原始顺序）
    """
    # 构建科室日期→月份索引映射
    all_dates = sorted(set((m.department, m.date) for m in metrics if m.department == department))
    date_to_idx = {(d[0], d[1]): i for i, d in enumerate(all_dates)}

    drift_factor = 1.0 + drift_pct
    result = []

    for m in metrics:
        if m.department != department:
            result.append(m)
            continue

        if metric_type is not None and m.metric_type != metric_type:
            result.append(m)
            continue

        # 计算该指标的月份索引
        month_idx = date_to_idx.get((m.department, m.date), 0)
        # 累计漂移：每月乘以 drift_factor
        adjusted_rate = m.rate * (drift_factor ** month_idx)
        adjusted_cases = max(0, int(round(adjusted_rate * m.patient_days / 1000)))
        adjusted_metric = InfectionMetric(
            department=m.department,
            metric_type=m.metric_type,
            date=m.date,
            cases=adjusted_cases,
            patient_days=m.patient_days,
            rate=round(adjusted_rate, 4)
        )
        result.append(adjusted_metric)

    return result


def inject_outbreak(
    metrics: List[InfectionMetric],
    department: str,
    start_month: int,
    duration: int,
    multiplier: float = 3.0,
    metric_type: Optional[MetricType] = None
) -> List[InfectionMetric]:
    """
    在指定时间窗口注入高发生率（模拟暴发）

    Args:
        metrics: 原始指标列表
        department: 目标科室名
        start_month: 暴发开始月份索引（0-based，从数据起始月算起）
        duration: 持续月数
        multiplier: 发生率倍数（默认3倍）
        metric_type: 可选，指定感染类型；None表示所有类型

    Returns:
        修改后的 InfectionMetric 列表（保持原始顺序）
    """
    if not metrics:
        return []

    # 计算起始月份对应的日期
    start_date = metrics[0].date
    outbreak_end_month = start_month + duration

    result = []
    for m in metrics:
        if m.department != department:
            result.append(m)
            continue

        if metric_type is not None and m.metric_type != metric_type:
            result.append(m)
            continue

        # 计算当前是第几个月（相对于起始日期）
        month_offset = (m.date.year - start_date.year) * 12 + (m.date.month - start_date.month)

        if start_month <= month_offset < outbreak_end_month:
            # 暴发期间，发生率乘以倍数
            outbreak_rate = m.rate * multiplier
            outbreak_cases = max(0, int(round(outbreak_rate * m.patient_days / 1000)))
            outbreak_metric = InfectionMetric(
                department=m.department,
                metric_type=m.metric_type,
                date=m.date,
                cases=outbreak_cases,
                patient_days=m.patient_days,
                rate=round(outbreak_rate, 4)
            )
            result.append(outbreak_metric)
        else:
            result.append(m)

    return result


def save_to_csv(metrics: List[InfectionMetric], filepath: str) -> None:
    """
    将指标列表保存为CSV文件

    CSV格式：department,metric_type,date,cases,patient_days,rate
    """
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["department", "metric_type", "date", "cases", "patient_days", "rate"])
        for m in metrics:
            writer.writerow([
                m.department,
                m.metric_type.value,
                m.date.isoformat(),
                m.cases,
                m.patient_days,
                m.rate
            ])


def load_from_csv(filepath: str) -> List[InfectionMetric]:
    """
    从CSV文件加载指标列表
    """
    metrics = []
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            metric = InfectionMetric(
                department=row["department"],
                metric_type=MetricType(row["metric_type"]),
                date=date.fromisoformat(row["date"]),
                cases=int(row["cases"]),
                patient_days=int(row["patient_days"]),
                rate=float(row["rate"])
            )
            metrics.append(metric)
    return metrics


# 预定义示例科室
DEFAULT_DEPARTMENTS = [
    Department(code="ICU", name="ICU", category="ICU"),
    Department(code="NSU", name="神外", category="外科"),
    Department(code="RES", name="呼吸", category="内科"),
    Department(code="URO", name="泌尿", category="外科"),
    Department(code="GEN", name="普外", category="外科"),
    Department(code="CSU", name="心外", category="外科"),
    Department(code="ORT", name="骨科", category="外科"),
    Department(code="ONC", name="肿瘤", category="内科"),
]