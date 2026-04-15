"""
SPC 参数配置模块

支持从 YAML 配置文件读取 SPC 参数，便于不修改代码调整检测灵敏度。
"""
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional

import yaml


@dataclass
class SPCConfig:
    """
    SPC 控制图配置参数

    Attributes:
        window_size: 移动窗口大小（默认5）
        control_limit_sigma: 控制限系数（默认3.0，即3-sigma控制限）
        enable_western_electric: 是否启用Western Electric规则检测
        we_rule1_n: 规则1连续N点落同一侧（默认9）
        we_rule2_n: 规则2连续N点递增/递减（默认6）
        we_rule3_n: 规则3连续N点交替升降（默认14）
        we_rule4_m: 规则4连续M点中有多少点落在2σ外（默认3点中2点）
        we_rule4_k: 规则4中落在2σ外的点数阈值（默认2）
        we_rule5_m: 规则5连续M点中有多少点落在1σ外（默认5点中4点）
        we_rule5_k: 规则5中落在1σ外的点数阈值（默认4）
        use_s_chart: 是否使用S-chart替代X-bar chart（默认False）
    """
    window_size: int = 5
    control_limit_sigma: float = 3.0
    enable_western_electric: bool = True
    we_rule1_n: int = 9
    we_rule2_n: int = 6
    we_rule3_n: int = 14
    we_rule4_m: int = 3
    we_rule4_k: int = 2
    we_rule5_m: int = 5
    we_rule5_k: int = 4
    use_s_chart: bool = False

    def to_dict(self) -> dict:
        """转换为字典便于序列化"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "SPCConfig":
        """从字典创建配置对象"""
        # 只使用已知的字段，忽略未知字段
        known_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered_data = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered_data)

    def save_to_yaml(self, path: str | Path) -> None:
        """
        将配置保存为 YAML 文件

        Args:
            path: 输出文件路径
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(self.to_dict(), f, default_flow_style=False, allow_unicode=True)

    @classmethod
    def load_from_yaml(cls, path: str | Path) -> "SPCConfig":
        """
        从 YAML 文件加载配置

        Args:
            path: 配置文件路径

        Returns:
            SPCConfig 配置对象

        Raises:
            FileNotFoundError: 配置文件不存在
            yaml.YAMLError: YAML解析错误
        """
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"配置文件不存在: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        if data is None:
            data = {}

        return cls.from_dict(data)

    def validate(self) -> tuple[bool, list[str]]:
        """
        验证配置参数的有效性

        Returns:
            (是否有效, 错误信息列表)
        """
        errors = []

        if self.window_size < 2:
            errors.append(f"window_size 必须 >= 2，当前值: {self.window_size}")

        if self.control_limit_sigma <= 0:
            errors.append(f"control_limit_sigma 必须 > 0，当前值: {self.control_limit_sigma}")

        if self.we_rule1_n < 2:
            errors.append(f"we_rule1_n 必须 >= 2，当前值: {self.we_rule1_n}")

        if self.we_rule2_n < 2:
            errors.append(f"we_rule2_n 必须 >= 2，当前值: {self.we_rule2_n}")

        if self.we_rule3_n < 2:
            errors.append(f"we_rule3_n 必须 >= 2，当前值: {self.we_rule3_n}")

        if self.we_rule4_m < 2 or self.we_rule4_k < 1 or self.we_rule4_k > self.we_rule4_m:
            errors.append(
                f"we_rule4_m 必须 >= 2，we_rule4_k 必须 >= 1 且 <= we_rule4_m，"
                f"当前值: we_rule4_m={self.we_rule4_m}, we_rule4_k={self.we_rule4_k}"
            )

        if self.we_rule5_m < 2 or self.we_rule5_k < 1 or self.we_rule5_k > self.we_rule5_m:
            errors.append(
                f"we_rule5_m 必须 >= 2，we_rule5_k 必须 >= 1 且 <= we_rule5_m，"
                f"当前值: we_rule5_m={self.we_rule5_m}, we_rule5_k={self.we_rule5_k}"
            )

        return (len(errors) == 0, errors)


def load_config(path: Optional[str] = None) -> SPCConfig:
    """
    便捷函数：加载 SPC 配置

    如果未指定路径或文件不存在，返回默认配置。

    Args:
        path: 配置文件路径，如果为 None 则使用默认配置

    Returns:
        SPCConfig 配置对象
    """
    if path is None:
        return SPCConfig()

    try:
        return SPCConfig.load_from_yaml(path)
    except FileNotFoundError:
        return SPCConfig()


def create_default_config(path: str | Path) -> SPCConfig:
    """
    创建并保存默认配置到指定路径

    Args:
        path: 输出文件路径

    Returns:
        SPCConfig 配置对象
    """
    config = SPCConfig()
    config.save_to_yaml(path)
    return config