"""
SPC 引擎测试
验证 X-bar 控制图的计算逻辑：
1. 正常数据应无 violations
2. 注入漂移后应有 violations
"""
import pytest
from datetime import date
from src.spc_engine import XbarChart, SChart, run_spc_analysis, ControlChartResult
from src.data_models import InfectionMetric, MetricType


def create_metrics(values, department="测试科室", metric_type=MetricType.UTI):
    """辅助函数：创建 InfectionMetric 列表"""
    metrics = []
    base_date = date(2024, 1, 1)
    for i, rate in enumerate(values):
        d = date(base_date.year, base_date.month, min(base_date.day + i, 28))
        m = InfectionMetric(
            department=department,
            metric_type=metric_type,
            date=d,
            cases=int(rate * 10),  # 任意换算
            patient_days=1000,
            rate=rate
        )
        metrics.append(m)
    return metrics


class TestXbarChartBasic:
    """X-bar 控制图基础测试"""

    def test_compute_means(self):
        """测试组均值计算"""
        # 10 个数据点，window_size=2，应产生5个组均值
        values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
        metrics = create_metrics(values)
        chart = XbarChart(metrics, window_size=2)
        means = chart.compute_means()

        assert len(means) == 5
        assert means[0] == pytest.approx(1.5)   # (1+2)/2
        assert means[1] == pytest.approx(3.5)   # (3+4)/2
        assert means[4] == pytest.approx(9.5)   # (9+10)/2

    def test_compute_overall_mean(self):
        """测试总体均值计算"""
        values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
        metrics = create_metrics(values)
        chart = XbarChart(metrics, window_size=2)
        chart.compute_means()
        overall = chart.compute_overall_mean()

        # 所有值的平均
        expected = sum(values) / len(values)
        assert overall == pytest.approx(expected)

    def test_compute_moving_range(self):
        """测试移动极差计算"""
        values = [1.0, 3.0, 2.0, 5.0, 4.0]
        metrics = create_metrics(values)
        chart = XbarChart(metrics, window_size=2)
        mr = chart.compute_moving_range()

        assert len(mr) == 4
        assert mr[0] == 2.0   # |3-1|
        assert mr[1] == 1.0   # |2-3|
        assert mr[2] == 3.0   # |5-2|
        assert mr[3] == 1.0   # |4-5|

    def test_compute_ucl_lcl(self):
        """测试控制限计算"""
        # 稳定过程数据：均值恒定，轻微随机波动
        values = [5.0, 5.2, 4.8, 5.1, 4.9, 5.0, 5.3, 4.7, 5.1, 4.9,
                  5.0, 5.2, 4.8, 5.1, 4.9, 5.0, 5.3, 4.7, 5.1, 4.9]
        metrics = create_metrics(values)
        chart = XbarChart(metrics, window_size=5)
        chart.compute_means()
        chart.compute_overall_mean()
        chart.compute_moving_range()
        ucl, lcl = chart.compute_UCL_LCL()

        assert ucl > chart._overall_mean
        assert lcl < chart._overall_mean
        assert ucl > lcl

    def test_detect_violations_normal_data(self):
        """测试正常数据应无违规点"""
        # 稳定过程数据，无异常
        values = [5.0, 5.2, 4.8, 5.1, 4.9, 5.0, 5.3, 4.7, 5.1, 4.9,
                  5.0, 5.2, 4.8, 5.1, 4.9, 5.0, 5.3, 4.7, 5.1, 4.9]
        metrics = create_metrics(values)
        chart = XbarChart(metrics, window_size=5)
        result = chart.get_result()

        # 正常数据不应有 violation
        assert len(result.violation_indices) == 0

    def test_detect_violations_with_drift(self):
        """测试注入漂移后应有违规点"""
        # 正常数据后接高值漂移
        normal_values = [5.0, 5.1, 4.9, 5.0, 5.2, 4.8, 5.1, 4.9, 5.0, 5.1,
                         5.0, 4.9, 5.1, 5.0, 5.2]  # 均值约5.0
        drift_values = [8.0, 8.5, 8.2, 8.3, 8.1, 8.4, 8.0, 8.2, 8.1, 8.3]  # 均值约8.2

        all_values = normal_values + drift_values
        metrics = create_metrics(all_values)
        chart = XbarChart(metrics, window_size=5)
        result = chart.get_result()

        # 漂移部分应该产生 violation
        assert len(result.violation_indices) > 0

    def test_get_result_returns_control_chart_result(self):
        """测试 get_result 返回正确类型"""
        values = [5.0, 5.1, 4.9, 5.0, 5.2, 4.8, 5.1, 4.9, 5.0, 5.1]
        metrics = create_metrics(values)
        chart = XbarChart(metrics, window_size=5)
        result = chart.get_result()

        assert isinstance(result, ControlChartResult)
        assert isinstance(result.means, list)
        assert isinstance(result.summary_dict, dict)
        assert "overall_mean" in result.summary_dict
        assert "ucl" in result.summary_dict
        assert "lcl" in result.summary_dict


class TestSChart:
    """S 控制图测试"""

    def test_schart_computes_std_devs(self):
        """测试 S chart 标准差计算"""
        # 两个子组：[1,2] 和 [9,10]
        values = [1.0, 2.0, 9.0, 10.0]
        metrics = create_metrics(values)
        chart = SChart(metrics, window_size=2)
        stds = chart.compute_std_devs()

        assert len(stds) == 2
        assert stds[0] == pytest.approx(0.5)   # std([1,2])
        assert stds[1] == pytest.approx(0.5)   # std([9,10])

    def test_schart_detect_violations(self):
        """测试 S chart 违规检测"""
        # 正常数据后接异常高值（更多漂移数据确保检测到）
        normal = [5.0, 5.1, 4.9, 5.0, 5.2, 4.8] * 3
        # 更极端的漂移，确保超过 UCL
        drift = [12.0, 12.5, 12.2, 12.1, 12.3, 12.4, 12.0, 12.2]
        all_values = normal + drift

        metrics = create_metrics(all_values)
        chart = SChart(metrics, window_size=5)
        result = chart.get_result()

        # 漂移数据应触发违规
        assert len(result.violation_indices) > 0


class TestRunSpcAnalysis:
    """run_spc_analysis 便捷函数测试"""

    def test_run_with_xbar(self):
        """测试默认使用 X-bar chart"""
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values)
        result = run_spc_analysis(metrics, window_size=5, use_s_chart=False)

        assert isinstance(result, ControlChartResult)
        assert len(result.means) > 0

    def test_run_with_s_chart(self):
        """测试使用 S chart"""
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values)
        result = run_spc_analysis(metrics, window_size=5, use_s_chart=True)

        assert isinstance(result, ControlChartResult)
        assert len(result.means) > 0


class TestEdgeCases:
    """边界情况测试"""

    def test_window_size_validation(self):
        """测试窗口大小验证"""
        values = [1.0, 2.0, 3.0]
        metrics = create_metrics(values)

        with pytest.raises(ValueError):
            XbarChart(metrics, window_size=1)  # window_size < 2

        with pytest.raises(ValueError):
            XbarChart(metrics, window_size=10)  # len < window_size

    def test_empty_means_after_truncation(self):
        """测试数据长度不够时的行为"""
        values = [1.0, 2.0, 3.0]
        metrics = create_metrics(values)

        with pytest.raises(ValueError):
            XbarChart(metrics, window_size=5)


class TestDataIntegrity:
    """数据完整性测试"""

    def test_result_contains_all_fields(self):
        """测试结果包含所有必需字段"""
        values = [5.0, 5.1, 4.9, 5.0, 5.2, 4.8, 5.1, 4.9, 5.0, 5.1,
                  5.0, 4.9, 5.1, 5.0, 5.2]
        metrics = create_metrics(values)
        chart = XbarChart(metrics, window_size=5)
        result = chart.get_result()

        # 验证所有字段都存在且有值
        assert result.means is not None
        assert len(result.means) > 0
        assert result.overall_mean > 0
        assert result.ucl > result.overall_mean
        assert result.lcl < result.overall_mean
        assert isinstance(result.violation_indices, list)
        assert isinstance(result.violation_values, list)

    def test_summary_dict_structure(self):
        """测试摘要字典结构"""
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values)
        chart = XbarChart(metrics, window_size=5)
        result = chart.get_result()

        summary = result.summary_dict
        assert "window_size" in summary
        assert "n_groups" in summary
        assert "overall_mean" in summary
        assert "ucl" in summary
        assert "lcl" in summary
        assert "violation_count" in summary

    def test_to_dict_serialization(self):
        """测试字典序列化"""
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values)
        chart = XbarChart(metrics, window_size=5)
        result = chart.get_result()

        d = result.to_dict()
        assert isinstance(d, dict)
        assert "overall_mean" in d
        assert "ucl" in d
        assert "violation_count" in d