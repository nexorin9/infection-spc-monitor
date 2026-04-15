"""
测试 CLI analyze 子命令
"""
import csv
import os
import tempfile
import pytest
from pathlib import Path
from datetime import date

from src.cli import main as cli_main
from src.data_models import MetricType


# 测试数据
SAMPLE_CSV_CONTENT = """department,metric_type,date,cases,patient_days,rate
ICU,UTI,2024-01-01,5,500,10.0
ICU,UTI,2024-02-01,6,520,11.54
ICU,UTI,2024-03-01,7,540,12.96
ICU,UTI,2024-04-01,8,560,14.29
ICU,UTI,2024-05-01,9,580,15.52
ICU,UTI,2024-06-01,25,600,41.67
ICU,UTI,2024-07-01,11,620,17.74
ICU,UTI,2024-08-01,12,640,18.75
ICU,UTI,2024-09-01,13,660,19.7
ICU,UTI,2024-10-01,14,680,20.59
ICU,UTI,2024-11-01,15,700,21.43
ICU,UTI,2024-12-01,16,720,22.22
神外,UTI,2024-01-01,3,400,7.5
神外,UTI,2024-02-01,4,420,9.52
神外,UTI,2024-03-01,3,440,6.82
神外,UTI,2024-04-01,4,460,8.7
神外,UTI,2024-05-01,3,480,6.25
神外,UTI,2024-06-01,4,500,8.0
神外,UTI,2024-07-01,3,520,5.77
神外,UTI,2024-08-01,4,540,7.41
神外,UTI,2024-09-01,3,560,5.36
神外,UTI,2024-10-01,4,580,6.9
神外,UTI,2024-11-01,3,600,5.0
神外,UTI,2024-12-01,4,620,6.45
ICU,CLABSI,2024-01-01,2,500,4.0
ICU,CLABSI,2024-02-01,2,520,3.85
ICU,CLABSI,2024-03-01,3,540,5.56
ICU,CLABSI,2024-04-01,2,560,3.57
ICU,CLABSI,2024-05-01,2,580,3.45
ICU,CLABSI,2024-06-01,3,600,5.0
ICU,CLABSI,2024-07-01,2,620,3.23
ICU,CLABSI,2024-08-01,3,640,4.69
ICU,CLABSI,2024-09-01,2,660,3.03
ICU,CLABSI,2024-10-01,3,680,4.41
ICU,CLABSI,2024-11-01,2,700,2.86
ICU,CLABSI,2024-12-01,3,720,4.17
"""


def create_temp_csv(content: str) -> Path:
    """创建临时CSV文件"""
    fd, path = tempfile.mkstemp(suffix=".csv", prefix="test_spc_")
    # 关闭文件描述符，因为mkstemp返回打开的文件描述符
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return Path(path)


class TestCliAnalyze:
    """测试 analyze 子命令"""

    def test_analyze_basic(self):
        """测试基本分析功能"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        try:
            # 运行 analyze 命令
            exit_code = cli_main([
                "analyze",
                "--input", str(csv_path),
                "--window-size", "5"
            ])
            assert exit_code == 0
        finally:
            csv_path.unlink()

    def test_analyze_with_report_output(self):
        """测试生成文本报告"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        with tempfile.TemporaryDirectory() as tmpdir:
            report_path = Path(tmpdir) / "report.txt"
            try:
                exit_code = cli_main([
                    "analyze",
                    "--input", str(csv_path),
                    "--output-report", str(report_path),
                    "--window-size", "5"
                ])
                assert exit_code == 0
                assert report_path.exists()
                content = report_path.read_text(encoding="utf-8")
                assert "院感SPC监控分析报告" in content
                assert "汇总统计" in content
            finally:
                csv_path.unlink()

    def test_analyze_with_alerts_output(self):
        """测试生成告警CSV"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        with tempfile.TemporaryDirectory() as tmpdir:
            alerts_path = Path(tmpdir) / "alerts.csv"
            try:
                exit_code = cli_main([
                    "analyze",
                    "--input", str(csv_path),
                    "--output-alerts", str(alerts_path),
                    "--window-size", "5"
                ])
                assert exit_code == 0
                assert alerts_path.exists()
                # 验证CSV格式
                with open(alerts_path, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    rows = list(reader)
                    # 有违规注入的月份应有告警
                    assert len(rows) > 0
                    # 验证列
                    assert "department" in reader.fieldnames
                    assert "metric_type" in reader.fieldnames
            finally:
                csv_path.unlink()

    def test_analyze_single_department(self):
        """测试指定科室过滤"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        try:
            exit_code = cli_main([
                "analyze",
                "--input", str(csv_path),
                "--department", "ICU",
                "--window-size", "5"
            ])
            assert exit_code == 0
        finally:
            csv_path.unlink()

    def test_analyze_single_metric_type(self):
        """测试指定感染类型过滤"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        try:
            exit_code = cli_main([
                "analyze",
                "--input", str(csv_path),
                "--metric-type", "UTI",
                "--window-size", "5"
            ])
            assert exit_code == 0
        finally:
            csv_path.unlink()

    def test_analyze_nonexistent_department(self):
        """测试不存在的科室"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        try:
            exit_code = cli_main([
                "analyze",
                "--input", str(csv_path),
                "--department", "不存在的科室",
                "--window-size", "5"
            ])
            assert exit_code == 1
        finally:
            csv_path.unlink()

    def test_analyze_nonexistent_file(self):
        """测试不存在的输入文件"""
        exit_code = cli_main([
            "analyze",
            "--input", "/path/to/nonexistent/file.csv",
            "--window-size", "5"
        ])
        assert exit_code == 1

    def test_analyze_invalid_metric_type(self):
        """测试无效的感染类型"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        try:
            with pytest.raises(SystemExit) as exc_info:
                cli_main([
                    "analyze",
                    "--input", str(csv_path),
                    "--metric-type", "INVALID",
                    "--window-size", "5"
                ])
            # argparse 对于无效 choice 会退出并返回码 2
            assert exc_info.value.code == 2
        finally:
            csv_path.unlink(missing_ok=True)

    def test_analyze_combined_options(self):
        """测试组合选项"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        with tempfile.TemporaryDirectory() as tmpdir:
            report_path = Path(tmpdir) / "report.txt"
            alerts_path = Path(tmpdir) / "alerts.csv"
            try:
                exit_code = cli_main([
                    "analyze",
                    "--input", str(csv_path),
                    "--department", "ICU",
                    "--metric-type", "UTI",
                    "--output-report", str(report_path),
                    "--output-alerts", str(alerts_path),
                    "--window-size", "5"
                ])
                assert exit_code == 0
                assert report_path.exists()
                assert alerts_path.exists()
            finally:
                csv_path.unlink()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
