"""
HIS 数据适配层：数据模型与适配器
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

import pandas as pd


@dataclass
class Order:
    """医嘱数据模型"""
    order_no: str
    patient_id: str
    doctor: str
    dept: str
    order_type: str
    create_time: datetime
    execute_time: datetime | None = None
    cancel_time: datetime | None = None

    @property
    def is_long_term(self) -> bool:
        """是否长期医嘱"""
        return self.order_type in ("长期", "long_term", "L")

    @property
    def is_ghost(self) -> bool:
        """是否为幽灵医嘱（开立未执行且未取消）"""
        return (
            self.execute_time is None
            and self.cancel_time is None
            and self.is_long_term
        )

    @property
    def status(self) -> str:
        """医嘱状态"""
        if self.cancel_time is not None:
            return "已取消"
        elif self.execute_time is not None:
            return "已执行"
        else:
            return "待执行"


class HisDataAdapter(ABC):
    """HIS 数据适配器基类"""

    def __init__(self, config: dict):
        self.config = config
        self.field_mapping = config.get("field_mapping", {})
        self._reverse_mapping: dict | None = None

    @property
    def reverse_mapping(self) -> dict:
        """标准字段名 → HIS实际列名"""
        if self._reverse_mapping is None:
            self._reverse_mapping = {v: k for k, v in self.field_mapping.items()}
        return self._reverse_mapping

    @abstractmethod
    def load_orders(self, **kwargs) -> list[Order]:
        """加载医嘱数据，返回 Order 列表"""
        pass

    def _map_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """将 HIS 实际列名映射为标准字段名"""
        rename_map = {
            his_col: std
            for his_col, std in self.field_mapping.items()
            if his_col in df.columns
        }
        return df.rename(columns=rename_map)

    def _row_to_order(self, row: pd.Series) -> Order:
        """将 DataFrame 行转换为 Order 对象"""
        def parse_dt(val) -> datetime | None:
            """解析日期时间，处理空字符串和 NaN"""
            if pd.isna(val):
                return None
            if isinstance(val, str) and val.strip() == "":
                return None
            return pd.to_datetime(val)

        return Order(
            order_no=str(row["order_no"]),
            patient_id=str(row["patient_id"]),
            doctor=str(row["doctor"]),
            dept=str(row["dept"]),
            order_type=str(row["order_type"]),
            create_time=parse_dt(row["create_time"]),
            execute_time=parse_dt(row["execute_time"]),
            cancel_time=parse_dt(row["cancel_time"]),
        )


class CsvAdapter(HisDataAdapter):
    """CSV 适配器：读取 CSV 格式 HIS 数据"""

    def load_orders(self, **kwargs) -> list[Order]:
        file_path: str = kwargs.get("file_path", "")
        if not file_path:
            raise ValueError("CSV adapter requires 'file_path' argument")

        csv_config = self.config.get("csv", {})
        encoding = csv_config.get("encoding", "utf-8")
        skip_header = csv_config.get("skip_header", True)

        df = pd.read_csv(
            file_path,
            encoding=encoding,
            skiprows=[0] if skip_header else None,
        )
        df = self._map_columns(df)
        return [self._row_to_order(row) for _, row in df.iterrows()]


class SqliteAdapter(HisDataAdapter):
    """SQLite 适配器：读取 SQLite 格式 HIS 数据"""

    def load_orders(self, **kwargs) -> list[Order]:
        db_path: str = kwargs.get("db_path", "")
        if not db_path:
            raise ValueError("SQLite adapter requires 'db_path' argument")

        table_name: str = kwargs.get("table_name", "orders")

        try:
            import sqlite3
        except ImportError:
            raise ImportError("sqlite3 module is required for SQLite adapter") from None

        conn = sqlite3.connect(db_path)
        try:
            df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
        finally:
            conn.close()

        df = self._map_columns(df)
        return [self._row_to_order(row) for _, row in df.iterrows()]
