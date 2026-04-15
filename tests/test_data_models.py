"""
测试 data_models.py 中的 dataclass 定义
验证 InfectionMetric、MetricType、Department 的属性和行为
"""
import pytest
from datetime import date

from src.data_models import MetricType, Department, InfectionMetric


class TestMetricType:
    """测试 MetricType 枚举"""

    def test_metric_type_values(self):
        assert MetricType.UTI.value == "UTI"
        assert MetricType.CLABSI.value == "CLABSI"
        assert MetricType.VAP.value == "VAP"

    def test_metric_type_count(self):
        assert len(MetricType) == 3


class TestDepartment:
    """测试 Department dataclass"""

    def test_department_creation(self):
        dept = Department(code="ICU01", name="重症医学科", category="ICU")
        assert dept.code == "ICU01"
        assert dept.name == "重症医学科"
        assert dept.category == "ICU"

    def test_department_repr(self):
        dept = Department(code="ICU01", name="重症医学科", category="ICU")
        repr_str = repr(dept)
        assert "ICU01" in repr_str
        assert "重症医学科" in repr_str
        assert "ICU" in repr_str


class TestInfectionMetric:
    """测试 InfectionMetric dataclass"""

    def test_basic_creation(self):
        metric = InfectionMetric(
            department="ICU",
            metric_type=MetricType.UTI,
            date=date(2024, 1, 1),
            cases=5,
            patient_days=1000,
            rate=5.0
        )
        assert metric.department == "ICU"
        assert metric.metric_type == MetricType.UTI
        assert metric.date == date(2024, 1, 1)
        assert metric.cases == 5
        assert metric.patient_days == 1000
        assert metric.rate == 5.0

    def test_rate_computation(self):
        rate = InfectionMetric.compute_rate(cases=3, patient_days=1000)
        assert rate == 3.0

    def test_rate_computation_zero_patient_days(self):
        rate = InfectionMetric.compute_rate(cases=3, patient_days=0)
        assert rate == 0.0

    def test_negative_patient_days_raises(self):
        with pytest.raises(ValueError, match="patient_days must be positive"):
            InfectionMetric(
                department="ICU",
                metric_type=MetricType.UTI,
                date=date(2024, 1, 1),
                cases=5,
                patient_days=-1,
                rate=5.0
            )

    def test_negative_cases_raises(self):
        with pytest.raises(ValueError, match="cases must be non-negative"):
            InfectionMetric(
                department="ICU",
                metric_type=MetricType.UTI,
                date=date(2024, 1, 1),
                cases=-1,
                patient_days=1000,
                rate=-1.0
            )

    def test_repr(self):
        metric = InfectionMetric(
            department="ICU",
            metric_type=MetricType.VAP,
            date=date(2024, 3, 15),
            cases=2,
            patient_days=500,
            rate=4.0
        )
        repr_str = repr(metric)
        assert "ICU" in repr_str
        assert "VAP" in repr_str
        assert "2024-03-15" in repr_str
