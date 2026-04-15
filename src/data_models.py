"""
院感指标数据模型定义
定义 InfectionMetric、MetricType、Department 等核心数据结构
"""
from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Optional


class MetricType(Enum):
    """感染类型枚举"""
    UTI = "UTI"      # 尿路感染
    CLABSI = "CLABSI"  # 中央导管相关血流感染
    VAP = "VAP"      # 呼吸机相关肺炎


@dataclass
class Department:
    """科室信息"""
    code: str          # 科室编码
    name: str          # 科室名称
    category: str      # 科室类别（如 ICU/外科/内科）

    def __repr__(self) -> str:
        return f"Department({self.code}, {self.name}, {self.category})"


@dataclass
class InfectionMetric:
    """
    院感指标数据模型

    Attributes:
        department: 科室名称
        metric_type: 感染类型（UTI/CLABSI/VAP）
        date: 日期
        cases: 发生例数
        patient_days: 住院患者日数
        rate: 发生率（‰，即 cases / patient_days * 1000）
    """
    department: str
    metric_type: MetricType
    date: date
    cases: int
    patient_days: int
    rate: float  # ‰ (per mille)

    def __post_init__(self):
        if self.patient_days <= 0:
            raise ValueError(f"patient_days must be positive, got {self.patient_days}")
        if self.cases < 0:
            raise ValueError(f"cases must be non-negative, got {self.cases}")

    @classmethod
    def compute_rate(cls, cases: int, patient_days: int) -> float:
        """计算发生率（‰）"""
        if patient_days <= 0:
            return 0.0
        return round(cases / patient_days * 1000, 4)

    def __repr__(self) -> str:
        return (f"InfectionMetric(dept={self.department}, type={self.metric_type.value}, "
                f"date={self.date}, cases={self.cases}, days={self.patient_days}, "
                f"rate={self.rate:.4f}‰)")
