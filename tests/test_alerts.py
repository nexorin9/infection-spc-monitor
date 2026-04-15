"""
告警模块测试
"""
import pytest
from datetime import date
from typing import List

from src.alerts import (
    AlertLevel,
    AlertType,
    Alert,
    alert_from_spc_result,
    get_alert_severity_score,
)
from src.data_models import MetricType
from src.spc_engine import ControlChartResult, WERuleViolation


class TestAlertLevel:
    """测试告警等级枚举"""

    def test_alert_level_values(self):
        """验证告警等级数值"""
        assert AlertLevel.INFO == 1
        assert AlertLevel.WARNING == 2
        assert AlertLevel.CRITICAL == 3

    def test_alert_level_order(self):
        """验证告警等级顺序"""
        assert AlertLevel.INFO < AlertLevel.WARNING
        assert AlertLevel.WARNING < AlertLevel.CRITICAL


class TestAlertType:
    """测试告警类型枚举"""

    def test_alert_type_values(self):
        """验证告警类型数值"""
        assert AlertType.UCL_VIOLATION == 10
        assert AlertType.LCL_VIOLATION == 11
        assert AlertType.WE_RULE1 == 20
        assert AlertType.WE_RULE2 == 21
        assert AlertType.WE_RULE3 == 22
        assert AlertType.WE_RULE4 == 23
        assert AlertType.WE_RULE5 == 24

    def test_alert_type_is_int_enum(self):
        """验证AlertType是IntEnum，可以和int比较"""
        assert AlertType.UCL_VIOLATION > 5
        assert AlertType.WE_RULE5 < 30


class TestAlertDataclass:
    """测试Alert数据类"""

    def test_alert_creation(self):
        """测试告警对象创建"""
        alert = Alert(
            level=AlertLevel.CRITICAL,
            alert_type=AlertType.UCL_VIOLATION,
            department="ICU",
            metric_type=MetricType.UTI,
            date=date(2024, 1, 15),
            value=12.5,
            description="ICU UTI指标超出上控制限",
            violation_index=3,
        )
        assert alert.level == AlertLevel.CRITICAL
        assert alert.alert_type == AlertType.UCL_VIOLATION
        assert alert.department == "ICU"
        assert alert.metric_type == MetricType.UTI
        assert alert.date == date(2024, 1, 15)
        assert alert.value == 12.5
        assert alert.violation_index == 3

    def test_alert_to_dict(self):
        """测试告警转字典"""
        alert = Alert(
            level=AlertLevel.WARNING,
            alert_type=AlertType.WE_RULE1,
            department="神外",
            metric_type=MetricType.VAP,
            date=date(2024, 3, 1),
            value=8.2,
            description="神外 VAP 连续9点异常",
            violation_index=5,
        )
        d = alert.to_dict()
        assert d["level"] == "WARNING"
        assert d["level_value"] == 2
        assert d["alert_type"] == "WE_RULE1"
        assert d["alert_type_value"] == 20
        assert d["department"] == "神外"
        assert d["metric_type"] == "VAP"
        assert d["date"] == "2024-03-01"
        assert d["value"] == 8.2
        assert d["violation_index"] == 5


class TestGetAlertSeverityScore:
    """测试告警严重程度评分"""

    def test_ucl_violation_score(self):
        """UCL违反应该是最高分"""
        alert = Alert(
            level=AlertLevel.CRITICAL,
            alert_type=AlertType.UCL_VIOLATION,
            department="ICU",
            metric_type=MetricType.UTI,
        )
        score = get_alert_severity_score(alert)
        assert score == 100  # 90 + 10 = 100

    def test_lcl_violation_score(self):
        """LCL违反应该是最高分"""
        alert = Alert(
            level=AlertLevel.CRITICAL,
            alert_type=AlertType.LCL_VIOLATION,
            department="ICU",
            metric_type=MetricType.UTI,
        )
        score = get_alert_severity_score(alert)
        assert score == 100

    def test_we_rule1_warning_score(self):
        """WE_RULE1 违反（WARNING级）"""
        alert = Alert(
            level=AlertLevel.WARNING,
            alert_type=AlertType.WE_RULE1,
            department="神外",
            metric_type=MetricType.VAP,
        )
        score = get_alert_severity_score(alert)
        assert score == 60  # 60 + 0 = 60

    def test_we_rule3_info_score(self):
        """WE_RULE3 违反（INFO级）"""
        alert = Alert(
            level=AlertLevel.INFO,
            alert_type=AlertType.WE_RULE3,
            department="呼吸",
            metric_type=MetricType.CLABSI,
        )
        score = get_alert_severity_score(alert)
        assert score == 10  # 30 - 20 = 10

    def test_we_rule5_info_score(self):
        """WE_RULE5 违反（INFO级）"""
        alert = Alert(
            level=AlertLevel.INFO,
            alert_type=AlertType.WE_RULE5,
            department="泌尿",
            metric_type=MetricType.UTI,
        )
        score = get_alert_severity_score(alert)
        assert score == 10  # 30 - 20 = 10

    def test_score_bounds(self):
        """测试分数边界"""
        # 最高分测试
        alert_high = Alert(
            level=AlertLevel.CRITICAL,
            alert_type=AlertType.UCL_VIOLATION,
            department="ICU",
            metric_type=MetricType.UTI,
        )
        assert get_alert_severity_score(alert_high) <= 100

        # 最低分测试（INFO + 最低基础分）
        alert_low = Alert(
            level=AlertLevel.INFO,
            alert_type=AlertType.WE_RULE3,
            department="ICU",
            metric_type=MetricType.UTI,
        )
        assert get_alert_severity_score(alert_low) >= 0


class TestAlertFromSPCResult:
    """测试从SPC结果生成告警"""

    def _make_spc_result_with_violations(
        self,
        ucl_violation_indices: List[int] = None,
        lcl_violation_indices: List[int] = None,
        we_violations: List[WERuleViolation] = None,
    ) -> ControlChartResult:
        """创建带有违规的SPC结果用于测试"""
        # 创建简单的means序列
        means = [5.0, 5.2, 5.1, 5.3, 12.0, 5.0, 4.8, 5.1, 5.2, 5.0]  # 12.0 超出 UCL
        ucl = 8.0
        lcl = 2.0
        overall_mean = 5.5

        violation_indices = []
        violation_values = []

        for idx in ucl_violation_indices or []:
            violation_indices.append(idx)
            violation_values.append(means[idx])

        return ControlChartResult(
            means=means,
            overall_mean=overall_mean,
            moving_ranges=[1.0] * 9,
            ucl=ucl,
            lcl=lcl,
            violation_indices=violation_indices,
            violation_values=violation_values,
            rules_violations=we_violations or [],
            summary_dict={},
        )

    def _make_dates(self) -> List[date]:
        """创建日期序列"""
        return [
            date(2024, 1, 1),
            date(2024, 2, 1),
            date(2024, 3, 1),
            date(2024, 4, 1),
            date(2024, 5, 1),
            date(2024, 6, 1),
            date(2024, 7, 1),
            date(2024, 8, 1),
            date(2024, 9, 1),
            date(2024, 10, 1),
        ]

    def test_ucl_violation_generates_alert(self):
        """UCL违反应生成CRITICAL级别告警"""
        spc_result = self._make_spc_result_with_violations(ucl_violation_indices=[4])
        dates = self._make_dates()

        alerts = alert_from_spc_result(
            spc_result, "ICU", MetricType.UTI, dates
        )

        assert len(alerts) >= 1
        ucl_alerts = [a for a in alerts if a.alert_type == AlertType.UCL_VIOLATION]
        assert len(ucl_alerts) >= 1

        # 验证UCL告警属性
        ucl_alert = ucl_alerts[0]
        assert ucl_alert.level == AlertLevel.CRITICAL
        assert ucl_alert.department == "ICU"
        assert ucl_alert.metric_type == MetricType.UTI
        assert ucl_alert.date == date(2024, 5, 1)  # 索引4对应的日期
        assert ucl_alert.value == 12.0  # means[4]
        assert ucl_alert.violation_index == 4

    def test_we_rule_violation_generates_alert(self):
        """WE规则违反应生成对应类型告警"""
        we_violations = [
            WERuleViolation(
                rule_id=1,
                start_index=2,
                end_index=10,
                description="连续9点在中心线上方",
            )
        ]
        spc_result = self._make_spc_result_with_violations(we_violations=we_violations)
        dates = self._make_dates()

        alerts = alert_from_spc_result(
            spc_result, "神外", MetricType.VAP, dates
        )

        assert len(alerts) >= 1
        we_alerts = [a for a in alerts if a.alert_type == AlertType.WE_RULE1]
        assert len(we_alerts) >= 1

        we_alert = we_alerts[0]
        assert we_alert.level == AlertLevel.WARNING
        assert we_alert.department == "神外"
        assert we_alert.metric_type == MetricType.VAP
        assert "连续9点" in we_alert.description

    def test_multiple_violations(self):
        """多个违规应生成多个告警"""
        spc_result = self._make_spc_result_with_violations(
            ucl_violation_indices=[4],
        )
        we_violations = [
            WERuleViolation(
                rule_id=1,
                start_index=2,
                end_index=10,
                description="连续9点在中心线上方",
            ),
            WERuleViolation(
                rule_id=2,
                start_index=3,
                end_index=8,
                description="连续6点递增",
            ),
        ]
        spc_result.rules_violations = we_violations
        dates = self._make_dates()

        alerts = alert_from_spc_result(
            spc_result, "呼吸", MetricType.CLABSI, dates
        )

        # 应该至少有 1 个 UCL + 2 个 WE = 3 个告警
        assert len(alerts) >= 3

        # 验证告警类型多样性
        alert_types = {a.alert_type for a in alerts}
        assert AlertType.UCL_VIOLATION in alert_types
        assert AlertType.WE_RULE1 in alert_types
        assert AlertType.WE_RULE2 in alert_types

    def test_empty_violations(self):
        """无违规时应返回空告警列表"""
        spc_result = ControlChartResult(
            means=[5.0, 5.2, 5.1, 5.3, 5.0, 4.8, 5.1, 5.2, 5.0, 5.1],
            overall_mean=5.1,
            moving_ranges=[0.2, 0.1, 0.2, 0.3, 0.2, 0.3, 0.3, 0.1, 0.1],
            ucl=8.0,
            lcl=2.0,
            violation_indices=[],
            violation_values=[],
            rules_violations=[],
            summary_dict={},
        )
        dates = self._make_dates()

        alerts = alert_from_spc_result(
            spc_result, "ICU", MetricType.UTI, dates
        )

        assert len(alerts) == 0


class TestAlertIntegration:
    """测试告警模块与其他模块集成"""

    def test_alert_with_real_data_models(self):
        """验证Alert与data_models正确集成"""
        # MetricType 已在其他测试中验证
        assert MetricType.UTI.value == "UTI"
        assert MetricType.CLABSI.value == "CLABSI"
        assert MetricType.VAP.value == "VAP"

    def test_alert_type_to_dict(self):
        """验证告警类型可被正确序列化"""
        alert = Alert(
            level=AlertLevel.INFO,
            alert_type=AlertType.WE_RULE3,
            department="测试科室",
            metric_type=MetricType.UTI,
            date=date(2024, 6, 1),
            value=5.5,
            description="测试描述",
            violation_index=2,
        )
        d = alert.to_dict()
        # 验证所有字段都被正确序列化
        assert d["metric_type"] == "UTI"
        assert d["level"] == "INFO"
        assert d["alert_type"] == "WE_RULE3"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
