"""
测试 CLI export-viz 子命令
"""
import os
import tempfile
import pytest
from pathlib import Path

from src.cli import main as cli_main


# 测试数据（与test_cli_analyze.py保持一致）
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
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return Path(path)


class TestCliExportViz:
    """测试 export-viz 子命令"""

    def test_export_viz_basic(self):
        """测试基本HTML导出功能"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                exit_code = cli_main([
                    "export-viz",
                    "--input", str(csv_path),
                    "--output-dir", tmpdir,
                    "--window-size", "5"
                ])
                assert exit_code == 0
                # 验证生成了HTML文件
                html_files = list(Path(tmpdir).glob("*.html"))
                assert len(html_files) > 0
                # 验证index.html存在
                index_path = Path(tmpdir) / "index.html"
                assert index_path.exists()
            finally:
                csv_path.unlink()

    def test_export_viz_with_department_filter(self):
        """测试指定科室导出"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                exit_code = cli_main([
                    "export-viz",
                    "--input", str(csv_path),
                    "--output-dir", tmpdir,
                    "--department", "ICU",
                    "--window-size", "5"
                ])
                assert exit_code == 0
                html_files = list(Path(tmpdir).glob("*.html"))
                assert len(html_files) > 0
            finally:
                csv_path.unlink()

    def test_export_viz_with_metric_type_filter(self):
        """测试指定感染类型导出"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                exit_code = cli_main([
                    "export-viz",
                    "--input", str(csv_path),
                    "--output-dir", tmpdir,
                    "--metric-type", "UTI",
                    "--window-size", "5"
                ])
                assert exit_code == 0
                html_files = list(Path(tmpdir).glob("*.html"))
                assert len(html_files) > 0
            finally:
                csv_path.unlink()

    def test_export_viz_nonexistent_file(self):
        """测试不存在的输入文件"""
        exit_code = cli_main([
            "export-viz",
            "--input", "/path/to/nonexistent/file.csv",
            "--output-dir", "/tmp/output",
            "--window-size", "5"
        ])
        assert exit_code == 1

    def test_export_viz_nonexistent_department(self):
        """测试不存在的科室"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                exit_code = cli_main([
                    "export-viz",
                    "--input", str(csv_path),
                    "--output-dir", tmpdir,
                    "--department", "不存在的科室",
                    "--window-size", "5"
                ])
                assert exit_code == 1
            finally:
                csv_path.unlink()

    def test_export_viz_nonexistent_metric_type(self):
        """测试不存在的感染类型"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        try:
            with pytest.raises(SystemExit) as exc_info:
                cli_main([
                    "export-viz",
                    "--input", str(csv_path),
                    "--output-dir", "/tmp/output",
                    "--metric-type", "INVALID",
                    "--window-size", "5"
                ])
            assert exc_info.value.code == 2
        finally:
            csv_path.unlink(missing_ok=True)

    def test_export_viz_creates_output_directory(self):
        """测试自动创建输出目录"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir) / "nested" / "output" / "dir"
            try:
                exit_code = cli_main([
                    "export-viz",
                    "--input", str(csv_path),
                    "--output-dir", str(output_dir),
                    "--window-size", "5"
                ])
                assert exit_code == 0
                assert output_dir.exists()
            finally:
                csv_path.unlink()

    def test_export_viz_html_content_valid(self):
        """测试生成的HTML内容有效"""
        csv_path = create_temp_csv(SAMPLE_CSV_CONTENT)
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                exit_code = cli_main([
                    "export-viz",
                    "--input", str(csv_path),
                    "--output-dir", tmpdir,
                    "--window-size", "5"
                ])
                assert exit_code == 0
                # 检查index.html包含关键内容
                index_path = Path(tmpdir) / "index.html"
                content = index_path.read_text(encoding="utf-8")
                assert "院感SPC监控面板" in content
                assert "Plotly" in content or "plotly" in content.lower()
            finally:
                csv_path.unlink()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])