"""
单科室单指标控制图可视化测试
验证 render_control_chart_xbar 函数生成的 HTML 包含预期元素
"""
import pytest
from datetime import date
from src.data_models import InfectionMetric, MetricType
from src.spc_engine import run_spc_analysis
from src.visualizations import render_control_chart_xbar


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
            cases=int(rate * 10),
            patient_days=1000,
            rate=rate
        )
        metrics.append(m)
    return metrics


class TestRenderControlChartXbar:
    """X-bar 控制图 HTML 渲染测试"""

    def test_render_returns_html_string(self):
        """测试渲染返回 HTML 字符串"""
        dept = "测试科室"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values, department=dept)
        spc_result = run_spc_analysis(metrics, window_size=5)

        html = render_control_chart_xbar(metrics, dept, MetricType.UTI, spc_result)

        assert isinstance(html, str)
        assert len(html) > 0

    def test_render_contains_required_elements(self):
        """测试 HTML 包含必需元素"""
        dept = "ICU"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values, department=dept)
        spc_result = run_spc_analysis(metrics, window_size=5)

        html = render_control_chart_xbar(metrics, dept, MetricType.UTI, spc_result)

        # 检查 Plotly CDN
        assert "plotly" in html.lower()
        # 检查控制限标注
        assert "UCL" in html or "ucl" in html.lower()
        assert "LCL" in html or "lcl" in html.lower()
        # 检查科室名称
        assert dept in html
        # 检查感染类型
        assert "UTI" in html

    def test_render_contains_stats_table(self):
        """测试 HTML 包含统计信息表格"""
        dept = "呼吸科"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values, department=dept, metric_type=MetricType.VAP)
        spc_result = run_spc_analysis(metrics, window_size=5)

        html = render_control_chart_xbar(metrics, dept, MetricType.VAP, spc_result)

        # 检查统计表元素
        assert "总体均值" in html or "overall_mean" in html.lower()
        assert "上控制限" in html or "UCL" in html
        assert "下控制限" in html or "LCL" in html

    def test_render_no_data_returns_error_message(self):
        """测试无数据时返回错误消息"""
        html = render_control_chart_xbar([], "空科室", MetricType.CLABSI, None)

        assert "无数据" in html or "empty" in html.lower()

    def test_render_with_violations_marks_points(self):
        """测试有违规点时 HTML 标注"""
        # 正常数据后接高值漂移触发违规
        dept = "ICU"
        normal = [5.0, 5.1, 4.9, 5.0, 5.2] * 3
        drift = [12.0, 12.5, 12.2, 12.1, 12.3]  # 触发 UCL 违规
        all_values = normal + drift

        metrics = create_metrics(all_values, department=dept, metric_type=MetricType.CLABSI)
        spc_result = run_spc_analysis(metrics, window_size=5)

        html = render_control_chart_xbar(metrics, dept, MetricType.CLABSI, spc_result)

        # 有违规时应有违规数标注
        assert "违规" in html or "violation" in html.lower()

    def test_render_contains_plotly_chart_div(self):
        """测试 HTML 包含 Plotly 图表容器"""
        dept = "神外"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values, department=dept)
        spc_result = run_spc_analysis(metrics, window_size=5)

        html = render_control_chart_xbar(metrics, dept, MetricType.UTI, spc_result)

        # 检查 Plotly 容器 div
        assert "control-chart" in html or "chart" in html.lower()
        assert "Plotly.newPlot" in html or "plotly" in html.lower()

    def test_render_with_we_rule_violations(self):
        """测试有 Western Electric 规则违反时标注"""
        # 连续上升趋势触发 WE 规则2
        dept = "急诊"
        trend_values = [3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 7.0, 8.0, 9.0]
        metrics = create_metrics(trend_values, department=dept, metric_type=MetricType.VAP)
        spc_result = run_spc_analysis(metrics, window_size=5)

        html = render_control_chart_xbar(metrics, dept, MetricType.VAP, spc_result)

        # WE 规则违反应有描述
        assert "规则" in html or "rule" in html.lower() or "WE" in html

    def test_render_different_metric_types(self):
        """测试不同感染类型渲染"""
        dept = "科室A"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        for metric_type in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
            metrics = create_metrics(values, department=dept, metric_type=metric_type)
            spc_result = run_spc_analysis(metrics, window_size=5)
            html = render_control_chart_xbar(metrics, dept, metric_type, spc_result)

            assert metric_type.value in html
            assert "plotly" in html.lower()

    def test_render_chinese_department_name(self):
        """测试中文科室名称正确显示"""
        dept = "重症医学科"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values, department=dept)
        spc_result = run_spc_analysis(metrics, window_size=5)

        html = render_control_chart_xbar(metrics, dept, MetricType.UTI, spc_result)

        assert dept in html

    def test_render_date_range_in_stats(self):
        """测试统计信息包含日期范围"""
        dept = "科室"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values, department=dept)
        spc_result = run_spc_analysis(metrics, window_size=5)

        html = render_control_chart_xbar(metrics, dept, MetricType.UTI, spc_result)

        # 日期范围应出现在统计表中
        assert "2024" in html or "日期" in html or "date" in html.lower()


class TestVisualizationIntegration:
    """可视化集成测试"""

    def test_render_with_real_spc_result(self):
        """测试使用真实 SPC 结果渲染"""
        dept = "测试科室"
        # 创建有明确特征的数据
        values = []
        for i in range(20):
            # 轻微波动，均值约5.0
            values.append(5.0 + (i % 3 - 1) * 0.2)

        metrics = create_metrics(values, department=dept)
        spc_result = run_spc_analysis(metrics, window_size=5)

        assert spc_result.overall_mean > 0
        assert spc_result.ucl > spc_result.overall_mean
        assert spc_result.lcl < spc_result.overall_mean

        html = render_control_chart_xbar(metrics, dept, MetricType.UTI, spc_result)
        assert isinstance(html, str)
        assert len(html) > 1000  # HTML 应该足够长包含所有元素

    def test_render_multiple_times_consistent(self):
        """测试多次渲染结果一致"""
        dept = "科室"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        metrics = create_metrics(values, department=dept)
        spc_result = run_spc_analysis(metrics, window_size=5)

        html1 = render_control_chart_xbar(metrics, dept, MetricType.UTI, spc_result)
        html2 = render_control_chart_xbar(metrics, dept, MetricType.UTI, spc_result)

        assert html1 == html2

    def test_render_truncated_window_handling(self):
        """测试窗口截断处理"""
        # 数据长度不能整除窗口大小时
        dept = "科室"
        values = [5.0, 5.1, 4.9, 5.0, 5.2, 5.1, 4.8, 5.3, 5.0]  # 9个数据，窗口5
        metrics = create_metrics(values, department=dept)
        spc_result = run_spc_analysis(metrics, window_size=5)

        html = render_control_chart_xbar(metrics, dept, MetricType.UTI, spc_result)

        # 应该能正常渲染
        assert isinstance(html, str)
        assert "plotly" in html.lower()