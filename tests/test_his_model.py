"""
HIS 数据模型单元测试
测试 Order dataclass 和适配器
"""
import pytest
from datetime import datetime

from src.adapters.his_model import Order, CsvAdapter


class TestOrder:
    """测试 Order 数据类"""

    def test_order_creation(self):
        """测试 Order 对象创建"""
        order = Order(
            order_no="ORD001",
            patient_id="P001",
            doctor="张三",
            dept="内科",
            order_type="长期",
            create_time=datetime(2024, 1, 1),
        )
        assert order.order_no == "ORD001"
        assert order.patient_id == "P001"
        assert order.doctor == "张三"
        assert order.dept == "内科"
        assert order.order_type == "长期"

    def test_is_long_term(self):
        """测试长期医嘱判断"""
        long_term = Order(
            order_no="ORD001",
            patient_id="P001",
            doctor="张三",
            dept="内科",
            order_type="长期",
            create_time=datetime(2024, 1, 1),
        )
        temporary = Order(
            order_no="ORD002",
            patient_id="P002",
            doctor="李四",
            dept="外科",
            order_type="临时",
            create_time=datetime(2024, 1, 1),
        )
        assert long_term.is_long_term is True
        assert temporary.is_long_term is False

    def test_is_ghost(self):
        """测试幽灵医嘱判断"""
        # 幽灵医嘱：开立未执行且未取消的长期医嘱
        ghost = Order(
            order_no="ORD001",
            patient_id="P001",
            doctor="张三",
            dept="内科",
            order_type="长期",
            create_time=datetime(2024, 1, 1),
            execute_time=None,
            cancel_time=None,
        )
        executed = Order(
            order_no="ORD002",
            patient_id="P002",
            doctor="李四",
            dept="外科",
            order_type="长期",
            create_time=datetime(2024, 1, 1),
            execute_time=datetime(2024, 1, 2),
            cancel_time=None,
        )
        cancelled = Order(
            order_no="ORD003",
            patient_id="P003",
            doctor="王五",
            dept="内科",
            order_type="长期",
            create_time=datetime(2024, 1, 1),
            execute_time=None,
            cancel_time=datetime(2024, 1, 2),
        )
        assert ghost.is_ghost is True
        assert executed.is_ghost is False
        assert cancelled.is_ghost is False

    def test_status(self):
        """测试医嘱状态"""
        pending = Order(
            order_no="ORD001",
            patient_id="P001",
            doctor="张三",
            dept="内科",
            order_type="长期",
            create_time=datetime(2024, 1, 1),
            execute_time=None,
            cancel_time=None,
        )
        executed = Order(
            order_no="ORD002",
            patient_id="P002",
            doctor="李四",
            dept="外科",
            order_type="长期",
            create_time=datetime(2024, 1, 1),
            execute_time=datetime(2024, 1, 2),
            cancel_time=None,
        )
        cancelled = Order(
            order_no="ORD003",
            patient_id="P003",
            doctor="王五",
            dept="内科",
            order_type="长期",
            create_time=datetime(2024, 1, 1),
            execute_time=None,
            cancel_time=datetime(2024, 1, 2),
        )
        assert pending.status == "待执行"
        assert executed.status == "已执行"
        assert cancelled.status == "已取消"


class TestCsvAdapter:
    """测试 CSV 适配器"""

    def test_adapter_with_mock_file(self, tmp_path):
        """测试 CSV 适配器读取"""
        # 创建临时 CSV 文件
        csv_file = tmp_path / "test_orders.csv"
        csv_file.write_text(
            "order_no,patient_id,doctor,dept,order_type,create_time,execute_time,cancel_time\n"
            "ORD001,P001,张三,内科,长期,2024-01-01 08:00:00,, \n"
            "ORD002,P002,李四,外科,长期,2024-01-01 09:00:00,2024-01-02 09:00:00,\n"
            "ORD003,P003,王五,内科,长期,2024-01-01 10:00:00,,\n",
            encoding="utf-8",
        )

        config = {
            "adapter_type": "csv",
            "csv": {"encoding": "utf-8", "skip_header": False},
            "field_mapping": {
                "order_no": "order_no",
                "patient_id": "patient_id",
                "doctor": "doctor",
                "dept": "dept",
                "order_type": "order_type",
                "create_time": "create_time",
                "execute_time": "execute_time",
                "cancel_time": "cancel_time",
            },
        }

        adapter = CsvAdapter(config)
        orders = adapter.load_orders(file_path=str(csv_file))

        assert len(orders) == 3
        assert orders[0].order_no == "ORD001"
        assert orders[0].is_ghost is True
        assert orders[1].is_ghost is False
        assert orders[2].order_no == "ORD003"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])