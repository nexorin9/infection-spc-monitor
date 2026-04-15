"""
SPC 配置模块测试
"""
import tempfile
from pathlib import Path

import pytest

from src.config import SPCConfig, load_config, create_default_config


class TestSPCConfig:
    """SPCConfig 测试类"""

    def test_default_config(self):
        """测试默认配置"""
        config = SPCConfig()
        assert config.window_size == 5
        assert config.control_limit_sigma == 3.0
        assert config.enable_western_electric is True
        assert config.we_rule1_n == 9
        assert config.we_rule2_n == 6
        assert config.we_rule3_n == 14
        assert config.we_rule4_m == 3
        assert config.we_rule4_k == 2
        assert config.we_rule5_m == 5
        assert config.we_rule5_k == 4
        assert config.use_s_chart is False

    def test_custom_config(self):
        """测试自定义配置"""
        config = SPCConfig(
            window_size=7,
            control_limit_sigma=2.5,
            enable_western_electric=False,
            we_rule1_n=7,
            we_rule2_n=5,
        )
        assert config.window_size == 7
        assert config.control_limit_sigma == 2.5
        assert config.enable_western_electric is False
        assert config.we_rule1_n == 7
        assert config.we_rule2_n == 5

    def test_to_dict(self):
        """测试转换为字典"""
        config = SPCConfig(window_size=10, control_limit_sigma=2.0)
        data = config.to_dict()
        assert isinstance(data, dict)
        assert data["window_size"] == 10
        assert data["control_limit_sigma"] == 2.0

    def test_from_dict(self):
        """测试从字典创建"""
        data = {
            "window_size": 8,
            "control_limit_sigma": 2.5,
            "enable_western_electric": True,
            "we_rule1_n": 10,
            "we_rule2_n": 7,
            "we_rule3_n": 15,
            "we_rule4_m": 4,
            "we_rule4_k": 3,
            "we_rule5_m": 6,
            "we_rule5_k": 5,
            "use_s_chart": True,
        }
        config = SPCConfig.from_dict(data)
        assert config.window_size == 8
        assert config.control_limit_sigma == 2.5
        assert config.enable_western_electric is True
        assert config.we_rule1_n == 10
        assert config.use_s_chart is True

    def test_from_dict_with_unknown_fields(self):
        """测试从字典创建时忽略未知字段"""
        data = {
            "window_size": 6,
            "unknown_field": 123,
            "another_unknown": "value",
        }
        config = SPCConfig.from_dict(data)
        assert config.window_size == 6
        # 未知字段应被忽略，不影响默认值

    def test_from_dict_empty(self):
        """测试从空字典创建"""
        config = SPCConfig.from_dict({})
        # 所有字段使用默认值
        assert config.window_size == 5
        assert config.control_limit_sigma == 3.0


class TestConfigValidation:
    """配置验证测试"""

    def test_valid_config(self):
        """测试有效配置"""
        config = SPCConfig()
        is_valid, errors = config.validate()
        assert is_valid is True
        assert len(errors) == 0

    def test_invalid_window_size(self):
        """测试无效窗口大小"""
        config = SPCConfig(window_size=1)
        is_valid, errors = config.validate()
        assert is_valid is False
        assert any("window_size" in e for e in errors)

    def test_invalid_sigma(self):
        """测试无效控制限系数"""
        config = SPCConfig(control_limit_sigma=0)
        is_valid, errors = config.validate()
        assert is_valid is False
        assert any("control_limit_sigma" in e for e in errors)

    def test_invalid_we_rule1_n(self):
        """测试无效规则1参数"""
        config = SPCConfig(we_rule1_n=1)
        is_valid, errors = config.validate()
        assert is_valid is False
        assert any("we_rule1_n" in e for e in errors)

    def test_invalid_we_rule4_params(self):
        """测试无效规则4参数"""
        # we_rule4_k > we_rule4_m
        config = SPCConfig(we_rule4_m=3, we_rule4_k=5)
        is_valid, errors = config.validate()
        assert is_valid is False
        assert any("we_rule4" in e for e in errors)

    def test_invalid_we_rule5_params(self):
        """测试无效规则5参数"""
        # we_rule5_k < 1
        config = SPCConfig(we_rule5_m=5, we_rule5_k=0)
        is_valid, errors = config.validate()
        assert is_valid is False
        assert any("we_rule5" in e for e in errors)


class TestConfigPersistence:
    """配置持久化测试"""

    def test_save_and_load_yaml(self):
        """测试YAML保存和加载"""
        config = SPCConfig(
            window_size=8,
            control_limit_sigma=2.5,
            enable_western_electric=False,
            we_rule1_n=7,
        )

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            temp_path = f.name

        try:
            # 保存
            config.save_to_yaml(temp_path)

            # 加载
            loaded_config = SPCConfig.load_from_yaml(temp_path)

            # 验证
            assert loaded_config.window_size == 8
            assert loaded_config.control_limit_sigma == 2.5
            assert loaded_config.enable_western_electric is False
            assert loaded_config.we_rule1_n == 7
        finally:
            Path(temp_path).unlink(missing_ok=True)

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        with pytest.raises(FileNotFoundError):
            SPCConfig.load_from_yaml("/nonexistent/path/config.yaml")

    def test_create_default_config(self):
        """测试创建默认配置"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            temp_path = f.name

        try:
            config = create_default_config(temp_path)

            # 验证返回的是默认配置
            assert isinstance(config, SPCConfig)
            assert config.window_size == 5

            # 验证文件已创建
            assert Path(temp_path).exists()
        finally:
            Path(temp_path).unlink(missing_ok=True)


class TestLoadConfig:
    """load_config 便捷函数测试"""

    def test_load_config_none(self):
        """测试加载空路径返回默认配置"""
        config = load_config(None)
        assert isinstance(config, SPCConfig)
        assert config.window_size == 5

    def test_load_config_nonexistent(self):
        """测试加载不存在的文件返回默认配置"""
        config = load_config("/nonexistent/path/config.yaml")
        assert isinstance(config, SPCConfig)
        assert config.window_size == 5

    def test_load_config_existing(self):
        """测试加载存在的配置文件"""
        config = SPCConfig(window_size=10, control_limit_sigma=2.0)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            temp_path = f.name

        try:
            config.save_to_yaml(temp_path)
            loaded = load_config(temp_path)
            assert loaded.window_size == 10
            assert loaded.control_limit_sigma == 2.0
        finally:
            Path(temp_path).unlink(missing_ok=True)