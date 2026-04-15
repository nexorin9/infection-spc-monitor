"""
告警模块
定义告警等级、类型、数据模型和工厂方法
"""
from dataclasses import dataclass
from datetime import date
from enum import IntEnum
from typing import List, Optional

from .data_models import MetricType
from .spc_engine import ControlChartResult, WERuleViolation


class AlertLevel(IntEnum):
    """告警等级枚举"""
    INFO = 1      # 信息级：轻微偏离，建议关注
    WARNING = 2   # 警告级：明显异常，需要检查
    CRITICAL = 3  # 严重级：严重偏离，需立即处理


class AlertType(IntEnum):
    """告警类型枚举"""
    # 控制限违反
    UCL_VIOLATION = 10   # 超出上控制限
    LCL_VIOLATION = 11   # 超出下控制限

    # Western Electric 规则违反
    WE_RULE1 = 20   # 连续9点落在中心线同一侧
    WE_RULE2 = 21   # 连续6点递增或递减
    WE_RULE3 = 22   # 连续14点交替升降
    WE_RULE4 = 23   # 连续3点中2点落在2σ外
    WE_RULE5 = 24   # 连续5点中4点落在1σ外


@dataclass
class Alert:
    """
    告警数据模型

    Attributes:
        level: 告警等级（INFO/WARNING/CRITICAL）
        alert_type: 告警类型（控制限违反/WE规则违反等）
        department: 科室名称
        metric_type: 感染类型（UTI/CLABSI/VAP）
        date: 告警日期（通常是数据点对应的日期）
        value: 触发告警的数值（发生率或均值）
        description: 告警描述信息
        violation_index: 违反点位的索引（可选，用于定位）
    """
    level: AlertLevel
    alert_type: AlertType
    department: str
    metric_type: MetricType
    date: Optional[date] = None
    value: Optional[float] = None
    description: str = ""
    violation_index: Optional[int] = None

    def to_dict(self) -> dict:
        """转换为字典便于序列化"""
        return {
            "level": self.level.name,
            "level_value": int(self.level),
            "alert_type": self.alert_type.name,
            "alert_type_value": int(self.alert_type),
            "department": self.department,
            "metric_type": self.metric_type.value,
            "date": self.date.isoformat() if self.date else None,
            "value": self.value,
            "description": self.description,
            "violation_index": self.violation_index,
        }


def _get_alert_level_from_alert_type(alert_type: AlertType) -> AlertLevel:
    """
    根据告警类型推断告警等级

    规则:
    - UCL/LCL 违反 -> CRITICAL（超出控制限是最严重的）
    - WE_RULE1（9点同侧）-> WARNING（持续偏离）
    - WE_RULE2（趋势）-> WARNING
    - WE_RULE3（交替）-> INFO（可能是正常波动）
    - WE_RULE4（2σ）-> WARNING
    - WE_RULE5（1σ）-> INFO

    Args:
        alert_type: 告警类型

    Returns:
        对应的告警等级
    """
    if alert_type in (AlertType.UCL_VIOLATION, AlertType.LCL_VIOLATION):
        return AlertLevel.CRITICAL
    elif alert_type in (AlertType.WE_RULE1, AlertType.WE_RULE2, AlertType.WE_RULE4):
        return AlertLevel.WARNING
    else:
        return AlertLevel.INFO


def _get_default_description(alert_type: AlertType, metric_type: MetricType,
                               department: str, violation_index: Optional[int] = None) -> str:
    """
    生成默认告警描述

    Args:
        alert_type: 告警类型
        metric_type: 感染类型
        department: 科室名称
        violation_index: 违反点位索引

    Returns:
        描述字符串
    """
    idx_str = f"（位置{violation_index}）" if violation_index is not None else ""

    type_descriptions = {
        AlertType.UCL_VIOLATION: f"{department}科室{metric_type.value}指标超出上控制限{idx_str}",
        AlertType.LCL_VIOLATION: f"{department}科室{metric_type.value}指标超出下控制限{idx_str}",
        AlertType.WE_RULE1: f"{department}科室{metric_type.value}指标连续9点落在中心线同一侧{idx_str}",
        AlertType.WE_RULE2: f"{department}科室{metric_type.value}指标连续6点递增或递减{idx_str}",
        AlertType.WE_RULE3: f"{department}科室{metric_type.value}指标连续14点交替升降{idx_str}",
        AlertType.WE_RULE4: f"{department}科室{metric_type.value}指标连续3点中2点落在2σ外{idx_str}",
        AlertType.WE_RULE5: f"{department}科室{metric_type.value}指标连续5点中4点落在1σ外{idx_str}",
    }
    return type_descriptions.get(alert_type, f"{department}科室{metric_type.value}指标异常")


def alert_from_spc_result(
    spc_result: ControlChartResult,
    department: str,
    metric_type: MetricType,
    dates: List[date],
) -> List[Alert]:
    """
    从SPC分析结果构造Alert列表

    Args:
        spc_result: SPC控制图分析结果
        department: 科室名称
        metric_type: 感染类型
        dates: 与means序列对应的日期列表

    Returns:
        Alert对象列表
    """
    alerts = []

    # 处理控制限违反（UCL/LCL violation）
    for idx in spc_result.violation_indices:
        value = spc_result.means[idx] if idx < len(spc_result.means) else None
        is_ucl = value is not None and value > spc_result.ucl
        alert_type = AlertType.UCL_VIOLATION if is_ucl else AlertType.LCL_VIOLATION

        # 获取对应日期
        alert_date = dates[idx] if idx < len(dates) else None

        alert = Alert(
            level=_get_alert_level_from_alert_type(alert_type),
            alert_type=alert_type,
            department=department,
            metric_type=metric_type,
            date=alert_date,
            value=value,
            description="",
            violation_index=idx,
        )
        alert.description = _get_default_description(
            alert_type, metric_type, department, idx
        )
        alerts.append(alert)

    # 处理Western Electric规则违反
    for we_violation in spc_result.rules_violations:
        alert_type_map = {
            1: AlertType.WE_RULE1,
            2: AlertType.WE_RULE2,
            3: AlertType.WE_RULE3,
            4: AlertType.WE_RULE4,
            5: AlertType.WE_RULE5,
        }
        alert_type = alert_type_map.get(we_violation.rule_id)
        if alert_type is None:
            continue

        # 获取违反区段中间点的值（取中位数位置）
        mid_idx = (we_violation.start_index + we_violation.end_index) // 2
        value = spc_result.means[mid_idx] if mid_idx < len(spc_result.means) else None
        alert_date = dates[mid_idx] if mid_idx < len(dates) else None

        alert = Alert(
            level=_get_alert_level_from_alert_type(alert_type),
            alert_type=alert_type,
            department=department,
            metric_type=metric_type,
            date=alert_date,
            value=value,
            description="",
            violation_index=mid_idx,
        )
        alert.description = _get_default_description(
            alert_type, metric_type, department, mid_idx
        )
        alerts.append(alert)

    return alerts


def get_alert_severity_score(alert: Alert) -> int:
    """
    计算告警严重程度评分（0-100）

    评分规则：
    - 基础分：基于告警类型
      - UCL/LCL违反：90分
      - WE_RULE1/2/4：60分
      - WE_RULE3/5：30分
    - 调整：INFO级减20分，WARNING级不变，CRITICAL级加10分

    Args:
        alert: Alert对象

    Returns:
        严重程度评分（0-100）
    """
    # 基础分映射
    base_scores = {
        AlertType.UCL_VIOLATION: 90,
        AlertType.LCL_VIOLATION: 90,
        AlertType.WE_RULE1: 60,
        AlertType.WE_RULE2: 60,
        AlertType.WE_RULE3: 30,
        AlertType.WE_RULE4: 60,
        AlertType.WE_RULE5: 30,
    }

    base_score = base_scores.get(alert.alert_type, 50)

    # 基于等级的调整
    level_adjustments = {
        AlertLevel.INFO: -20,
        AlertLevel.WARNING: 0,
        AlertLevel.CRITICAL: 10,
    }

    adjustment = level_adjustments.get(alert.level, 0)
    final_score = base_score + adjustment

    # 确保在0-100范围内
    return max(0, min(100, final_score))
