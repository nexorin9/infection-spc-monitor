"""
CSV/JSON 导出模块
将 SPC 分析结果（告警摘要、风险评分矩阵）导出为 CSV/JSON 格式
供其他系统对接或存档
"""
import csv
import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from .data_models import MetricType


def _serialize_alert(obj: Any) -> Any:
    """序列化告警对象为 JSON 兼容格式（深度递归）"""
    if isinstance(obj, MetricType):
        return obj.value
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _serialize_alert(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize_alert(item) for item in obj]
    if hasattr(obj, "__dataclass_fields__"):
        return {k: _serialize_alert(v) for k, v in obj.__dict__.items()}
    return obj


def export_alerts_csv(alerts: List[Dict[str, Any]], filepath: str) -> None:
    """
    将告警列表导出为 CSV 文件

    Args:
        alerts: 告警字典列表，每个告警包含:
            - department: 科室名称
            - metric_type: 感染类型（MetricType 或字符串）
            - date: 日期
            - value: 发生率值
            - level: 告警等级（INFO/WARNING/CRITICAL）
            - alert_type: 告警类型描述
            - description: 告警说明
        filepath: 输出 CSV 文件路径
    """
    if not alerts:
        # 空告警列表仍写入带表头的空文件
        fieldnames = ["department", "metric_type", "date", "value",
                      "level", "alert_type", "description"]
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
        return

    fieldnames = ["department", "metric_type", "date", "value",
                  "level", "alert_type", "description"]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for alert in alerts:
            row = {
                "department": alert.get("department", ""),
                "metric_type": _serialize_alert(alert.get("metric_type", "")),
                "date": _serialize_alert(alert.get("date", "")),
                "value": alert.get("value", ""),
                "level": alert.get("level", ""),
                "alert_type": alert.get("alert_type", ""),
                "description": alert.get("description", ""),
            }
            writer.writerow(row)


def export_alerts_json(alerts: List[Dict[str, Any]], filepath: str) -> None:
    """
    将告警列表导出为 JSON 文件

    Args:
        alerts: 告警字典列表
        filepath: 输出 JSON 文件路径
    """
    serialized = [_serialize_alert(alert) for alert in alerts]
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(serialized, f, ensure_ascii=False, indent=2, default=_serialize_alert)


def export_overview_json(overview: Dict[str, Any], filepath: str) -> None:
    """
    将 SPC 全院概览导出为 JSON 文件

    Args:
        overview: 全院概览字典，包含:
            - total_departments: 监测科室数
            - total_months: 监测月份数
            - total_alerts: 总告警数
            - top_risk_departments: 高风险科室列表
            - departments: 科室详情字典
            - risk_matrix: 风险评分矩阵
        filepath: 输出 JSON 文件路径
    """
    # 递归序列化所有日期和枚举
    def _deep_serialize(obj: Any) -> Any:
        if isinstance(obj, MetricType):
            return obj.value
        if isinstance(obj, date):
            return obj.isoformat()
        if isinstance(obj, dict):
            return {k: _deep_serialize(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_deep_serialize(item) for item in obj]
        return obj

    serialized = _deep_serialize(overview)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(serialized, f, ensure_ascii=False, indent=2)


def export_risk_matrix_csv(overview: Dict[str, Any], filepath: str) -> None:
    """
    导出科室×感染类型×风险评分矩阵为 CSV 文件

    生成格式:
        department,UTI,CLABSI,VAP,max_risk,top_alert_type
        ICU,45,20,30,45,WE_RULE2
        神外,10,15,80,80,UCL_VIOLATION

    Args:
        overview: 全院概览字典，需包含 overview["departments"] 结构:
            department_name -> {
                "metrics": {
                    "UTI": {"risk_score": int, "top_alert_type": str, ...},
                    "CLABSI": {...},
                    "VAP": {...}
                },
                "risk_score": int,
                "top_alert_type": str
            }
        filepath: 输出 CSV 文件路径
    """
    metric_types = [mt.value for mt in MetricType]
    fieldnames = ["department"] + metric_types + ["max_risk", "top_alert_type"]

    departments_data = overview.get("departments", {})

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for dept_name, dept_info in departments_data.items():
            row = {"department": dept_name}
            metrics = dept_info.get("metrics", {})
            risk_scores = []

            for mt in metric_types:
                mt_data = metrics.get(mt, {})
                risk_score = mt_data.get("risk_score", 0)
                row[mt] = risk_score
                risk_scores.append((risk_score, mt_data.get("top_alert_type", "")))

            # max_risk 取最高风险评分
            if risk_scores:
                max_risk, top_alert = max(risk_scores, key=lambda x: x[0])
                row["max_risk"] = max_risk
                row["top_alert_type"] = top_alert
            else:
                row["max_risk"] = 0
                row["top_alert_type"] = ""

            writer.writerow(row)
