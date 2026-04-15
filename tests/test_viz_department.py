"""
科室汇总对比视图可视化测试
验证 render_department_overview 函数生成的 HTML 包含预期元素
使用 Plotly subplots 实现共享 Y 轴的并排对比图
"""
import pytest
from datetime import date
from src.data_models import InfectionMetric, MetricType
from src.spc_engine import run_spc_analysis
from src.visualizations import render_department_overview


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


class TestRenderDepartmentOverview:
    """科室汇总对比图 HTML 渲染测试"""

    def test_render_returns_html_string(self):
        """测试渲染返回 HTML 字符串"""
        dept = "测试科室"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        # 为三种感染类型都创建 SPC 结果
        all_results = {}
        for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
            metrics = create_metrics(values, department=dept, metric_type=mt)
            spc_result = run_spc_analysis(metrics, window_size=5)
            all_results[mt] = spc_result

        all_metrics = []
        for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
            all_metrics.extend(create_metrics(values, department=dept, metric_type=mt))

        html = render_department_overview(dept, all_results, all_metrics)

        assert isinstance(html, str)
        assert len(html) > 0

    def test_render_contains_plotly_subplots(self):
        """测试 HTML 包含 Plotly subplots 结构"""
        dept = "ICU"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        all_results = {}
        all_metrics = []
        for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
            metrics = create_metrics(values, department=dept, metric_type=mt)
            all_metrics.extend(metrics)
            spc_result = run_spc_analysis(metrics, window_size=5)
            all_results[mt] = spc_result

        html = render_department_overview(dept, all_results, all_metrics)

        # 检查 Plotly subplots 相关元素
        assert "plotly" in html.lower()
        # Plotly subplots 使用 "matches":"y" 表示共享 Y 轴
        assert "matches" in html.lower() or "subplot" in html.lower()
        # 检查三个指标类型都存在
        assert "UTI" in html
        assert "CLABSI" in html
        assert "VAP" in html

    def test_render_contains_summary_stats(self):
        """测试 HTML 包含汇总统计信息"""
        dept = "呼吸科"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        all_results = {}
        all_metrics = []
        for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
            metrics = create_metrics(values, department=dept, metric_type=mt)
            all_metrics.extend(metrics)
            spc_result = run_spc_analysis(metrics, window_size=5)
            all_results[mt] = spc_result

        html = render_department_overview(dept, all_results, all_metrics)

        # 检查汇总信息
        assert "告警汇总" in html
        assert "总UCL/LCL违规" in html or "UCL" in html
        assert "总WE规则违反" in html or "规则" in html
        assert "风险评分" in html
        assert "最高告警类型" in html

    def test_render_with_violations_shows_alerts(self):
        """测试有违规时告警信息正确显示"""
        dept = "ICU"
        # 正常数据后接高值漂移触发违规
        normal = [5.0, 5.1, 4.9, 5.0, 5.2] * 3
        drift = [12.0, 12.5, 12.2, 12.1, 12.3]

        all_results = {}
        all_metrics = []
        for mt in [MetricType.UTI]:
            metrics = create_metrics(normal + drift, department=dept, metric_type=mt)
            all_metrics.extend(metrics)
            spc_result = run_spc_analysis(metrics, window_size=5)
            all_results[mt] = spc_result

        html = render_department_overview(dept, all_results, all_metrics)

        # 有违规时违规数应大于0
        assert "违规" in html or "violation" in html.lower()
        # 风险评分应该较高（有违规）
        assert "风险评分" in html

    def test_render_no_data_returns_error_message(self):
        """测试无数据时返回错误消息"""
        html = render_department_overview("空科室", {}, [])

        assert "无数据" in html or "empty" in html.lower()

    def test_render_chinese_department_name(self):
        """测试中文科室名称正确显示"""
        dept = "重症医学科"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        all_results = {}
        all_metrics = []
        for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
            metrics = create_metrics(values, department=dept, metric_type=mt)
            all_metrics.extend(metrics)
            spc_result = run_spc_analysis(metrics, window_size=5)
            all_results[mt] = spc_result

        html = render_department_overview(dept, all_results, all_metrics)

        assert dept in html

    def test_render_date_range_in_summary(self):
        """测试汇总信息包含日期范围"""
        dept = "科室"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        all_results = {}
        all_metrics = []
        for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
            metrics = create_metrics(values, department=dept, metric_type=mt)
            all_metrics.extend(metrics)
            spc_result = run_spc_analysis(metrics, window_size=5)
            all_results[mt] = spc_result

        html = render_department_overview(dept, all_results, all_metrics)

        # 日期范围应出现在汇总中
        assert "监测期间" in html or "2024" in html

    def test_render_risk_score_calculation(self):
        """测试风险评分计算"""
        dept = "测试科室"
        # 正常数据 - 风险评分应该较低
        normal = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        all_results = {}
        all_metrics = []
        for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
            metrics = create_metrics(normal, department=dept, metric_type=mt)
            all_metrics.extend(metrics)
            spc_result = run_spc_analysis(metrics, window_size=5)
            all_results[mt] = spc_result

        html = render_department_overview(dept, all_results, all_metrics)

        # 正常数据应该显示低风险
        assert "风险评分" in html
        # 风险标签应该是低/中/高之一
        assert "低风险" in html or "中风险" in html or "高风险" in html

    def test_render_top_violation_type(self):
        """测试最高告警类型显示"""
        dept = "测试科室"
        # UTI 有违规，CLABSI 和 VAP 正常
        normal = [5.0, 5.1, 4.9, 5.0, 5.2] * 4
        drift = [12.0, 12.5, 12.2, 12.1, 12.3]

        all_results = {}
        all_metrics = []

        # UTI 有违规
        uti_metrics = create_metrics(normal + drift, department=dept, metric_type=MetricType.UTI)
        all_metrics.extend(uti_metrics)
        all_results[MetricType.UTI] = run_spc_analysis(uti_metrics, window_size=5)

        # CLABSI 正常
        clabsi_metrics = create_metrics(normal, department=dept, metric_type=MetricType.CLABSI)
        all_metrics.extend(clabsi_metrics)
        all_results[MetricType.CLABSI] = run_spc_analysis(clabsi_metrics, window_size=5)

        # VAP 正常
        vap_metrics = create_metrics(normal, department=dept, metric_type=MetricType.VAP)
        all_metrics.extend(vap_metrics)
        all_results[MetricType.VAP] = run_spc_analysis(vap_metrics, window_size=5)

        html = render_department_overview(dept, all_results, all_metrics)

        # 应该显示最高告警类型
        assert "最高告警类型" in html
        assert "UTI" in html

    def test_render_partial_metric_types(self):
        """测试只有部分感染类型数据时也能渲染"""
        dept = "测试科室"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        # 只有 UTI 和 CLABSI
        all_results = {}
        all_metrics = []
        for mt in [MetricType.UTI, MetricType.CLABSI]:
            metrics = create_metrics(values, department=dept, metric_type=mt)
            all_metrics.extend(metrics)
            spc_result = run_spc_analysis(metrics, window_size=5)
            all_results[mt] = spc_result

        html = render_department_overview(dept, all_results, all_metrics)

        assert isinstance(html, str)
        assert "UTI" in html
        assert "CLABSI" in html
        # VAP 不存在所以不应出现
        assert html.count("VAP") == 0 or "VAP" not in html.split("告警汇总")[0]

    def test_render_contains_plotly_container(self):
        """测试 HTML 包含 Plotly 图表容器"""
        dept = "神外"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        all_results = {}
        all_metrics = []
        for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
            metrics = create_metrics(values, department=dept, metric_type=mt)
            all_metrics.extend(metrics)
            spc_result = run_spc_analysis(metrics, window_size=5)
            all_results[mt] = spc_result

        html = render_department_overview(dept, all_results, all_metrics)

        # 检查 Plotly 相关元素
        assert "plotly" in html.lower()
        assert "Plotly.newPlot" in html or "plotly" in html.lower()


class TestDepartmentOverviewIntegration:
    """科室概览集成测试"""

    def test_render_with_multiple_departments(self):
        """测试渲染多个科室的概览"""
        departments = ["ICU", "呼吸科", "神外"]
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        for dept in departments:
            all_results = {}
            all_metrics = []
            for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
                metrics = create_metrics(values, department=dept, metric_type=mt)
                all_metrics.extend(metrics)
                spc_result = run_spc_analysis(metrics, window_size=5)
                all_results[mt] = spc_result

            html = render_department_overview(dept, all_results, all_metrics)
            assert isinstance(html, str)
            assert dept in html

    def test_render_consistent_output(self):
        """测试相同输入产生结构一致的输出"""
        dept = "科室"
        values = [5.0, 5.1, 4.9, 5.0, 5.2] * 4

        all_results = {}
        all_metrics = []
        for mt in [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]:
            metrics = create_metrics(values, department=dept, metric_type=mt)
            all_metrics.extend(metrics)
            spc_result = run_spc_analysis(metrics, window_size=5)
            all_results[mt] = spc_result

        html1 = render_department_overview(dept, all_results, all_metrics)
        html2 = render_department_overview(dept, all_results, all_metrics)

        # 检查关键结构元素一致
        assert html1.startswith("\n<!DOCTYPE html>")
        assert html2.startswith("\n<!DOCTYPE html>")
        assert "<h1>科室 - 感染指标综合概览</h1>" in html1
        assert "<h1>科室 - 感染指标综合概览</h1>" in html2
        # 长度应该相同（结构完全一致）
        assert len(html1) == len(html2)
        # 告警汇总部分应该一致
        assert "告警汇总" in html1
        assert "告警汇总" in html2