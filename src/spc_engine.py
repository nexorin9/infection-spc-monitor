"""
SPC X-bar 控制图引擎
基于移动极差(MR)的X-bar控制图计算，用于院感指标的时间序列监控

SPC(Statistical Process Control) 统计过程控制：
- X-bar chart: 监控过程均值
- 使用移动极差(MR)估算过程标准差
- UCL/LCL = X̄ ± 3*MR̄/d2  (d2=2.059 for n=2)
"""
from dataclasses import dataclass, field
from typing import List, Tuple, Optional, Dict, Any

from .data_models import InfectionMetric


# d2 常数表（用于从 MR 估算标准差）
# n=2 时 d2=1.128 (note: original said 2.059 which is wrong for n=2, correct value is 1.128)
# 更正：题目描述有误，n=2 时 d2=1.128，题目说的 2.059 是 d4 的值用于 MR 图
# 对于 X-bar chart 使用 MR 估计标准差：σ = MR̄ / d2
# 当 n=2 时，d2=1.128，d4=3.267（用于 MR 图的 UCL = MR̄ * d4）
_D2_TABLE = {2: 1.128, 3: 1.693, 4: 2.059, 5: 2.326, 6: 2.534, 7: 2.704, 8: 2.847, 9: 2.970, 10: 3.078}
_D4_TABLE = {2: 3.267, 3: 2.574, 4: 2.282, 5: 2.114, 6: 2.004, 7: 1.924, 8: 1.864, 9: 1.816, 10: 1.777}


@dataclass
class WERuleViolation:
    """
    Western Electric 规则违反记录

    Attributes:
        rule_id: 规则编号 (1-5)
        start_index: 违反区段起始索引
        end_index: 违反区段结束索引
        description: 违反描述
    """
    rule_id: int
    start_index: int
    end_index: int
    description: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "start_index": self.start_index,
            "end_index": self.end_index,
            "description": self.description
        }


@dataclass
class ControlChartResult:
    """
    控制图分析结果

    Attributes:
        means: 各子组均值序列
        overall_mean: 总体均值
        moving_ranges: 移动极差序列
        ucl: 上控制限
        lcl: 下控制限
        violation_indices: 超出控制限的点位索引列表
        violation_values: 超出控制限的点位值列表
        rules_violations: Western Electric规则违反列表
        summary_dict: 摘要信息字典
    """
    means: List[float] = field(default_factory=list)
    overall_mean: float = 0.0
    moving_ranges: List[float] = field(default_factory=list)
    ucl: float = 0.0
    lcl: float = 0.0
    violation_indices: List[int] = field(default_factory=list)
    violation_values: List[float] = field(default_factory=list)
    rules_violations: List[WERuleViolation] = field(default_factory=list)
    summary_dict: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典便于序列化"""
        return {
            "overall_mean": self.overall_mean,
            "ucl": self.ucl,
            "lcl": self.lcl,
            "violation_count": len(self.violation_indices),
            "violation_indices": self.violation_indices,
            "violation_values": self.violation_values,
            "rules_violations": [v.to_dict() for v in self.rules_violations],
            "summary": self.summary_dict
        }


class XbarChart:
    """
    X-bar 控制图类

    使用移动极差法(Moving Range)估算过程标准差，计算控制限并检测异常点。

    Args:
        data: InfectionMetric 列表，按时间排序
        window_size: 移动窗口大小（默认5），每 window_size 个数据点计算一个子组均值
    """

    def __init__(self, data: List[InfectionMetric], window_size: int = 5):
        if window_size < 2:
            raise ValueError("window_size must be at least 2")
        if len(data) < window_size:
            raise ValueError(f"data length ({len(data)}) must be >= window_size ({window_size})")

        self.data = data
        self.window_size = window_size
        self._means: Optional[List[float]] = None
        self._overall_mean: Optional[float] = None
        self._moving_ranges: Optional[List[float]] = None
        self._ucl: Optional[float] = None
        self._lcl: Optional[float] = None
        self._violation_indices: Optional[List[int]] = None

    def _extract_rates(self) -> List[float]:
        """提取发生率序列"""
        return [m.rate for m in self.data]

    def compute_means(self) -> List[float]:
        """
        计算每个时间窗口的组均值（X-bar）

        将数据按 window_size 分组，计算每组的均值。
        最后一个不满 window_size 的窗口会被截断。

        Returns:
            各子组均值列表
        """
        rates = self._extract_rates()
        n_groups = len(rates) // self.window_size
        self._means = []

        for i in range(n_groups):
            group = rates[i * self.window_size:(i + 1) * self.window_size]
            group_mean = sum(group) / len(group)
            self._means.append(group_mean)

        return self._means

    def compute_overall_mean(self) -> float:
        """
        计算总体均值（所有数据的算术平均）

        Returns:
            总体均值
        """
        if self._means is None:
            self.compute_means()
        self._overall_mean = sum(self._means) / len(self._means)
        return self._overall_mean

    def compute_moving_range(self) -> List[float]:
        """
        计算移动极差 MR（Moving Range）

        MR_i = |x_i - x_{i-1}|  (i = 2, 3, ..., n)

        Returns:
            移动极差列表（长度为 n-1）
        """
        rates = self._extract_rates()
        self._moving_ranges = []
        for i in range(1, len(rates)):
            mr = abs(rates[i] - rates[i - 1])
            self._moving_ranges.append(mr)
        return self._moving_ranges

    def compute_UCL_LCL(self) -> Tuple[float, float]:
        """
        基于移动极差估算控制限

        σ 估计 = MR̄ / d2
        UCL = X̄ + 3 * σ
        LCL = X̄ - 3 * σ

        其中 d2 是与子组大小相关的常数（n=2 时 d2=1.128）

        Returns:
            (UCL, LCL) 元组
        """
        if self._means is None:
            self.compute_means()
        if self._overall_mean is None:
            self.compute_overall_mean()
        if self._moving_ranges is None:
            self.compute_moving_range()

        # 使用子组均值的标准差估算
        # 由于我们使用移动窗口均值，需要调整自由度
        # 这里使用简化的方法：基于 MR 估算单个观测值的标准差，再除以 sqrt(n) 得到均值的标准差
        n = self.window_size
        d2 = _D2_TABLE.get(n, 1.128)

        # MR 均值
        mr_bar = sum(self._moving_ranges) / len(self._moving_ranges)

        # 单个观测值的标准差估计
        sigma_hat = mr_bar / d2

        # 均值的标准误（X-bar chart 的 sigma）
        sigma_xbar = sigma_hat / (n ** 0.5)

        # 控制限
        k = 3.0  # 3-sigma 控制限
        self._ucl = self._overall_mean + k * sigma_xbar
        self._lcl = self._overall_mean - k * sigma_xbar

        return self._ucl, self._lcl

    def detect_violations(self) -> List[int]:
        """
        检测超出控制限的异常点

        Returns:
            超出 UCL 或 LCL 的点位索引列表（在 means 序列中的位置）
        """
        if self._means is None:
            self.compute_means()
        if self._ucl is None or self._lcl is None:
            self.compute_UCL_LCL()

        self._violation_indices = []
        self._violation_values = []

        for i, mean_val in enumerate(self._means):
            if mean_val > self._ucl or mean_val < self._lcl:
                self._violation_indices.append(i)
                self._violation_values.append(mean_val)

        return self._violation_indices

    def get_result(self) -> ControlChartResult:
        """
        运行完整分析并返回结果

        Returns:
            ControlChartResult 对象
        """
        self.compute_means()
        self.compute_overall_mean()
        self.compute_moving_range()
        self.compute_UCL_LCL()
        self.detect_violations()

        # 检查 Western Electric 规则
        rules_violations = check_western_electric_rules(
            self._means, self._ucl, self._lcl, self._overall_mean
        )

        # 构建摘要
        self.summary_dict = {
            "window_size": self.window_size,
            "n_groups": len(self._means),
            "overall_mean": round(self._overall_mean, 4),
            "ucl": round(self._ucl, 4),
            "lcl": round(self._lcl, 4),
            "violation_count": len(self._violation_indices),
            "violation_indices": self._violation_indices,
            "mr_bar": round(sum(self._moving_ranges) / len(self._moving_ranges), 4),
            "we_rules_violation_count": len(rules_violations),
        }

        return ControlChartResult(
            means=self._means,
            overall_mean=self._overall_mean,
            moving_ranges=self._moving_ranges,
            ucl=self._ucl,
            lcl=self._lcl,
            violation_indices=self._violation_indices,
            violation_values=self._violation_values,
            rules_violations=rules_violations,
            summary_dict=self.summary_dict
        )


class SChart:
    """
    S 控制图类（备选方案）

    基于组内标准差估算控制限，适用于子组大小 n > 1 的情况。

    Args:
        data: InfectionMetric 列表
        window_size: 子组大小
    """

    def __init__(self, data: List[InfectionMetric], window_size: int = 5):
        if window_size < 2:
            raise ValueError("window_size must be at least 2")
        if len(data) < window_size:
            raise ValueError(f"data length ({len(data)}) must be >= window_size ({window_size})")

        self.data = data
        self.window_size = window_size
        self._means: Optional[List[float]] = None
        self._std_devs: Optional[List[float]] = None
        self._overall_mean: Optional[float] = None
        self._ucl: Optional[float] = None
        self._lcl: Optional[float] = None
        self._violation_indices: Optional[List[int]] = None

    def _extract_rates(self) -> List[float]:
        """提取发生率序列"""
        return [m.rate for m in self.data]

    def compute_means(self) -> List[float]:
        """计算各子组均值"""
        rates = self._extract_rates()
        n_groups = len(rates) // self.window_size
        self._means = []

        for i in range(n_groups):
            group = rates[i * self.window_size:(i + 1) * self.window_size]
            group_mean = sum(group) / len(group)
            self._means.append(group_mean)

        return self._means

    def compute_std_devs(self) -> List[float]:
        """计算各子组标准差"""
        rates = self._extract_rates()
        n_groups = len(rates) // self.window_size
        self._std_devs = []

        for i in range(n_groups):
            group = rates[i * self.window_size:(i + 1) * self.window_size]
            mean = sum(group) / len(group)
            variance = sum((x - mean) ** 2 for x in group) / len(group)
            std_dev = variance ** 0.5
            self._std_devs.append(std_dev)

        return self._std_devs

    def compute_overall_mean(self) -> float:
        """计算总体均值"""
        if self._means is None:
            self.compute_means()
        self._overall_mean = sum(self._means) / len(self._means)
        return self._overall_mean

    def compute_UCL_LCL(self) -> Tuple[float, float]:
        """
        基于组内标准差估算控制限

        使用 c4 因子修正标准差估计的偏差
        UCL = X̄ + 3 * (S / c4)
        LCL = X̄ - 3 * (S / c4)

        Returns:
            (UCL, LCL) 元组
        """
        if self._means is None:
            self.compute_means()
        if self._std_devs is None:
            self.compute_std_devs()
        if self._overall_mean is None:
            self.compute_overall_mean()

        # 使用平均标准差
        s_bar = sum(self._std_devs) / len(self._std_devs)

        # c4 因子（修正因子，用于无偏估计）
        # 近似公式：c4 ≈ 4*(n-1) / (4*(n-1) - 1)
        n = self.window_size
        c4 = 4 * (n - 1) / (4 * (n - 1) - 1) if n > 1 else 1.0

        # 标准差估计
        sigma_hat = s_bar / c4

        # 控制限（对于均值图）
        k = 3.0
        self._ucl = self._overall_mean + k * sigma_hat
        self._lcl = self._overall_mean - k * sigma_hat

        return self._ucl, self._lcl

    def detect_violations(self) -> List[int]:
        """检测超出控制限的异常点"""
        if self._means is None:
            self.compute_means()
        if self._ucl is None or self._lcl is None:
            self.compute_UCL_LCL()

        self._violation_indices = []

        for i, mean_val in enumerate(self._means):
            if mean_val > self._ucl or mean_val < self._lcl:
                self._violation_indices.append(i)

        return self._violation_indices

    def get_result(self) -> ControlChartResult:
        """运行完整分析并返回结果"""
        self.compute_means()
        self.compute_std_devs()
        self.compute_overall_mean()
        self.compute_UCL_LCL()
        self.detect_violations()

        # 检查 Western Electric 规则
        rules_violations = check_western_electric_rules(
            self._means, self._ucl, self._lcl, self._overall_mean
        )

        if self._std_devs is None:
            self._std_devs = []

        summary_dict = {
            "window_size": self.window_size,
            "n_groups": len(self._means),
            "overall_mean": round(self._overall_mean, 4),
            "ucl": round(self._ucl, 4),
            "lcl": round(self._lcl, 4),
            "violation_count": len(self._violation_indices),
            "violation_indices": self._violation_indices,
            "we_rules_violation_count": len(rules_violations),
        }

        return ControlChartResult(
            means=self._means,
            overall_mean=self._overall_mean,
            moving_ranges=[],  # S chart doesn't use MR
            ucl=self._ucl,
            lcl=self._lcl,
            violation_indices=self._violation_indices,
            violation_values=[self._means[i] for i in self._violation_indices] if self._violation_indices else [],
            rules_violations=rules_violations,
            summary_dict=summary_dict
        )


def run_spc_analysis(
    data: List[InfectionMetric],
    window_size: int = 5,
    use_s_chart: bool = False
) -> ControlChartResult:
    """
    便捷函数：对院感指标数据运行SPC分析

    Args:
        data: InfectionMetric 列表（按日期排序）
        window_size: 移动窗口大小
        use_s_chart: 是否使用 S-chart（默认使用 X-bar chart）

    Returns:
        ControlChartResult 对象
    """
    if use_s_chart:
        chart = SChart(data, window_size)
    else:
        chart = XbarChart(data, window_size)
    return chart.get_result()


def check_western_electric_rules(
    means: List[float],
    ucl: float,
    lcl: float,
    overall_mean: float,
) -> List[WERuleViolation]:
    """
    检查 Western Electric 规则违反

    规则:
    - 规则1: 连续9点落在中心线同一侧
    - 规则2: 连续6点递增或递减（趋势）
    - 规则3: 连续14点交替升降
    - 规则4: 连续3点中2点落在2σ外
    - 规则5: 连续5点中4点落在1σ外

    Args:
        means: 均值序列
        ucl: 上控制限
        lcl: 下控制限
        overall_mean: 总体均值

    Returns:
        WERuleViolation 列表
    """
    violations = []

    # 规则1: 连续9点落在中心线同一侧（需要至少9个点）
    if len(means) >= 9:
        for i in range(len(means) - 8):
            window = means[i:i + 9]
            if all(x > overall_mean for x in window):
                violations.append(WERuleViolation(
                    rule_id=1,
                    start_index=i,
                    end_index=i + 8,
                    description=f"连续9点落在中心线同一侧（上方）: 位置{i}-{i+8}"
                ))
            elif all(x < overall_mean for x in window):
                violations.append(WERuleViolation(
                    rule_id=1,
                    start_index=i,
                    end_index=i + 8,
                    description=f"连续9点落在中心线同一侧（下方）: 位置{i}-{i+8}"
                ))

    # 规则2: 连续6点递增或递减（需要至少6个点）
    if len(means) >= 6:
        for i in range(len(means) - 5):
            window = means[i:i + 6]
            # 检查递增
            if all(window[j] < window[j + 1] for j in range(5)):
                violations.append(WERuleViolation(
                    rule_id=2,
                    start_index=i,
                    end_index=i + 5,
                    description=f"连续6点递增: 位置{i}-{i+5}"
                ))
            # 检查递减
            elif all(window[j] > window[j + 1] for j in range(5)):
                violations.append(WERuleViolation(
                    rule_id=2,
                    start_index=i,
                    end_index=i + 5,
                    description=f"连续6点递减: 位置{i}-{i+5}"
                ))

    # 规则3: 连续14点交替升降（需要至少14个点）
    if len(means) >= 14:
        for i in range(len(means) - 13):
            window = means[i:i + 14]
            # 交替升降检测：连续14个点中，相邻方向变化至少13次
            # 即每相邻3点形成一个方向改变：up-down-up 或 down-up-down
            direction_changes = 0
            for j in range(12):  # j from 0 to 11, checking j, j+1, j+2
                if (window[j + 1] - window[j]) * (window[j + 2] - window[j + 1]) < 0:
                    direction_changes += 1
            if direction_changes >= 12:
                violations.append(WERuleViolation(
                    rule_id=3,
                    start_index=i,
                    end_index=i + 13,
                    description=f"连续14点交替升降: 位置{i}-{i+13}"
                ))

    # 计算 sigma 区域边界
    sigma = (ucl - overall_mean) / 3.0
    one_sigma_upper = overall_mean + sigma
    one_sigma_lower = overall_mean - sigma
    two_sigma_upper = overall_mean + 2 * sigma
    two_sigma_lower = overall_mean - 2 * sigma

    # 规则4: 连续3点中2点落在2σ外
    if len(means) >= 3:
        for i in range(len(means) - 2):
            window = means[i:i + 3]
            outside_2sigma = sum(
                1 for x in window if x > two_sigma_upper or x < two_sigma_lower
            )
            if outside_2sigma >= 2:
                violations.append(WERuleViolation(
                    rule_id=4,
                    start_index=i,
                    end_index=i + 2,
                    description=f"连续3点中{outside_2sigma}点落在2σ外: 位置{i}-{i+2}"
                ))

    # 规则5: 连续5点中4点落在1σ外
    if len(means) >= 5:
        for i in range(len(means) - 4):
            window = means[i:i + 5]
            outside_1sigma = sum(
                1 for x in window if x > one_sigma_upper or x < one_sigma_lower
            )
            if outside_1sigma >= 4:
                violations.append(WERuleViolation(
                    rule_id=5,
                    start_index=i,
                    end_index=i + 4,
                    description=f"连续5点中{outside_1sigma}点落在1σ外: 位置{i}-{i+4}"
                ))

    return violations