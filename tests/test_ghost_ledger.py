"""
幽灵医嘱台账生成器单元测试
测试台账生成和时间线构建
"""
import pytest
from datetime import datetime

from src.engine.multi_dim_engine import AlertCell
from src.ledger.ghost_ledger import GhostOrderLedger, TimelineEntry
from src.adapters.his_model import Order


class TestGhostOrderLedger:
    """测试幽灵医嘱台账生成器"""

    def test_build_timeline(self):
        """测试时间线构建"""
        # 创建测试医嘱
        orders = []
        for i in range(50):
            is_ghost = i % 5 == 4  # 20% 幽灵率
            orders.append(Order(
                order_no=f"ORD{i:04d}",
                patient_id=f"P{i:04d}",
                doctor="DoctorA",
                dept="Dept001",
                order_type="长期",
                create_time=datetime(2024, 1, 1),
                execute_time=None if is_ghost else datetime(2024, 1, 2),
                cancel_time=None,
            ))

        # 创建告警格子
        alert_cells = [
            AlertCell(
                dept="Dept001",
                doctor="DoctorA",
                order_type="长期",
                p_val=0.25,
                ucl=0.30,
                lcl=0.05,
                p_bar=0.15,
                n_total=10,
                d_ghost=2,
                is_cold_start=False,
            )
        ]

        ledger = GhostOrderLedger()
        ledger.build_timeline(orders, alert_cells)

        assert len(ledger) > 0  # 应该有幽灵医嘱

    def test_get_summary_by_dept(self):
        """测试按病区汇总"""
        orders = []
        for i in range(50):
            is_ghost = i % 5 == 4
            orders.append(Order(
                order_no=f"ORD{i:04d}",
                patient_id=f"P{i:04d}",
                doctor="DoctorA",
                dept="Dept001",
                order_type="长期",
                create_time=datetime(2024, 1, 1),
                execute_time=None if is_ghost else datetime(2024, 1, 2),
                cancel_time=None,
            ))

        alert_cells = [
            AlertCell(
                dept="Dept001",
                doctor="DoctorA",
                order_type="长期",
                p_val=0.25,
                ucl=0.30,
                lcl=0.05,
                p_bar=0.15,
                n_total=10,
                d_ghost=2,
                is_cold_start=False,
            )
        ]

        ledger = GhostOrderLedger()
        ledger.build_timeline(orders, alert_cells)
        summary = ledger.get_summary_by_dept()

        assert "Dept001" in summary
        assert summary["Dept001"]["count"] > 0

    def test_get_dept_ranking(self):
        """测试病区排名"""
        orders = []
        for i in range(50):
            is_ghost = i % 5 == 4
            orders.append(Order(
                order_no=f"ORD{i:04d}",
                patient_id=f"P{i:04d}",
                doctor="DoctorA",
                dept="Dept001",
                order_type="长期",
                create_time=datetime(2024, 1, 1),
                execute_time=None if is_ghost else datetime(2024, 1, 2),
                cancel_time=None,
            ))

        alert_cells = [
            AlertCell(
                dept="Dept001",
                doctor="DoctorA",
                order_type="长期",
                p_val=0.25,
                ucl=0.30,
                lcl=0.05,
                p_bar=0.15,
                n_total=10,
                d_ghost=2,
                is_cold_start=False,
            )
        ]

        ledger = GhostOrderLedger()
        ledger.build_timeline(orders, alert_cells)
        ranking = ledger.get_dept_ranking()

        # 排名应该按幽灵医嘱数降序
        for i in range(len(ranking) - 1):
            assert ranking[i][1] >= ranking[i + 1][1]

    def test_to_dataframe(self):
        """测试 DataFrame 输出"""
        orders = []
        for i in range(30):
            is_ghost = i % 5 == 4
            orders.append(Order(
                order_no=f"ORD{i:04d}",
                patient_id=f"P{i:04d}",
                doctor="DoctorA",
                dept="Dept001",
                order_type="长期",
                create_time=datetime(2024, 1, 1),
                execute_time=None if is_ghost else datetime(2024, 1, 2),
                cancel_time=None,
            ))

        alert_cells = [
            AlertCell(
                dept="Dept001",
                doctor="DoctorA",
                order_type="长期",
                p_val=0.25,
                ucl=0.30,
                lcl=0.05,
                p_bar=0.15,
                n_total=6,
                d_ghost=2,
                is_cold_start=False,
            )
        ]

        ledger = GhostOrderLedger()
        ledger.build_timeline(orders, alert_cells)
        df = ledger.to_dataframe()

        assert len(df.columns) > 0
        assert "order_no" in df.columns or "dept" in df.columns or len(df) > 0

    def test_empty_timeline(self):
        """测试空时间线"""
        ledger = GhostOrderLedger()
        ledger.build_timeline([], [])

        assert len(ledger) == 0
        assert ledger.total_count == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])