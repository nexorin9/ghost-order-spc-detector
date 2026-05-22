"""
差异台账生成器：幽灵医嘱时间线
从超限格子提取具体医嘱记录，生成「幽灵医嘱时间线」
"""
from dataclasses import dataclass
from datetime import datetime

import pandas as pd


@dataclass
class TimelineEntry:
    """时间线条目：一条具体的幽灵医嘱"""
    datetime: datetime
    order_no: str
    patient_id: str
    doctor: str
    dept: str
    order_type: str
    status: str  # 通常是"待执行"（幽灵医嘱）

    def to_dict(self) -> dict:
        return {
            "datetime": self.datetime.isoformat() if self.datetime else None,
            "order_no": self.order_no,
            "patient_id": self.patient_id,
            "doctor": self.doctor,
            "dept": self.dept,
            "order_type": self.order_type,
            "status": self.status,
        }


class GhostOrderLedger:
    """
    幽灵医嘱台账生成器

    从 AlertCell 列表中提取具体医嘱记录，
    生成「幽灵医嘱时间线」，供医务科核查。
    """

    def __init__(self):
        self._entries: list[TimelineEntry] = []
        self._alert_cells: list = []
        self._orders_map: dict[str, list] = {}

    def build_timeline(
        self,
        orders: list,
        alert_cells: list,
    ) -> "GhostOrderLedger":
        """
        根据超限格子构建时间线

        Args:
            orders: Order 对象列表（全部医嘱）
            alert_cells: AlertCell 列表（超限格子）

        Returns:
            self（链式调用）
        """
        self._entries.clear()
        self._alert_cells = alert_cells

        # 按 (dept, doctor, order_type) 建索引，加速查找
        self._orders_map.clear()
        for order in orders:
            key = self._make_key(order)
            if key not in self._orders_map:
                self._orders_map[key] = []
            self._orders_map[key].append(order)

        # 遍历每个告警格子，展开为具体订单
        for cell in alert_cells:
            key = self._make_key_from_cell(cell)
            cell_orders = self._orders_map.get(key, [])

            for order in cell_orders:
                # 只保留幽灵医嘱（开立未执行且未取消）
                if getattr(order, 'is_ghost', False):
                    self._entries.append(TimelineEntry(
                        datetime=getattr(order, 'create_time', None),
                        order_no=str(getattr(order, 'order_no', '')),
                        patient_id=str(getattr(order, 'patient_id', '')),
                        doctor=str(getattr(order, 'doctor', '')),
                        dept=str(getattr(order, 'dept', '')),
                        order_type=str(getattr(order, 'order_type', '')),
                        status=getattr(order, 'status', '待执行'),
                    ))

        # 按时间排序（早→晚）
        self._entries.sort(key=lambda e: e.datetime or datetime.min)
        return self

    def _make_key(self, order) -> str:
        """生成订单的唯一 key"""
        return f"{order.dept}||{order.doctor}||{order.order_type}"

    def _make_key_from_cell(self, cell) -> str:
        """从 AlertCell 生成 key"""
        return f"{cell.dept}||{cell.doctor}||{cell.order_type}"

    def to_dict_list(self) -> list[dict]:
        """
        转换为字典列表

        Returns:
            TimelineEntry 字典列表
        """
        return [entry.to_dict() for entry in self._entries]

    def to_dataframe(self) -> pd.DataFrame:
        """
        转换为 Pandas DataFrame

        Returns:
            DataFrame（含 datetime, order_no, patient_id, doctor, dept, order_type, status）
        """
        if not self._entries:
            return pd.DataFrame(
                columns=["datetime", "order_no", "patient_id", "doctor", "dept", "order_type", "status"]
            )

        data = [entry.to_dict() for entry in self._entries]
        df = pd.DataFrame(data)
        # 转换 datetime 列为 Pandas datetime 类型
        if "datetime" in df.columns:
            df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
        return df

    def get_summary_by_dept(self) -> dict[str, dict[str, int]]:
        """
        按病区汇总幽灵医嘱数

        Returns:
            {dept: {"count": N, "orders": [order_no, ...]}}
        """
        summary: dict[str, dict[str, int | list[str]]] = {}

        for entry in self._entries:
            if entry.dept not in summary:
                summary[entry.dept] = {"count": 0, "orders": []}
            summary[entry.dept]["count"] += 1
            if entry.order_no not in summary[entry.dept]["orders"]:
                summary[entry.dept]["orders"].append(entry.order_no)

        return summary

    def get_dept_ranking(self) -> list[tuple[str, int]]:
        """
        获取病区幽灵医嘱数排名

        Returns:
            [(dept, count), ...]，按 count 降序
        """
        summary = self.get_summary_by_dept()
        ranking = [(dept, data["count"]) for dept, data in summary.items()]
        ranking.sort(key=lambda x: x[1], reverse=True)
        return ranking

    @property
    def entries(self) -> list[TimelineEntry]:
        """获取所有时间线条目"""
        return self._entries

    @property
    def total_count(self) -> int:
        """幽灵医嘱总数"""
        return len(self._entries)

    def __len__(self) -> int:
        return self.total_count


if __name__ == "__main__":
    # 简单测试
    from datetime import datetime

    from src.adapters.his_model import Order
    from src.engine.multi_dim_engine import AlertCell

    print("GhostOrderLedger 测试")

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
            ucl=0.20,
            lcl=0.01,
            p_bar=0.10,
            n_total=10,
            d_ghost=2,
            is_cold_start=False,
        )
    ]

    ledger = GhostOrderLedger()
    ledger.build_timeline(orders, alert_cells)

    print(f"时间线共 {len(ledger)} 条幽灵医嘱")
    print(f"病区排名：{ledger.get_dept_ranking()}")
    print(f"按病区汇总：{ledger.get_summary_by_dept()}")

    df = ledger.to_dataframe()
    print(f"\nDataFrame 预览：\n{df}")

    dict_list = ledger.to_dict_list()
    print(f"\n字典列表（前3条）：{dict_list[:3]}")

    print("\n测试通过" if len(ledger) > 0 else "测试失败")
