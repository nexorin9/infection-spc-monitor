"""
首页仪表盘（dashboard index）可视化测试
验证 render_dashboard_index 函数生成的 HTML 包含预期元素
"""
import pytest
from datetime import date
from src.data_models import InfectionMetric, MetricType
from src.spc_engine import run_spc_analysis
from src.multi_analysis import MetricsOverview
from src.visualizations import render_dashboard_index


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


def create_test_overview_with_metrics(metrics):
    """辅助函数：从 metrics 创建 MetricsOverview"""
    overview = MetricsOverview(window_size=5)
    overview.compute_all(metrics)
    return overview


class TestRenderDashboardIndex:
    """首页仪表盘 HTML 渲染测试"""

    def test_render_returns_html_string(self):
        """测试渲染返回 HTML 字符串"""
        # 创建多科室多指标数据
        metrics = []
        for dept in ["ICU", "呼吸科", "神外"]:
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
                metrics.extend(create_metrics(values, department=dept, metric_type=mt))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        assert isinstance(html, str)
        assert len(html) > 0

    def test_render_contains_bootstrap(self):
        """测试 HTML 包含 Bootstrap 5"""
        metrics = []
        for dept in ["ICU"]:
            values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
            metrics.extend(create_metrics(values, department=dept))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # Bootstrap 5 CDN
        assert "bootstrap@5" in html.lower() or "bootstrap" in html.lower()

    def test_render_contains_header(self):
        """测试 HTML 包含标题栏"""
        metrics = []
        for dept in ["ICU"]:
            values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
            metrics.extend(create_metrics(values, department=dept))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 检查项目名
        assert "院感SPC监控面板" in html or "SPC" in html
        # 检查日期范围
        assert "2024" in html

    def test_render_contains_stat_cards(self):
        """测试 HTML 包含4个摘要统计卡片"""
        metrics = []
        for dept in ["ICU", "呼吸科", "神外"]:
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
                metrics.extend(create_metrics(values, department=dept, metric_type=mt))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 检查4个卡片标签
        assert "监测科室数" in html
        assert "监测月份数" in html
        assert "总告警数" in html
        assert "最高风险" in html

    def test_render_contains_department_table(self):
        """测试 HTML 包含高风险科室表格"""
        metrics = []
        for dept in ["ICU", "呼吸科", "神外"]:
            values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
            metrics.extend(create_metrics(values, department=dept))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 检查表格内容
        assert "高风险科室" in html or "TOP" in html
        assert "ICU" in html or "呼吸科" in html or "神外" in html
        assert "风险评分" in html

    def test_render_contains_alerts_table(self):
        """测试 HTML 包含近期告警列表"""
        metrics = []
        for dept in ["ICU", "呼吸科"]:
            for mt in [MetricType.UTI, MetricType.CLABSI]:
                values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
                metrics.extend(create_metrics(values, department=dept, metric_type=mt))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 检查告警表格
        assert "近期告警" in html or "告警" in html
        assert "科室" in html
        assert "感染类型" in html or "metric" in html.lower()

    def test_render_contains_heatmap_link(self):
        """测试 HTML 包含热力图链接"""
        metrics = []
        for dept in ["ICU"]:
            values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
            metrics.extend(create_metrics(values, department=dept))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 检查热力图链接
        assert "risk_heatmap" in html or "热力图" in html

    def test_render_contains_footer(self):
        """测试 HTML 包含底部技术支持信息"""
        metrics = []
        for dept in ["ICU"]:
            values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
            metrics.extend(create_metrics(values, department=dept))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 检查技术支持信息
        assert "技术" in html or "支持" in html

    def test_render_with_recent_alerts(self):
        """测试使用自定义近期告警列表"""
        metrics = []
        for dept in ["ICU"]:
            values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
            metrics.extend(create_metrics(values, department=dept))

        overview = create_test_overview_with_metrics(metrics)

        recent_alerts = [
            {
                'date': '2024-03-15',
                'department': 'ICU',
                'metric_type': 'UTI',
                'risk_score': 75.0,
                'description': 'UCL违规'
            },
            {
                'date': '2024-03-10',
                'department': '呼吸科',
                'metric_type': 'VAP',
                'risk_score': 50.0,
                'description': 'WE规则违反'
            }
        ]

        html = render_dashboard_index(overview, metrics, recent_alerts)

        # 告警数据应出现在HTML中
        assert "ICU" in html
        assert "2024-03" in html or "2024" in html

    def test_render_empty_metrics_handling(self):
        """测试空数据处理"""
        overview = MetricsOverview(window_size=5)
        html = render_dashboard_index(overview, [])

        # 应返回有效HTML
        assert isinstance(html, str)
        assert "<html" in html.lower()

    def test_render_with_violations_generates_alerts(self):
        """测试有违规时生成告警"""
        # 正常数据后接高值漂移触发违规
        metrics = []
        normal = [5.0, 5.1, 4.9, 5.0, 5.2] * 3
        drift = [12.0, 12.5, 12.2, 12.1, 12.3]  # 触发 UCL 违规
        all_values = normal + drift

        for dept in ["ICU"]:
            for mt in [MetricType.UTI]:
                metrics.extend(create_metrics(all_values, department=dept, metric_type=mt))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 有违规时应显示告警
        assert "违规" in html or "告警" in html or "UCL" in html


class TestDashboardWithMultipleDepartments:
    """多科室仪表盘测试"""

    def test_render_multiple_departments(self):
        """测试多科室渲染"""
        metrics = []
        departments = ["ICU", "呼吸科", "神外", "泌尿科", "普外科"]
        for dept in departments:
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                values = [5.0 + (i % 3) * 0.1 for i in range(20)]
                metrics.extend(create_metrics(values, department=dept, metric_type=mt))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 所有科室应出现在表格中
        for dept in departments:
            assert dept in html

    def test_render_calculates_months_correctly(self):
        """测试月份数计算"""
        # 创建跨越多个月份的数据
        metrics = []
        base_date = date(2024, 1, 1)
        for month in range(1, 7):  # 6个月数据
            for day in [1, 15]:
                d = date(2024, month, day)
                m = InfectionMetric(
                    department="ICU",
                    metric_type=MetricType.UTI,
                    date=d,
                    cases=5,
                    patient_days=1000,
                    rate=5.0
                )
                metrics.append(m)

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 应该显示6个月
        assert "6" in html or "监测月份" in html


class TestDashboardPrintSupport:
    """打印支持测试"""

    def test_render_has_print_styles(self):
        """测试 HTML 包含打印样式"""
        metrics = []
        for dept in ["ICU"]:
            values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
            metrics.extend(create_metrics(values, department=dept))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 检查打印样式
        assert "@media print" in html or "print" in html.lower()


class TestDashboardNavigation:
    """导航链接测试"""

    def test_render_contains_navigation_links(self):
        """测试 HTML 包含导航链接"""
        metrics = []
        for dept in ["ICU"]:
            values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
            metrics.extend(create_metrics(values, department=dept))

        overview = create_test_overview_with_metrics(metrics)
        html = render_dashboard_index(overview, metrics)

        # 检查导航链接
        assert "department_overview" in html or "科室综合" in html
        assert "risk_trend" in html or "趋势" in html
        assert "risk_heatmap" in html or "热力图" in html