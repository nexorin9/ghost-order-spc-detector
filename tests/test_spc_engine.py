"""
SPC 检测引擎单元测试
测试 P-Chart 核心算法
"""
import pytest
from src.engine.spc_engine import PChart, PChartResult, create_pchart_from_orders
from src.adapters.his_model import Order
from datetime import datetime


class TestPChart:
    """测试 P-Chart 核心算法"""

    def test_pchart_fit(self):
        """测试 P-Chart 基线学习"""
        # 测试数据：(开立总数, 幽灵医嘱数)
        test_series = [
            (100, 8),   # 幽灵率 8%
            (95, 7),    # 7.4%
            (102, 9),   # 8.8%
            (100, 25),  # 25% <- 超限!
            (101, 6),   # 5.9%
            (99, 8),    # 8.1%
        ]

        chart = PChart()
        chart.fit(test_series)

        ucl, lcl, p_bar = chart.get_control_limits()
        assert p_bar > 0  # 基线幽灵率应大于 0
        assert ucl > p_bar  # UCL 应大于中心线
        assert lcl < p_bar  # LCL 应小于中心线
        assert ucl > lcl  # UCL 应大于 LCL

    def test_pchart_check_in_control(self):
        """测试正常情况检测"""
        test_series = [
            (100, 8),
            (95, 7),
            (102, 9),
            (100, 10),
            (101, 9),
            (99, 8),
        ]

        chart = PChart()
        chart.fit(test_series)

        # 正常范围内的值
        result = chart.check(100, 8)
        assert result.in_control is True
        assert result.p_bar > 0

    def test_pchart_check_out_of_control(self):
        """测试超限检测"""
        test_series = [
            (100, 8),
            (95, 7),
            (102, 9),
            (100, 9),
            (101, 9),
            (99, 8),
        ]

        chart = PChart()
        chart.fit(test_series)

        # 明显超限的值（25% 远高于 8% 基线）
        result = chart.check(100, 25)
        assert result.in_control is False

    def test_pchart_check_batch(self):
        """测试批量检测"""
        test_series = [
            (100, 8),
            (95, 7),
            (102, 9),
            (100, 25),  # 超限
            (101, 6),
            (99, 8),
        ]

        chart = PChart()
        chart.fit(test_series)

        alert_indices = chart.check_batch(test_series)
        assert 3 in alert_indices  # 第4期超限（索引3）

    def test_pchart_zero_n(self):
        """测试零样本情况"""
        test_series = [(100, 8), (95, 7)]

        chart = PChart()
        chart.fit(test_series)

        # n=0 视为正常（无数据）
        result = chart.check(0, 0)
        assert result.in_control is True

    def test_pchart_cold_start(self):
        """测试冷启动模式"""
        test_series = [
            (100, 25),  # 首期作为基线
            (95, 7),
            (102, 9),
        ]

        chart = PChart()
        chart.fit(test_series, cold_start=True)

        assert chart.is_cold_start is True
        ucl, lcl, p_bar = chart.get_control_limits()
        assert p_bar == 0.25  # 首期幽灵率

    def test_pchart_empty_series(self):
        """测试空数据异常"""
        chart = PChart()
        with pytest.raises(ValueError):
            chart.fit([])


class TestCreatePChartFromOrders:
    """测试从医嘱列表创建 P-Chart"""

    def test_create_pchart_from_orders(self):
        """测试从医嘱数据创建 P-chart"""
        orders = []
        for i in range(100):
            is_ghost = i % 10 == 9  # 10% 幽灵率
            orders.append(Order(
                order_no=f"ORD{i:04d}",
                patient_id=f"P{i:04d}",
                doctor=f"Doctor{i % 3}",
                dept=f"Dept{i % 2}",
                order_type="长期",
                create_time=datetime(2024, 1, 1),
                execute_time=None if is_ghost else datetime(2024, 1, 2),
                cancel_time=None,
            ))

        chart = create_pchart_from_orders(orders, cold_start=False)
        assert chart is not None
        ucl, lcl, p_bar = chart.get_control_limits()
        assert p_bar > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])