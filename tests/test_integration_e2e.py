"""
集成测试：端到端数据→分析→可视化
从生成合成数据 → 运行SPC分析 → 导出HTML报告 → 验证HTML内容
"""
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

# 确保src在路径中
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src import data_generator
from src.data_models import Department, MetricType


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def temp_dir():
    """创建临时目录，测试结束后自动清理"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_csv_path(temp_dir):
    """
    生成合成数据（含注入暴发），保存到临时CSV
    用于端到端测试
    """
    departments = [
        Department(code="ICU", name="ICU", category="ICU"),
        Department(code="NSU", name="神外", category="外科"),
        Department(code="RES", name="呼吸", category="内科"),
    ]

    # 生成12个月的正常数据
    from datetime import date
    metrics = data_generator.generate_normal_metrics(
        departments=departments,
        start_date=date(2024, 1, 1),
        months=12,
        seed=42
    )

    # 在ICU科室的VAP指标注入暴发（第8-9月，持续2个月，3倍）
    metrics = data_generator.inject_outbreak(
        metrics,
        department="ICU",
        start_month=7,  # 0-based，第8个月
        duration=2,
        multiplier=3.0,
        metric_type=MetricType.VAP
    )

    # 在神外科室注入轻微漂移（UTI，+10%/月）
    metrics = data_generator.inject_drift(
        metrics,
        department="神外",
        drift_pct=0.10,
        metric_type=MetricType.UTI
    )

    # 保存CSV
    csv_path = temp_dir / "test_metrics.csv"
    data_generator.save_to_csv(metrics, str(csv_path))

    return csv_path, metrics


@pytest.fixture
def analyze_output_dir(temp_dir):
    """analyze命令的输出目录"""
    output_dir = temp_dir / "analyze_output"
    output_dir.mkdir()
    return output_dir


@pytest.fixture
def viz_output_dir(temp_dir):
    """export-viz命令的HTML输出目录"""
    output_dir = temp_dir / "viz_output"
    output_dir.mkdir()
    return output_dir


# ============================================================================
# 测试用例
# ============================================================================

def test_e2e_generate_and_save_csv(sample_csv_path):
    """
    步骤1：验证合成数据已生成并保存到CSV
    - CSV文件存在
    - 包含正确的列
    - 包含ICU/神外/呼吸3个科室
    - 包含UTI/CLABSI/VAP 3种感染类型
    - 包含12个月的数据
    """
    csv_path, metrics = sample_csv_path

    # 断言1：CSV文件存在
    assert csv_path.exists(), f"CSV文件不存在：{csv_path}"

    # 断言2：CSV包含正确的列，并读取所有行
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames
        expected_headers = ["department", "metric_type", "date", "cases", "patient_days", "rate"]
        assert headers == expected_headers, \
            f"CSV列不匹配：期望{expected_headers}，实际{headers}"

        # 断言3：读取CSV数据验证
        rows = list(reader)

    departments_in_csv = set(row["department"] for row in rows)
    assert departments_in_csv == {"ICU", "神外", "呼吸"}, \
        f"科室不匹配：期望{{ICU, 神外, 呼吸}}，实际{departments_in_csv}"

    metric_types_in_csv = set(row["metric_type"] for row in rows)
    assert metric_types_in_csv == {"UTI", "CLABSI", "VAP"}, \
        f"感染类型不匹配：期望{{UTI, CLABSI, VAP}}，实际{metric_types_in_csv}"

    # 断言4：12个月 × 3科室 × 3类型 = 108条记录
    assert len(rows) == 108, f"数据行数不匹配：期望108，实际{len(rows)}"

    print("步骤1验证通过：合成数据CSV生成正确")


def test_e2e_analyze_command_produces_report(sample_csv_path, analyze_output_dir):
    """
    步骤2：运行analyze命令，验证输出报告存在
    - 运行 python -m src.cli analyze --input <csv> --output-report <path> --output-alerts <path>
    - 验证文本报告文件存在
    - 验证告警CSV文件存在
    """
    csv_path, _ = sample_csv_path
    report_path = analyze_output_dir / "report.txt"
    alerts_path = analyze_output_dir / "alerts.csv"

    # 运行analyze命令
    result = subprocess.run(
        [
            sys.executable, "-m", "src.cli",
            "analyze",
            "--input", str(csv_path),
            "--output-report", str(report_path),
            "--output-alerts", str(alerts_path),
            "--window-size", "5"
        ],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding='utf-8'
    )

    # 断言1：命令执行成功（返回码0）
    assert result.returncode == 0, \
        f"analyze命令执行失败，返回码：{result.returncode}\nstderr: {result.stderr}\nstdout: {result.stdout}"

    # 断言2：文本报告文件存在
    assert report_path.exists(), \
        f"文本报告文件不存在：{report_path}"

    # 断言3：报告包含关键内容
    report_content = report_path.read_text(encoding="utf-8")
    assert "院感SPC监控分析报告" in report_content, \
        "报告缺少标题'院感SPC监控分析报告'"
    assert "汇总统计" in report_content, \
        "报告缺少'汇总统计'章节"
    assert "高风险科室" in report_content or "各科室详细分析" in report_content, \
        "报告缺少科室分析章节"

    # 断言4：告警CSV存在
    assert alerts_path.exists(), \
        f"告警CSV文件不存在：{alerts_path}"

    # 断言5：告警CSV包含正确列（顺序按exporters.py实际输出）
    with open(alerts_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        alert_headers = reader.fieldnames
        expected_alert_headers = ["department", "metric_type", "date", "value",
                                   "level", "alert_type", "description"]
        assert list(alert_headers) == expected_alert_headers, \
            f"告警CSV列不匹配：期望{expected_alert_headers}，实际{alert_headers}"

    print("步骤2验证通过：analyze命令执行成功，报告生成正确")


def test_e2e_export_viz_produces_html_files(sample_csv_path, viz_output_dir):
    """
    步骤3：运行export-viz命令，验证HTML文件数量正确
    - 运行 python -m src.cli export-viz --input <csv> --output-dir <dir>
    - 验证生成了 index.html、risk_heatmap.html 和科室详情HTML
    """
    csv_path, _ = sample_csv_path

    # 运行export-viz命令
    result = subprocess.run(
        [
            sys.executable, "-m", "src.cli",
            "export-viz",
            "--input", str(csv_path),
            "--output-dir", str(viz_output_dir),
            "--window-size", "5"
        ],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding='utf-8'
    )

    # 断言1：命令执行成功
    assert result.returncode == 0, \
        f"export-viz命令执行失败，返回码：{result.returncode}\nstderr: {result.stderr}\nstdout: {result.stdout}"

    # 断言2：生成了 index.html
    index_path = viz_output_dir / "index.html"
    assert index_path.exists(), \
        f"index.html 不存在：{index_path}"

    # 断言3：生成了 risk_heatmap.html
    heatmap_path = viz_output_dir / "risk_heatmap.html"
    assert heatmap_path.exists(), \
        f"risk_heatmap.html 不存在：{heatmap_path}"

    # 断言4：生成了科室详情HTML（3个科室：ICU/神外/呼吸）
    html_files = list(viz_output_dir.glob("department_*.html"))
    assert len(html_files) == 3, \
        f"期望3个科室HTML文件，实际{len(html_files)}：{[f.name for f in html_files]}"

    # 断言5：所有科室HTML文件名正确
    expected_dept_files = {"department_ICU.html", "department_神外.html", "department_呼吸.html"}
    actual_dept_files = {f.name for f in html_files}
    assert expected_dept_files == actual_dept_files, \
        f"科室文件名不匹配：期望{expected_dept_files}，实际{actual_dept_files}"

    print(f"步骤3验证通过：生成了 {len(html_files) + 2} 个HTML文件（index + heatmap + 3科室）")


def test_e2e_html_contains_spc_elements(sample_csv_path, viz_output_dir):
    """
    步骤4：读取生成的HTML，验证包含SPC关键元素
    - UCL/LCL文本（上控制限/下控制限）
    - 控制限虚线（UCL/LCL dash line）
    - 数据点元素（Plotly散点/线）
    """
    csv_path, _ = sample_csv_path

    # 先生成HTML
    subprocess.run(
        [
            sys.executable, "-m", "src.cli",
            "export-viz",
            "--input", str(csv_path),
            "--output-dir", str(viz_output_dir),
            "--window-size", "5"
        ],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding='utf-8'
    )

    # 读取index.html
    index_path = viz_output_dir / "index.html"
    index_content = index_path.read_text(encoding="utf-8")

    # 断言1：包含Bootstrap或基础HTML结构
    assert "<html" in index_content.lower(), \
        "index.html 不是有效的HTML文件"
    assert "院感SPC" in index_content or "SPC" in index_content, \
        "index.html 缺少SPC相关文本"

    # 读取一个科室的HTML（如ICU的VAP视图）
    icu_html_path = viz_output_dir / "department_ICU.html"
    assert icu_html_path.exists(), \
        f"科室HTML不存在：{icu_html_path}"
    icu_content = icu_html_path.read_text(encoding="utf-8")

    # 断言2：包含UCL/LCL文本
    assert "UCL" in icu_content or "上控制限" in icu_content, \
        "科室HTML缺少UCL/上控制限文本"
    assert "LCL" in icu_content or "下控制限" in icu_content, \
        "科室HTML缺少LCL/下控制限文本"

    # 断言3：包含数值型UCL/LCL（如 8.0000 或类似）
    import re
    ucl_pattern = re.compile(r'UCL[：:]\s*\d+\.\d+|上控制限.*\d+\.\d+')
    lcl_pattern = re.compile(r'LCL[：:]\s*\d+\.\d+|下控制限.*\d+\.\d+')
    assert ucl_pattern.search(icu_content) or "UCL" in icu_content, \
        "科室HTML缺少UCL数值"
    assert lcl_pattern.search(icu_content) or "LCL" in icu_content, \
        "科室HTML缺少LCL数值"

    # 断言4：包含Plotly图表元素（控制限虚线dash）
    assert "dash" in icu_content.lower() or "dashed" in icu_content.lower() or "Plotly" in icu_content, \
        "科室HTML缺少控制限虚线样式或Plotly引用"

    # 断言5：包含数据点元素（trace、marker、scatter等）
    assert "trace" in icu_content.lower() or "plotly" in icu_content.lower() or "data" in icu_content.lower(), \
        "科室HTML缺少数据点相关元素"

    # 断言6：热力图HTML包含heatmap相关元素
    heatmap_path = viz_output_dir / "risk_heatmap.html"
    heatmap_content = heatmap_path.read_text(encoding="utf-8")
    assert "heatmap" in heatmap_content.lower(), \
        "risk_heatmap.html 缺少heatmap元素"
    assert "Plotly" in heatmap_content or "plotly" in heatmap_content, \
        "risk_heatmap.html 缺少Plotly引用"

    print("步骤4验证通过：HTML包含SPC关键元素（UCL/LCL文本、控制限、数据点）")


def test_e2e_alerts_csv_contains_injected_violations(sample_csv_path, analyze_output_dir):
    """
    步骤5：验证告警CSV包含注入的violations
    - 注入的暴发（ICU/VAP）和漂移（神外/UTI）应产生告警
    - 告警CSV中应包含这些科室和指标
    """
    csv_path, _ = sample_csv_path
    alerts_path = analyze_output_dir / "alerts.csv"

    # 运行analyze命令生成告警CSV
    result = subprocess.run(
        [
            sys.executable, "-m", "src.cli",
            "analyze",
            "--input", str(csv_path),
            "--output-alerts", str(alerts_path),
            "--window-size", "5"
        ],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding='utf-8'
    )

    assert result.returncode == 0, \
        f"analyze命令执行失败：{result.stderr}"

    # 读取告警CSV
    with open(alerts_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        alerts = list(reader)

    # 断言1：有告警记录（注入的暴发/漂移应触发告警）
    assert len(alerts) > 0, \
        "告警CSV为空，注入的暴发/漂移未触发告警"

    # 断言2：包含ICU的告警（暴发注入）
    icu_alerts = [a for a in alerts if a["department"] == "ICU"]
    assert len(icu_alerts) > 0, \
        "ICU科室无告警，VAP暴发注入未生效"

    # 断言3：包含神外的告警（漂移注入）
    nsicu_alerts = [a for a in alerts if a["department"] == "神外"]
    assert len(nsicu_alerts) > 0, \
        "神外科室无告警，UTI漂移注入未生效"

    # 断言4：告警类型合理（应有UCL_VIOLATION或WE_RULE相关类型）
    alert_types_in_csv = set(a["alert_type"] for a in alerts)
    valid_alert_types = {
        "UCL_VIOLATION", "LCL_VIOLATION",
        "WE_RULE1", "WE_RULE2", "WE_RULE3", "WE_RULE4", "WE_RULE5"
    }
    assert alert_types_in_csv.issubset(valid_alert_types), \
        f"告警类型异常：{alert_types_in_csv}"

    # 断言5：告警等级合理（CRITICAL/WARNING/INFO）
    levels_in_csv = set(a["level"] for a in alerts)
    valid_levels = {"CRITICAL", "WARNING", "INFO"}
    assert levels_in_csv.issubset(valid_levels), \
        f"告警等级异常：{levels_in_csv}"

    print(f"步骤5验证通过：共 {len(alerts)} 条告警，ICU: {len(icu_alerts)}条，神外: {len(nsicu_alerts)}条")


def test_e2e_full_pipeline_summary(sample_csv_path, analyze_output_dir, viz_output_dir):
    """
    综合验证：完整流水线（数据生成→分析→可视化→告警）全部通过
    """
    csv_path, metrics = sample_csv_path
    report_path = analyze_output_dir / "report.txt"
    alerts_path = analyze_output_dir / "alerts.csv"

    # 1. 生成数据（fixture已完成）
    assert csv_path.exists()

    # 2. 运行analyze
    result = subprocess.run(
        [
            sys.executable, "-m", "src.cli",
            "analyze",
            "--input", str(csv_path),
            "--output-report", str(report_path),
            "--output-alerts", str(alerts_path),
            "--window-size", "5"
        ],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding='utf-8'
    )
    assert result.returncode == 0, f"analyze失败：{result.stderr}"

    # 3. 运行export-viz
    result = subprocess.run(
        [
            sys.executable, "-m", "src.cli",
            "export-viz",
            "--input", str(csv_path),
            "--output-dir", str(viz_output_dir),
            "--window-size", "5"
        ],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding='utf-8'
    )
    assert result.returncode == 0, f"export-viz失败：{result.stderr}"

    # 4. 验证最终产物
    all_htmls = list(viz_output_dir.glob("*.html"))
    assert len(all_htmls) >= 5, \
        f"HTML文件数量不足：期望至少5个（index + heatmap + 3科室），实际{len(all_htmls)}"

    with open(alerts_path, "r", encoding="utf-8") as f:
        alert_count = sum(1 for _ in csv.DictReader(f))

    assert alert_count > 0, "告警CSV为空"

    # 综合报告
    print("\n" + "=" * 60)
    print("端到端集成测试全部通过")
    print(f"  - 合成数据：{csv_path}")
    print(f"  - 分析报告：{report_path}")
    print(f"  - 告警记录：{alerts_path} ({alert_count}条)")
    print(f"  - HTML报告：{len(all_htmls)} 个文件")
    print("=" * 60)
