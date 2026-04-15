"""
测试 CLI generate-data 子命令
"""
import csv
import tempfile
import os
from pathlib import Path

import pytest

from src.cli import main, parse_department_arg
from src.data_models import Department


class TestParseDepartmentArg:
    """测试科室参数解析"""

    def test_parse_with_three_parts(self):
        dept = parse_department_arg("ICU:重症监护室:ICU")
        assert dept.code == "ICU"
        assert dept.name == "重症监护室"
        assert dept.category == "ICU"

    def test_parse_with_two_parts(self):
        dept = parse_department_arg("NSU:神外")
        assert dept.code == "NSU"
        assert dept.name == "神外"
        assert dept.category == "其他"

    def test_parse_with_one_part(self):
        dept = parse_department_arg("ICU")
        assert dept.code == "ICU"
        assert dept.name == "ICU"
        assert dept.category == "其他"


class TestGenerateDataCommand:
    """测试 generate-data 子命令"""

    def test_generate_normal_data_default(self, tmp_path):
        """测试生成默认正常数据"""
        output = tmp_path / "output.csv"

        result = main([
            "generate-data",
            "--output", str(output),
            "--months", "6",
            "--seed", "42"
        ])

        assert result == 0
        assert output.exists()

        # 验证CSV内容
        with open(output, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        # 8个科室 × 3种指标 × 6个月 = 144条
        assert len(rows) == 144

        # 验证列头
        assert rows[0].keys() == {"department", "metric_type", "date", "cases", "patient_days", "rate"}

    def test_generate_data_custom_departments(self, tmp_path):
        """测试自定义科室列表"""
        output = tmp_path / "custom.csv"

        result = main([
            "generate-data",
            "--departments", "ICU:重症监护室:ICU", "URO:泌尿外科:外科",
            "--output", str(output),
            "--months", "3",
            "--seed", "123"
        ])

        assert result == 0
        assert output.exists()

        with open(output, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        # 2个科室 × 3种指标 × 3个月 = 18条
        assert len(rows) == 18

    def test_generate_data_with_inject_drift(self, tmp_path):
        """测试注入漂移"""
        output = tmp_path / "drift.csv"

        result = main([
            "generate-data",
            "--departments", "ICU:重症监护室:ICU",
            "--output", str(output),
            "--months", "6",
            "--inject-drift", "重症监护室:10",
            "--seed", "42"
        ])

        assert result == 0
        assert output.exists()

    def test_generate_data_with_inject_outbreak(self, tmp_path):
        """测试注入暴发"""
        output = tmp_path / "outbreak.csv"

        result = main([
            "generate-data",
            "--departments", "ICU:重症监护室:ICU",
            "--output", str(output),
            "--months", "12",
            "--inject-outbreak", "重症监护室:8:3:4.0",
            "--seed", "42"
        ])

        assert result == 0
        assert output.exists()

    def test_generate_data_inject_outbreak_specific_metric(self, tmp_path):
        """测试指定感染类型的暴发注入"""
        output = tmp_path / "outbreak_vap.csv"

        result = main([
            "generate-data",
            "--departments", "ICU:重症监护室:ICU",
            "--output", str(output),
            "--months", "12",
            "--inject-outbreak", "重症监护室:8:3:3.0:VAP",
            "--seed", "42"
        ])

        assert result == 0

    def test_generate_data_with_seed_reproducibility(self, tmp_path):
        """测试相同种子产生相同数据（可复现性）"""
        output1 = tmp_path / "data1.csv"
        output2 = tmp_path / "data2.csv"

        main(["generate-data", "--output", str(output1), "--months", "6", "--seed", "999"])
        main(["generate-data", "--output", str(output2), "--months", "6", "--seed", "999"])

        with open(output1, encoding="utf-8") as f1:
            content1 = f1.read()
        with open(output2, encoding="utf-8") as f2:
            content2 = f2.read()

        assert content1 == content2

    def test_generate_data_different_seed_different_data(self, tmp_path):
        """测试不同种子产生不同数据"""
        output1 = tmp_path / "data1.csv"
        output2 = tmp_path / "data2.csv"

        main(["generate-data", "--output", str(output1), "--months", "6", "--seed", "111"])
        main(["generate-data", "--output", str(output2), "--months", "6", "--seed", "222"])

        with open(output1, encoding="utf-8") as f1:
            content1 = f1.read()
        with open(output2, encoding="utf-8") as f2:
            content2 = f2.read()

        assert content1 != content2

    def test_help_text(self, capsys):
        """测试帮助文本"""
        with pytest.raises(SystemExit):
            main(["generate-data", "--help"])

    def test_no_args_prints_help(self, capsys):
        """测试无参数时打印帮助"""
        result = main([])
        assert result == 0
