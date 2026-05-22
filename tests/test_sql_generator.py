"""
SqlGenerator 单元测试
"""
import pytest
from src.adapters.sql_generator import SqlGenerator


@pytest.fixture
def sample_config():
    return {
        "adapter_type": "csv",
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
        "order_type_values": {
            "long_term": ["长期", "long_term", "L"],
            "temporary": ["临时", "temporary", "T"],
        },
    }


@pytest.fixture
def sql_gen(sample_config):
    return SqlGenerator(sample_config)


def test_generate_ghost_orders_query(sql_gen):
    """测试幽灵医嘱查询生成"""
    query = sql_gen.generate_ghost_orders_query()

    assert "SELECT" in query
    assert "FROM orders" in query
    assert "create_time IS NOT NULL" in query
    assert "execute_time IS NULL" in query
    assert "cancel_time IS NULL" in query
    assert "order_type IN ('长期', 'long_term', 'L')" in query
    assert "ORDER BY create_time DESC" in query


def test_generate_ghost_orders_by_dept_query(sql_gen):
    """测试按病区聚合查询生成"""
    query = sql_gen.generate_ghost_orders_by_dept_query()

    assert "GROUP BY dept" in query
    assert "ghost_order_count" in query
    assert "ORDER BY ghost_order_count DESC" in query


def test_generate_ghost_orders_by_doctor_query(sql_gen):
    """测试按医生聚合查询生成"""
    query = sql_gen.generate_ghost_orders_by_doctor_query()

    assert "GROUP BY doctor, dept" in query
    assert "ghost_order_count" in query
    assert "ORDER BY ghost_order_count DESC" in query


def test_generate_ghost_orders_by_order_type_query(sql_gen):
    """测试按品规聚合查询生成"""
    query = sql_gen.generate_ghost_orders_by_order_type_query()

    assert "GROUP BY order_type" in query
    assert "ghost_order_count" in query


def test_generate_period_stats_query(sql_gen):
    """测试周期统计查询生成"""
    query = sql_gen.generate_period_stats_query()

    assert "DATE(create_time)" in query
    assert "total_orders" in query
    assert "executed_orders" in query
    assert "ghost_orders" in query
    assert "GROUP BY DATE(create_time), dept" in query


def test_custom_field_mapping(sample_config):
    """测试自定义字段映射"""
    custom_config = sample_config.copy()
    custom_config["field_mapping"] = {
        "order_no": "yzno",
        "patient_id": "patno",
        "doctor": "yzdoctor",
        "dept": "deptcode",
        "order_type": "yzlx",
        "create_time": "kssj",
        "execute_time": "zxsj",
        "cancel_time": "qxsj",
    }

    gen = SqlGenerator(custom_config)
    query = gen.generate_ghost_orders_query()

    assert "yzno" in query
    assert "patno" in query
    assert "yzdoctor" in query
    assert "deptcode" in query
    assert "yzlx" in query
    assert "kssj" in query
    assert "zxsj" in query
    assert "qxsj" in query


def test_override_config(sql_gen, sample_config):
    """测试覆盖配置"""
    custom_config = {
        "field_mapping": {
            "order_no": "custom_order_no",
            "patient_id": "custom_patient_id",
            "doctor": "custom_doctor",
            "dept": "custom_dept",
            "order_type": "custom_order_type",
            "create_time": "custom_create_time",
            "execute_time": "custom_execute_time",
            "cancel_time": "custom_cancel_time",
        },
        "order_type_values": {
            "long_term": ["permanent"],
        },
    }

    query = sql_gen.generate_ghost_orders_query(custom_config)

    assert "custom_order_no" in query
    assert "custom_create_time IS NOT NULL" in query
    assert "custom_order_type IN ('permanent')" in query


if __name__ == "__main__":
    pytest.main([__file__, "-v"])