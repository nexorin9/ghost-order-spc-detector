"""
SPC 检测引擎：多维度检测矩阵
按病区(dept)、医生(doctor)、品规(order_type)三个维度分别构建 SPC 检测矩阵
"""
from collections import defaultdict
from dataclasses import dataclass

from .spc_engine import PChart


@dataclass
class AlertCell:
    """告警格子：一个具体的（病区+医生+品规）组合"""
    dept: str
    doctor: str
    order_type: str
    p_val: float
    ucl: float
    lcl: float
    p_bar: float
    n_total: int  # 开立总数
    d_ghost: int  # 幽灵医嘱数
    is_cold_start: bool = False

    def to_dict(self) -> dict:
        return {
            "dept": self.dept,
            "doctor": self.doctor,
            "order_type": self.order_type,
            "p_val": self.p_val,
            "ucl": self.ucl,
            "lcl": self.lcl,
            "p_bar": self.p_bar,
            "n_total": self.n_total,
            "d_ghost": self.d_ghost,
            "is_cold_start": self.is_cold_start,
        }


class MultiDimSpCEngine:
    """
    多维度 SPC 检测引擎

    支持按病区(dept)、医生(doctor)、品规(order_type)三个维度
    分别构建 SPC 检测矩阵，对每个维度格子独立跑 P-Chart
    """

    def __init__(self, n_min: int = 30):
        """
        初始化多维度 SPC 引擎

        Args:
            n_min: 最小样本量（用于控制限计算）
        """
        self.n_min = n_min
        self._matrix: dict[str, dict[str, dict[str, list[tuple[int, int]]]]] = defaultdict(
            lambda: defaultdict(lambda: defaultdict(list))
        )
        self._charts: dict[str, dict[str, dict[str, PChart]]] = defaultdict(
            lambda: defaultdict(dict)
        )
        self._cold_start: bool = False

    def build_matrix(self, orders: list) -> dict:
        """
        从医嘱列表构建三维矩阵

        Args:
            orders: Order 对象列表

        Returns:
            三维矩阵字典 {dept: {doctor: {order_type: [(n, d), ...]}}}
        """
        self._matrix.clear()

        for order in orders:
            if not hasattr(order, 'is_long_term') or not order.is_long_term:
                continue

            dept = str(order.dept)
            doctor = str(order.doctor)
            order_type = str(order.order_type)

            n_total = 1
            d_ghost = 1 if getattr(order, 'is_ghost', False) else 0

            self._matrix[dept][doctor][order_type].append((n_total, d_ghost))

        return self._matrix

    def detect(self, cold_start: bool = False, use_existing_baseline: bool = False) -> list[AlertCell]:
        """
        对每个维度格子独立跑 P-Chart，返回所有超限格子

        Args:
            cold_start: 是否冷启动模式
            use_existing_baseline: 若为True，跳过 fit() 步骤，直接用已有的 chart（在加载基线后使用）

        Returns:
            AlertCell 列表（所有超限格子）
        """
        self._cold_start = cold_start
        if not use_existing_baseline:
            self._charts.clear()
        alerts: list[AlertCell] = []

        for dept, doctors in self._matrix.items():
            for doctor, order_types in doctors.items():
                for order_type, series in order_types.items():
                    if len(series) < 2:
                        # 数据点太少，无法做 SPC，视为正常
                        continue

                    if not use_existing_baseline:
                        chart = PChart(n_min=self.n_min)
                        try:
                            chart.fit(series, cold_start=cold_start)
                        except ValueError:
                            # 基线数据不足，跳过
                            continue

                        self._charts[dept][doctor][order_type] = chart
                    else:
                        # 使用已加载的基线，直接 check
                        chart = self._charts.get(dept, {}).get(doctor, {}).get(order_type)
                        if chart is None:
                            continue

                    # 获取最后一期的检测结果
                    if series:
                        n_last, d_last = series[-1]
                        result = chart.check(n_last, d_last)

                        if not result.in_control:
                            alerts.append(AlertCell(
                                dept=dept,
                                doctor=doctor,
                                order_type=order_type,
                                p_val=result.p_val,
                                ucl=result.ucl,
                                lcl=result.lcl,
                                p_bar=result.p_bar,
                                n_total=n_last,
                                d_ghost=d_last,
                                is_cold_start=result.is_cold_start,
                            ))

        return alerts

    def get_alerts(self) -> list[AlertCell]:
        """
        获取所有当前告警

        Returns:
            AlertCell 列表
        """
        return self.detect(cold_start=self._cold_start)

    def get_top_alerts(self, n: int = 10) -> list[AlertCell]:
        """
        获取最可疑的 Top N 格子（按幽灵率从高到低排序）

        Args:
            n: 返回数量

        Returns:
            AlertCell 列表（按 p_val 降序）
        """
        alerts = self.get_alerts()
        # 按幽灵率（p_val）降序排列
        alerts.sort(key=lambda a: a.p_val, reverse=True)
        return alerts[:n]

    def get_control_limits(self, dept: str, doctor: str, order_type: str) -> tuple[float, float, float] | None:
        """
        获取指定格子的控制限

        Args:
            dept: 病区
            doctor: 医生
            order_type: 品规

        Returns:
            (ucl, lcl, p_bar) 或 None（若不存在）
        """
        if dept in self._charts and doctor in self._charts[dept] and order_type in self._charts[dept][doctor]:
            return self._charts[dept][doctor][order_type].get_control_limits()
        return None

    def get_series(self, dept: str, doctor: str, order_type: str) -> list[tuple[int, int]] | None:
        """
        获取指定格子的时序数据

        Args:
            dept: 病区
            doctor: 医生
            order_type: 品规

        Returns:
            时序数据列表或 None（若不存在）
        """
        if dept in self._matrix and doctor in self._matrix[dept] and order_type in self._matrix[dept][doctor]:
            return self._matrix[dept][doctor][order_type]
        return None

    def get_dept_summary(self) -> dict[str, dict[str, int]]:
        """
        按病区汇总统计

        Returns:
            {dept: {"total": n, "ghosts": d, "rate": p}}
        """
        summary = {}
        for dept, doctors in self._matrix.items():
            total = 0
            ghosts = 0
            for doctor, order_types in doctors.items():
                for order_type, series in order_types.items():
                    for n, d in series:
                        total += n
                        ghosts += d
            summary[dept] = {
                "total": total,
                "ghosts": ghosts,
                "rate": ghosts / total if total > 0 else 0.0,
            }
        return summary


if __name__ == "__main__":
    # 简单测试
    print("MultiDimSpCEngine 测试")

    from datetime import datetime

    from src.adapters.his_model import Order

    # 创建测试医嘱数据
    orders = []
    for i in range(100):
        is_ghost = i % 10 == 9  # 每10个有一个幽灵医嘱（10%）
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
    alerts = engine.detect(cold_start=False)

    print(f"检测到 {len(alerts)} 个告警格子")
    for alert in alerts[:5]:
        print(f"  {alert.dept} / {alert.doctor} / {alert.order_type}: p={alert.p_val:.4f}, UCL={alert.ucl:.4f}")

    top_alerts = engine.get_top_alerts(3)
    print("\nTop 3 告警：")
    for a in top_alerts:
        print(f"  {a.dept}.{a.doctor}.{a.order_type}: p={a.p_val:.4f}, n={a.n_total}, d={a.d_ghost}")

    print("\n测试通过" if len(alerts) > 0 else "测试失败")
