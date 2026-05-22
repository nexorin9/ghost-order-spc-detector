"""
SPC 检测引擎：P-chart 核心算法
用于检测医嘱执行率的统计过程控制
"""
import math
from dataclasses import dataclass


@dataclass
class PChartResult:
    """P-chart 检测结果"""
    in_control: bool  # 是否在控制限内
    p_val: float  # 当前周期幽灵医嘱率
    ucl: float  # 上控制限
    lcl: float  # 下控制限
    p_bar: float  # 中心线（基线幽灵医嘱率）
    is_cold_start: bool = False  # 是否冷启动模式


class PChart:
    """
    P-chart 统计过程控制检测器

    用于检测「幽灵医嘱率」是否超出统计控制限。
    - p̄（中心线）：历史平均幽灵医嘱率
    - UCL/LCL：3σ 控制限
    - 超出控制限则触发告警
    """

    def __init__(self, n_min: int = 30):
        """
        初始化 P-chart

        Args:
            n_min: 最小样本量（用于控制限计算，避免小样本误导）
        """
        self.n_min = n_min
        self._p_bar: float | None = None
        self._ucl: float | None = None
        self._lcl: float | None = None
        self._sample_sizes: list[int] = []
        self._cold_start: bool = False

    def fit(self, series: list[tuple[int, int]], cold_start: bool = False) -> "PChart":
        """
        从历史数据学习基线幽灵医嘱率

        Args:
            series: 历史数据列表，每项为 (开立总数, 幽灵医嘱数)
            cold_start: 若为True，从首期数据计算p̄作为基线（无历史数据时使用）
                        并在报告中标注「冷启动，数据敏感度有限」

        Returns:
            self（支持链式调用）
        """
        if not series:
            raise ValueError("历史数据不能为空")

        self._sample_sizes = [n for n, _ in series]

        if cold_start:
            # 冷启动模式：使用第一期数据作为基线
            self._cold_start = True
            n_first, d_first = series[0]
            self._p_bar = d_first / n_first if n_first > 0 else 0.0
            # 用首期数据计算样本标准误
            self._update_control_limits(n_first)
        else:
            # 正常模式：使用所有历史数据计算平均幽灵医嘱率
            self._cold_start = False
            total_orders = sum(n for n, _ in series)
            total_ghosts = sum(d for _, d in series)
            self._p_bar = total_ghosts / total_orders if total_orders > 0 else 0.0

            # 使用平均样本量计算控制限
            avg_n = total_orders / len(series) if series else self.n_min
            self._update_control_limits(avg_n)

        return self

    def _update_control_limits(self, n: int) -> None:
        """根据样本量更新控制限"""
        if self._p_bar is None:
            return

        p = self._p_bar
        # P-chart 控制限公式：UCL/LCL = p̄ ± 3 * sqrt(p̄(1-p̄)/n)
        sigma = math.sqrt(p * (1 - p) / n) if n > 0 else 0.0
        self._ucl = p + 3 * sigma
        self._lcl = p - 3 * sigma

        # 下限不能为负
        if self._lcl < 0:
            self._lcl = 0.0

    def check(self, n: int, d: int) -> PChartResult:
        """
        检测单个周期是否超出控制限

        Args:
            n: 当前周期开立医嘱总数
            d: 当前周期幽灵医嘱数

        Returns:
            PChartResult: 检测结果
        """
        if self._p_bar is None or self._ucl is None or self._lcl is None:
            raise ValueError("请先调用 fit() 方法学习基线")

        if n <= 0:
            return PChartResult(
                in_control=True,  # 无数据视为正常
                p_val=0.0,
                ucl=self._ucl,
                lcl=self._lcl,
                p_bar=self._p_bar,
                is_cold_start=self._cold_start
            )

        p_val = d / n

        # 使用训练时固定的控制限进行判断（不随当前样本量变化）
        # P-chart 控制限在 fit() 时根据平均样本量计算，之后保持固定
        in_control = self._lcl <= p_val <= self._ucl

        return PChartResult(
            in_control=in_control,
            p_val=p_val,
            ucl=self._ucl,
            lcl=self._lcl,
            p_bar=self._p_bar,
            is_cold_start=self._cold_start
        )

    def check_batch(self, series: list[tuple[int, int]]) -> list[int]:
        """
        批量检测，返回超限周期的索引列表

        Args:
            series: 数据列表，每项为 (开立总数, 幽灵医嘱数)

        Returns:
            超限周期的索引列表
        """
        if self._p_bar is None:
            raise ValueError("请先调用 fit() 方法学习基线")

        alert_indices = []
        for i, (n, d) in enumerate(series):
            result = self.check(n, d)
            if not result.in_control:
                alert_indices.append(i)

        return alert_indices

    def get_control_limits(self) -> tuple[float, float, float]:
        """
        获取当前控制限

        Returns:
            (ucl, lcl, p_bar) 元组
        """
        if self._ucl is None or self._lcl is None or self._p_bar is None:
            raise ValueError("请先调用 fit() 方法学习基线")

        return (self._ucl, self._lcl, self._p_bar)

    @property
    def is_cold_start(self) -> bool:
        """是否处于冷启动模式"""
        return self._cold_start


def create_pchart_from_orders(orders: list, cold_start: bool = False) -> PChart:
    """
    从医嘱列表创建并训练 P-chart

    Args:
        orders: Order 对象列表
        cold_start: 是否冷启动

    Returns:
        训练好的 PChart 实例
    """
    from collections import defaultdict

    # 按日期聚合统计
    daily_stats: dict[str, tuple[int, int]] = defaultdict(lambda: [0, 0])

    for order in orders:
        if not order.is_long_term:
            continue

        date_key = order.create_time.strftime("%Y-%m-%d")
        daily_stats[date_key][0] += 1  # 开立总数 +1
        if order.is_ghost:
            daily_stats[date_key][1] += 1  # 幽灵医嘱数 +1

    # 转换为有序列表
    sorted_dates = sorted(daily_stats.keys())
    series = [(daily_stats[d][0], daily_stats[d][1]) for d in sorted_dates]

    # 训练 P-chart
    chart = PChart()
    chart.fit(series, cold_start=cold_start)

    return chart


if __name__ == "__main__":
    import sys

    # 简单测试
    print("P-chart 核心算法测试")

    # 测试数据：(开立总数, 幽灵医嘱数)
    # p_bar ≈ 0.097, UCL ≈ 0.186, LCL ≈ 0.008
    # 第4期幽灵率 = 25/100 = 25% > UCL ≈ 0.186，应触发告警
    test_series = [
        (100, 8),   # 幽灵率 8%
        (95, 7),    # 7.4%
        (102, 9),   # 8.8%
        (100, 25),  # 25% <- 超限! (UCL ≈ 0.186)
        (101, 6),   # 5.9%
        (99, 8),    # 8.1%
    ]

    chart = PChart()
    chart.fit(test_series)

    ucl, lcl, p_bar = chart.get_control_limits()
    print(f"中心线 p̄ = {p_bar:.4f}")
    print(f"控制限 UCL = {ucl:.4f}, LCL = {lcl:.4f}")
    print()

    print("批量检测：")
    alert_indices = chart.check_batch(test_series)
    print(f"超限索引: {alert_indices}")
    print()

    print("逐期检测：")
    for i, (n, d) in enumerate(test_series):
        result = chart.check(n, d)
        status = "✓" if result.in_control else "✗ 超限!"
        print(f"  第{i+1}期: n={n}, d={d}, p={result.p_val:.4f} {status}")

    print()
    print("测试通过" if alert_indices == [3] else "测试失败")
    sys.exit(0 if alert_indices == [3] else 1)
