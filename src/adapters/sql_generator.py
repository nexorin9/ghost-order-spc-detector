"""
HIS SQL 查询生成器
根据 his_config.yaml 的字段映射生成跨HIS厂商的SQL查询
"""


class SqlGenerator:
    """SQL 查询生成器"""

    def __init__(self, config: dict):
        self.config = config
        self.field_mapping = config.get("field_mapping", {})

    def _get_col(self, std_name: str) -> str:
        """获取标准字段名对应的实际列名"""
        return self.field_mapping.get(std_name, std_name)

    def generate_ghost_orders_query(self, config: dict | None = None) -> str:
        """
        生成「幽灵医嘱」查询 SQL

        逻辑：create_time IS NOT NULL AND execute_time IS NULL AND cancel_time IS NULL
        即：开立了但未执行且未取消的医嘱

        Returns:
            SQL 查询字符串
        """
        cfg = config or self.config
        fm = cfg.get("field_mapping", {})

        order_no = fm.get("order_no", "order_no")
        patient_id = fm.get("patient_id", "patient_id")
        doctor = fm.get("doctor", "doctor")
        dept = fm.get("dept", "dept")
        order_type = fm.get("order_type", "order_type")
        create_time = fm.get("create_time", "create_time")
        execute_time = fm.get("execute_time", "execute_time")
        cancel_time = fm.get("cancel_time", "cancel_time")

        # 长期医嘱类型值
        order_type_values = cfg.get("order_type_values", {})
        long_term_values = order_type_values.get("long_term", ["长期", "long_term", "L"])
        long_term_values_str = "', '".join(long_term_values)

        query = f"""
SELECT
    {order_no}     AS order_no,
    {patient_id}   AS patient_id,
    {doctor}       AS doctor,
    {dept}         AS dept,
    {order_type}   AS order_type,
    {create_time}  AS create_time,
    {execute_time} AS execute_time,
    {cancel_time}  AS cancel_time
FROM orders
WHERE {create_time} IS NOT NULL
  AND {execute_time} IS NULL
  AND {cancel_time} IS NULL
  AND {order_type} IN ('{long_term_values_str}')
ORDER BY {create_time} DESC
""".strip()
        return query

    def generate_ghost_orders_by_dept_query(self, config: dict | None = None) -> str:
        """
        生成按病区聚合的幽灵医嘱查询

        Returns:
            SQL 查询字符串（GROUP BY 病区）
        """
        cfg = config or self.config
        fm = cfg.get("field_mapping", {})

        dept = fm.get("dept", "dept")
        create_time = fm.get("create_time", "create_time")
        execute_time = fm.get("execute_time", "execute_time")
        cancel_time = fm.get("cancel_time", "cancel_time")
        order_type = fm.get("order_type", "order_type")

        order_type_values = cfg.get("order_type_values", {})
        long_term_values = order_type_values.get("long_term", ["长期", "long_term", "L"])
        long_term_values_str = "', '".join(long_term_values)

        query = f"""
SELECT
    {dept}         AS dept,
    COUNT(*)       AS ghost_order_count,
    MIN({create_time}) AS earliest_create_time,
    MAX({create_time}) AS latest_create_time
FROM orders
WHERE {create_time} IS NOT NULL
  AND {execute_time} IS NULL
  AND {cancel_time} IS NULL
  AND {order_type} IN ('{long_term_values_str}')
GROUP BY {dept}
ORDER BY ghost_order_count DESC
""".strip()
        return query

    def generate_ghost_orders_by_doctor_query(self, config: dict | None = None) -> str:
        """
        生成按医生聚合的幽灵医嘱查询

        Returns:
            SQL 查询字符串（GROUP BY 医生）
        """
        cfg = config or self.config
        fm = cfg.get("field_mapping", {})

        doctor = fm.get("doctor", "doctor")
        dept = fm.get("dept", "dept")
        create_time = fm.get("create_time", "create_time")
        execute_time = fm.get("execute_time", "execute_time")
        cancel_time = fm.get("cancel_time", "cancel_time")
        order_type = fm.get("order_type", "order_type")

        order_type_values = cfg.get("order_type_values", {})
        long_term_values = order_type_values.get("long_term", ["长期", "long_term", "L"])
        long_term_values_str = "', '".join(long_term_values)

        query = f"""
SELECT
    {doctor}       AS doctor,
    {dept}         AS dept,
    COUNT(*)       AS ghost_order_count,
    MIN({create_time}) AS earliest_create_time,
    MAX({create_time}) AS latest_create_time
FROM orders
WHERE {create_time} IS NOT NULL
  AND {execute_time} IS NULL
  AND {cancel_time} IS NULL
  AND {order_type} IN ('{long_term_values_str}')
GROUP BY {doctor}, {dept}
ORDER BY ghost_order_count DESC
""".strip()
        return query

    def generate_ghost_orders_by_order_type_query(self, config: dict | None = None) -> str:
        """
        生成按品规（order_type）聚合的幽灵医嘱查询

        Returns:
            SQL 查询字符串（GROUP BY 医嘱类型）
        """
        cfg = config or self.config
        fm = cfg.get("field_mapping", {})

        order_type = fm.get("order_type", "order_type")
        create_time = fm.get("create_time", "create_time")
        execute_time = fm.get("execute_time", "execute_time")
        cancel_time = fm.get("cancel_time", "cancel_time")

        order_type_values = cfg.get("order_type_values", {})
        long_term_values = order_type_values.get("long_term", ["长期", "long_term", "L"])
        long_term_values_str = "', '".join(long_term_values)

        query = f"""
SELECT
    {order_type}   AS order_type,
    COUNT(*)       AS ghost_order_count,
    MIN({create_time}) AS earliest_create_time,
    MAX({create_time}) AS latest_create_time
FROM orders
WHERE {create_time} IS NOT NULL
  AND {execute_time} IS NULL
  AND {cancel_time} IS NULL
  AND {order_type} IN ('{long_term_values_str}')
GROUP BY {order_type}
ORDER BY ghost_order_count DESC
""".strip()
        return query

    def generate_period_stats_query(self, config: dict | None = None) -> str:
        """
        生成周期统计查询（用于 SPC 计算）

        返回每个周期的开立数、执行确认数

        Returns:
            SQL 查询字符串
        """
        cfg = config or self.config
        fm = cfg.get("field_mapping", {})

        create_time = fm.get("create_time", "create_time")
        execute_time = fm.get("execute_time", "execute_time")
        cancel_time = fm.get("cancel_time", "cancel_time")
        order_type = fm.get("order_type", "order_type")
        dept = fm.get("dept", "dept")

        order_type_values = cfg.get("order_type_values", {})
        long_term_values = order_type_values.get("long_term", ["长期", "long_term", "L"])
        long_term_values_str = "', '".join(long_term_values)

        query = f"""
SELECT
    DATE({create_time}) AS order_date,
    COUNT(*)             AS total_orders,
    SUM(CASE WHEN {execute_time} IS NOT NULL THEN 1 ELSE 0 END) AS executed_orders,
    SUM(CASE WHEN {execute_time} IS NULL AND {cancel_time} IS NULL THEN 1 ELSE 0 END) AS ghost_orders,
    {dept}               AS dept
FROM orders
WHERE {create_time} IS NOT NULL
  AND {order_type} IN ('{long_term_values_str}')
GROUP BY DATE({create_time}), {dept}
ORDER BY order_date ASC
""".strip()
        return query


if __name__ == "__main__":
    import yaml

    with open("data/his_config.yaml", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    gen = SqlGenerator(config)

    print("=== 幽灵医嘱查询 ===")
    print(gen.generate_ghost_orders_query())
    print("\n=== 按病区聚合 ===")
    print(gen.generate_ghost_orders_by_dept_query())
    print("\n=== 按医生聚合 ===")
    print(gen.generate_ghost_orders_by_doctor_query())
    print("\n=== 按品规聚合 ===")
    print(gen.generate_ghost_orders_by_order_type_query())
    print("\n=== 周期统计 ===")
    print(gen.generate_period_stats_query())
