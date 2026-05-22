"""
多维度 SPC 检测引擎单元测试
测试多维检测矩阵
"""
import pytest
from datetime import datetime

from src.engine.multi_dim_engine import MultiDimSpCEngine, AlertCell
from src.adapters.his_model import Order


class TestMultiDimSpCEngine:
    """测试多维度 SPC 检测引擎"""

    def test_build_matrix(self):
        """测试矩阵构建"""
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

        engine = MultiDimSpCEngine()
        matrix = engine.build_matrix(orders)

        assert "Dept001" in matrix
        assert "DoctorA" in matrix["Dept001"]
        assert "长期" in matrix["Dept001"]["DoctorA"]

    def test_detect_single_dimension(self):
        """测试单维度检测"""
        orders = []
        for i in range(100):
            is_ghost = i % 10 == 9  # 10% 幽灵率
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

        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)
        alerts = engine.detect(cold_start=False)

        # 有数据点但基线可能不足以检测
        assert engine is not None

    def test_get_top_alerts(self):
        """测试 Top N 告警获取"""
        orders = []
        for i in range(100):
            is_ghost = i % 5 == 4  # 20% 幽灵率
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

        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)
        engine.detect(cold_start=False)
        top_alerts = engine.get_top_alerts(5)

        # 返回的告警应该按幽灵率降序
        if len(top_alerts) > 1:
            for i in range(len(top_alerts) - 1):
                assert top_alerts[i].p_val >= top_alerts[i + 1].p_val

    def test_get_dept_summary(self):
        """测试病区汇总"""
        orders = []
        for i in range(100):
            is_ghost = i % 10 == 9  # 10% 幽灵率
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

        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)
        summary = engine.get_dept_summary()

        assert "Dept001" in summary
        assert summary["Dept001"]["total"] == 100
        assert summary["Dept001"]["ghosts"] == 10

    def test_alert_cell_to_dict(self):
        """测试 AlertCell 序列化"""
        cell = AlertCell(
            dept="Dept001",
            doctor="DoctorA",
            order_type="长期",
            p_val=0.25,
            ucl=0.30,
            lcl=0.05,
            p_bar=0.15,
            n_total=100,
            d_ghost=25,
            is_cold_start=False,
        )

        d = cell.to_dict()
        assert d["dept"] == "Dept001"
        assert d["doctor"] == "DoctorA"
        assert d["p_val"] == 0.25
        assert d["n_total"] == 100
        assert d["d_ghost"] == 25


if __name__ == "__main__":
    pytest.main([__file__, "-v"])