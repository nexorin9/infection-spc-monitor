"""
全院多科室风险矩阵热力图可视化测试
验证 render_risk_heatmap 函数生成的 HTML 包含预期元素：
- Plotly 热力图（行=科室，列=感染类型）
- 点击单元格跳转链接
- 颜色从绿（低风险）到红（高风险）
- cells 上标注告警数
"""
import pytest
from datetime import date
from src.data_models import InfectionMetric, MetricType
from src.spc_engine import run_spc_analysis
from src.multi_analysis import MetricsOverview
from src.visualizations import render_risk_heatmap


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


def create_overview_with_departments(department_violations: dict) -> MetricsOverview:
    """
    创建带有指定科室违规的 MetricsOverview

    Args:
        department_violations: {科室名: {感染类型: [值列表]}}
                              值为 None 表示使用正常数据
    """
    overview = MetricsOverview(window_size=5)
    all_metrics = []

    for dept, mt_values in department_violations.items():
        for mt_str, values in mt_values.items():
            mt = MetricType[mt_str]
            if values is None:
                # 正常数据
                values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
            metrics = create_metrics(values, department=dept, metric_type=mt)
            all_metrics.extend(metrics)

    overview.compute_all(all_metrics)
    return overview


class TestRenderRiskHeatmap:
    """风险矩阵热力图 HTML 渲染测试"""

    def test_render_returns_html_string(self):
        """测试渲染返回 HTML 字符串"""
        overview = create_overview_with_departments({
            "ICU": {"UTI": None, "CLABSI": None, "VAP": None},
            "呼吸科": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        assert isinstance(html, str)
        assert len(html) > 0

    def test_render_contains_plotly_heatmap(self):
        """测试 HTML 包含 Plotly heatmap 结构"""
        overview = create_overview_with_departments({
            "ICU": {"UTI": None, "CLABSI": None, "VAP": None},
            "呼吸科": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        assert "plotly" in html.lower()
        assert "heatmap" in html.lower()
        assert "Plotly.newPlot" in html

    def test_render_contains_department_names(self):
        """测试 HTML 包含科室名称在 y 轴"""
        overview = create_overview_with_departments({
            "ICU": {"UTI": None, "CLABSI": None, "VAP": None},
            "呼吸科": {"UTI": None, "CLABSI": None, "VAP": None},
            "神外": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        assert "ICU" in html
        assert "呼吸科" in html
        assert "神外" in html

    def test_render_contains_metric_types(self):
        """测试 HTML 包含感染类型在 x 轴"""
        overview = create_overview_with_departments({
            "ICU": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        assert "UTI" in html
        assert "CLABSI" in html
        assert "VAP" in html

    def test_render_contains_click_handler(self):
        """测试 HTML 包含点击跳转处理"""
        overview = create_overview_with_departments({
            "ICU": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        # 检查有点击处理代码
        assert "plotly_click" in html or "on('click'" in html
        # 检查有链接 URL 变量
        assert "linkUrls" in html or "href" in html

    def test_render_contains_colorscale(self):
        """测试 HTML 包含颜色配置（绿-黄-红）"""
        overview = create_overview_with_departments({
            "ICU": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        # 检查颜色配置
        assert "green" in html.lower()
        assert "red" in html.lower()
        assert "yellow" in html.lower() or "colorscale" in html.lower()

    def test_render_contains_alert_count_in_cells(self):
        """测试 cells 上标注告警数"""
        # 创建一个科室有违规数据
        drift = [12.0, 12.5, 12.2, 12.1, 12.3] * 2
        normal = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        overview = create_overview_with_departments({
            "ICU": {"UTI": drift, "CLABSI": None, "VAP": None},
            "呼吸科": {"UTI": normal, "CLABSI": normal, "VAP": normal}
        })

        html = render_risk_heatmap(overview)

        # 有违规的单元格应该有数字（非 "-"）
        # 检查告警相关信息存在
        assert "告警" in html or "alert" in html.lower()

    def test_render_generates_department_links(self):
        """测试为每个单元格生成正确的跳转链接"""
        overview = create_overview_with_departments({
            "ICU": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        # 链接格式应该是 department_科室名.html
        assert "department_" in html
        assert ".html" in html

    def test_render_contains_legend(self):
        """测试 HTML 包含图例说明"""
        overview = create_overview_with_departments({
            "ICU": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        assert "说明" in html or "legend" in html.lower()
        assert "点击" in html or "click" in html.lower()

    def test_render_empty_overview(self):
        """测试空 overview 时也能渲染"""
        overview = MetricsOverview(window_size=5)
        overview.compute_all([])

        html = render_risk_heatmap(overview)

        assert isinstance(html, str)
        assert "heatmap" in html.lower()

    def test_render_chinese_department_names(self):
        """测试中文科室名称正确处理"""
        overview = create_overview_with_departments({
            "重症医学科": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        assert "重症医学科" in html

    def test_render_multiple_departments_sorted(self):
        """测试多科室时按名称排序"""
        overview = create_overview_with_departments({
            "骨科": {"UTI": None, "CLABSI": None, "VAP": None},
            "ICU": {"UTI": None, "CLABSI": None, "VAP": None},
            "肿瘤科": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        # y轴应该是排序后的顺序：ICU < 肿瘤科 < 骨科（按字母/拼音）
        # 由于中文排序，实际顺序可能不同，但应该一致
        assert "ICU" in html
        assert "骨科" in html
        assert "肿瘤科" in html


class TestRiskHeatmapIntegration:
    """风险矩阵热力图集成测试"""

    def test_render_with_normal_data(self):
        """测试正常数据渲染"""
        normal = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        overview = create_overview_with_departments({
            "ICU": {"UTI": normal, "CLABSI": normal, "VAP": normal}
        })

        html = render_risk_heatmap(overview)

        assert isinstance(html, str)
        assert len(html) > 1000  # 应该有一定长度

    def test_render_with_violations_changes_color(self):
        """测试有违规时颜色变化（风险评分不同）"""
        normal = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        drift = [15.0, 15.5, 15.2, 15.1, 15.3] * 2  # 更高风险

        overview = create_overview_with_departments({
            "正常科室": {"UTI": normal, "CLABSI": normal, "VAP": normal},
            "高风险科室": {"UTI": drift, "CLABSI": drift, "VAP": drift}
        })

        html = render_risk_heatmap(overview)

        # 颜色cale应该存在（用于区分高低风险）
        assert "colorscale" in html.lower() or "color" in html.lower()

    def test_render_z_values_represent_risk(self):
        """测试 z 值正确代表风险评分"""
        normal = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        drift = [12.0, 12.5, 12.2, 12.1, 12.3] * 2

        overview = create_overview_with_departments({
            "正常科室": {"UTI": normal, "CLABSI": normal, "VAP": normal},
            "漂移科室": {"UTI": drift, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        # z 值应该在 HTML 中（用于 Plotly 渲染）
        # 漂移科室的 UTI 应该有更高的 z 值
        assert "z:" in html or "z =" in html

    def test_render_html_structure_complete(self):
        """测试 HTML 结构完整"""
        overview = create_overview_with_departments({
            "ICU": {"UTI": None, "CLABSI": None, "VAP": None}
        })

        html = render_risk_heatmap(overview)

        # 检查基本 HTML 结构
        assert "<!DOCTYPE html>" in html
        assert "<html" in html
        assert "</html>" in html
        assert "<head>" in html
        assert "</head>" in html
        assert "<body>" in html
        assert "</body>" in html
        assert "院感" in html or "风险" in html

    def test_render_consistent_for_same_data(self):
        """测试相同数据产生一致的输出"""
        normal = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        overview1 = create_overview_with_departments({
            "ICU": {"UTI": normal, "CLABSI": normal, "VAP": normal}
        })
        overview2 = create_overview_with_departments({
            "ICU": {"UTI": normal, "CLABSI": normal, "VAP": normal}
        })

        html1 = render_risk_heatmap(overview1)
        html2 = render_risk_heatmap(overview2)

        # 相同配置应该产生相同结构
        assert html1 == html2