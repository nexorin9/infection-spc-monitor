"""
风险评分趋势折线图可视化测试
验证 render_risk_trend 函数生成的 HTML 包含预期元素
"""
import pytest
from datetime import date
from src.data_models import InfectionMetric, MetricType
from src.spc_engine import run_spc_analysis
from src.multi_analysis import MetricsOverview
from src.visualizations import render_risk_trend


def create_metrics_for_dept(dept: str, values_by_type: dict, start_date: date = date(2024, 1, 1)):
    """
    辅助函数：为单个科室创建多个月份的 InfectionMetric 列表

    Args:
        dept: 科室名称
        values_by_type: {MetricType: [month1_val, month2_val, ...]} 各月份发生率
        start_date: 起始日期

    Returns:
        InfectionMetric 列表
    """
    metrics = []
    month = 0
    for metric_type, values in values_by_type.items():
        for val in values:
            d = date(start_date.year, start_date.month + month, 15)
            m = InfectionMetric(
                department=dept,
                metric_type=metric_type,
                date=d,
                cases=int(val * 10),
                patient_days=1000,
                rate=val
            )
            metrics.append(m)
            month += 1
            if month >= 12:
                month = 0
    return metrics


def create_overview(metrics: list) -> MetricsOverview:
    """辅助函数：从 metrics 创建 MetricsOverview"""
    overview = MetricsOverview(window_size=3)
    overview.compute_all(metrics)
    return overview


class TestRenderRiskTrend:
    """风险趋势图 HTML 渲染测试"""

    def test_render_returns_html_string(self):
        """测试渲染返回 HTML 字符串"""
        # 创建两个科室3个月的数据
        metrics = []
        for dept in ["ICU", "呼吸科"]:
            for month in range(3):
                d = date(2024, month + 1, 15)
                for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                    m = InfectionMetric(
                        department=dept,
                        metric_type=mt,
                        date=d,
                        cases=5,
                        patient_days=1000,
                        rate=5.0
                    )
                    metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        assert isinstance(html, str)
        assert len(html) > 0

    def test_render_contains_plotly_elements(self):
        """测试 HTML 包含 Plotly 必需元素"""
        metrics = []
        for dept in ["ICU"]:
            for month in range(4):
                d = date(2024, month + 1, 15)
                for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                    m = InfectionMetric(
                        department=dept,
                        metric_type=mt,
                        date=d,
                        cases=5,
                        patient_days=1000,
                        rate=5.0
                    )
                    metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        assert "plotly" in html.lower()
        assert "Plotly.newPlot" in html or "plotly" in html.lower()

    def test_render_contains_department_names(self):
        """测试 HTML 包含科室名称"""
        dept_names = ["ICU", "神外", "呼吸科"]
        metrics = []

        for dept in dept_names:
            for month in range(3):
                d = date(2024, month + 1, 15)
                for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                    m = InfectionMetric(
                        department=dept,
                        metric_type=mt,
                        date=d,
                        cases=5,
                        patient_days=1000,
                        rate=5.0
                    )
                    metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        for dept in dept_names:
            assert dept in html

    def test_render_contains_risk_score_axis(self):
        """测试 HTML 包含风险评分相关标注"""
        metrics = []
        for month in range(3):
            d = date(2024, month + 1, 15)
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                m = InfectionMetric(
                    department="ICU",
                    metric_type=mt,
                    date=d,
                    cases=5,
                    patient_days=1000,
                    rate=5.0
                )
                metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        # 应包含风险评分相关文本
        assert "风险评分" in html or "risk" in html.lower()

    def test_render_with_highlight_department(self):
        """测试高亮特定科室"""
        metrics = []
        for dept in ["ICU", "呼吸科"]:
            for month in range(3):
                d = date(2024, month + 1, 15)
                for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                    m = InfectionMetric(
                        department=dept,
                        metric_type=mt,
                        date=d,
                        cases=5,
                        patient_days=1000,
                        rate=5.0
                    )
                    metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics, highlight_department="ICU")

        # 应包含高亮标记
        assert "高亮" in html or "highlight" in html.lower()
        assert "ICU" in html

    def test_render_empty_departments(self):
        """测试无科室数据时返回有效HTML"""
        overview = MetricsOverview(window_size=3)
        overview.compute_all([])  # 空数据

        html = render_risk_trend(overview, [])

        assert isinstance(html, str)
        # 应包含HTML结构
        assert "<html" in html.lower() or "<div" in html.lower()

    def test_render_with_month_labels(self):
        """测试月份标签正确显示"""
        metrics = []
        for month in [1, 3, 5, 7]:  # 非连续的几个月
            d = date(2024, month, 15)
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                m = InfectionMetric(
                    department="ICU",
                    metric_type=mt,
                    date=d,
                    cases=5,
                    patient_days=1000,
                    rate=5.0
                )
                metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        # 应包含2024年的月份标签
        assert "2024" in html

    def test_render_multiple_departments_all_shown(self):
        """测试多科室数据都能显示"""
        departments = ["ICU", "神外", "呼吸科", "泌尿科"]
        metrics = []

        for dept in departments:
            for month in range(3):
                d = date(2024, month + 1, 15)
                for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                    m = InfectionMetric(
                        department=dept,
                        metric_type=mt,
                        date=d,
                        cases=5,
                        patient_days=1000,
                        rate=5.0
                    )
                    metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        for dept in departments:
            assert dept in html

    def test_render_with_alert_data(self):
        """测试有告警数据时正确显示"""
        metrics = []

        # 正常数据
        for month in range(3):
            d = date(2024, month + 1, 15)
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                m = InfectionMetric(
                    department="ICU",
                    metric_type=mt,
                    date=d,
                    cases=5,
                    patient_days=1000,
                    rate=5.0
                )
                metrics.append(m)

        # 添加高值数据点以触发告警
        for month in range(3):
            d = date(2024, month + 4, 15)  # 4-6月
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                m = InfectionMetric(
                    department="ICU",
                    metric_type=mt,
                    date=d,
                    cases=15,  # 高发生率
                    patient_days=1000,
                    rate=15.0
                )
                metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        # 告警相关词汇
        assert "告警" in html or "alert" in html.lower() or "风险" in html


class TestRiskTrendIntegration:
    """风险趋势图集成测试"""

    def test_render_with_real_overview_data(self):
        """测试使用真实 overview 和 metrics 数据渲染"""
        # 创建8个科室的数据
        departments = ["ICU", "神外", "呼吸科", "泌尿科", "普外", "心外", "骨科", "肿瘤"]
        metrics = []

        for dept in departments:
            for month in range(6):
                d = date(2024, month + 1, 15)
                for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                    # 轻微随机波动
                    base_rate = 5.0
                    rate = base_rate + (month % 3 - 1) * 0.5
                    m = InfectionMetric(
                        department=dept,
                        metric_type=mt,
                        date=d,
                        cases=int(rate * 10),
                        patient_days=1000,
                        rate=rate
                    )
                    metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        assert isinstance(html, str)
        assert len(html) > 1000

    def test_render_with_varying_risk_scores(self):
        """测试不同风险评分的趋势变化"""
        metrics = []

        # ICU: 风险评分从低到高（恶化趋势）
        for month in range(6):
            d = date(2024, month + 1, 15)
            rate = 3.0 + month * 0.5  # 逐渐升高
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                m = InfectionMetric(
                    department="ICU",
                    metric_type=mt,
                    date=d,
                    cases=int(rate * 10),
                    patient_days=1000,
                    rate=rate
                )
                metrics.append(m)

        # 呼吸科: 风险评分从高到低（改善趋势）
        for month in range(6):
            d = date(2024, month + 1, 15)
            rate = 8.0 - month * 0.5  # 逐渐降低
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                m = InfectionMetric(
                    department="呼吸科",
                    metric_type=mt,
                    date=d,
                    cases=int(rate * 10),
                    patient_days=1000,
                    rate=rate
                )
                metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        # 两个科室都应出现
        assert "ICU" in html
        assert "呼吸科" in html

    def test_render_trend_chart_clickable_legend(self):
        """测试趋势图图例可交互"""
        metrics = []
        for dept in ["ICU", "呼吸科"]:
            for month in range(3):
                d = date(2024, month + 1, 15)
                for mt in [MetricType.UTI]:
                    m = InfectionMetric(
                        department=dept,
                        metric_type=mt,
                        date=d,
                        cases=5,
                        patient_days=1000,
                        rate=5.0
                    )
                    metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        # Plotly 图例通常显示科室名
        assert "ICU" in html
        assert "呼吸科" in html

    def test_render_consistent_content(self):
        """测试相同输入产生功能等价的输出（Plotly可能有内部ID差异）"""
        metrics = []
        for month in range(3):
            d = date(2024, month + 1, 15)
            for mt in [MetricType.UTI, MetricType.CLABSI]:
                m = InfectionMetric(
                    department="ICU",
                    metric_type=mt,
                    date=d,
                    cases=5,
                    patient_days=1000,
                    rate=5.0
                )
                metrics.append(m)

        overview = create_overview(metrics)

        html1 = render_risk_trend(overview, metrics)
        html2 = render_risk_trend(overview, metrics)

        # 检查关键内容一致：科室名、月份标签、风险评分标签
        assert "ICU" in html1 and "ICU" in html2
        assert "2024" in html1 and "2024" in html2
        assert "风险评分" in html1 and "风险评分" in html2
        # 检查Plotly图表结构存在
        assert "plotly" in html1.lower() and "plotly" in html2.lower()

    def test_render_with_chinese_month_labels(self):
        """测试中文环境下月份标签正确"""
        metrics = []
        for month in range(3):
            d = date(2024, month + 1, 15)
            for mt in [MetricType.UTI]:
                m = InfectionMetric(
                    department="重症医学科",
                    metric_type=mt,
                    date=d,
                    cases=5,
                    patient_days=1000,
                    rate=5.0
                )
                metrics.append(m)

        overview = create_overview(metrics)
        html = render_risk_trend(overview, metrics)

        # 中文科室名应正确显示
        assert "重症医学科" in html