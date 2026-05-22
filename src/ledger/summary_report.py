"""
差异台账生成器：汇总报告
生成综合汇总报告（含超限概览、病区排名、趋势描述），
支持 Rich CLI 彩色输出和 JSON 导出。
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from rich.panel import Panel
from rich.table import Table


@dataclass
class TrendDescription:
    """趋势描述结果"""
    current_rate: float
    previous_rate: float
    change_abs: float
    change_pct: float
    direction: str  # "up", "down", "stable"
    description: str


class SummaryReportGenerator:
    """
    汇总报告生成器

    生成综合汇总报告（含超限概览、病区排名、趋势描述），
    支持 Rich CLI 彩色输出和 JSON 导出。
    """

    def __init__(
        self,
        total_alerts: int = 0,
        dept_ranking: list[tuple[str, int]] | None = None,
        top_offenders: list[dict] | None = None,
        trend: TrendDescription | None = None,
        cold_start: bool = False,
        period_days: int = 30,
    ):
        """
        初始化汇总报告生成器

        Args:
            total_alerts: 告警总数
            dept_ranking: 病区排名 [(dept, count), ...]
            top_offenders: 重点关注对象 [{dept, doctor, order_type, p_val, n, d}, ...]
            trend: 趋势描述对象
            cold_start: 是否为冷启动模式
            period_days: 检测周期天数
        """
        self.total_alerts = total_alerts
        self.dept_ranking = dept_ranking or []
        self.top_offenders = top_offenders or []
        self.trend = trend
        self.cold_start = cold_start
        self.period_days = period_days

    def generate(
        self,
        alerts: list,
        ledger: Any,
    ) -> "SummaryReportGenerator":
        """
        根据告警和台账生成汇总信息

        Args:
            alerts: AlertCell 列表
            ledger: GhostOrderLedger 实例

        Returns:
            self（链式调用）
        """
        # 更新告警总数
        self.total_alerts = len(alerts)

        # 获取病区排名
        self.dept_ranking = ledger.get_dept_ranking()

        # 生成 top_offenders
        self.top_offenders = []
        for alert in alerts[:10]:
            self.top_offenders.append({
                "dept": alert.dept,
                "doctor": alert.doctor,
                "order_type": alert.order_type,
                "p_val": alert.p_val,
                "n_total": alert.n_total,
                "d_ghost": alert.d_ghost,
                "rate": alert.d_ghost / alert.n_total if alert.n_total > 0 else 0,
            })

        return self

    def to_rich_table(self) -> Table:
        """
        生成 Rich 格式表格（用于 CLI 彩色输出）

        Returns:
            Rich Table 对象
        """
        table = Table(title="幽灵医嘱检测汇总", show_header=True, header_style="bold magenta")
        table.add_column("排名", justify="center", style="cyan", width=6)
        table.add_column("病区", style="yellow")
        table.add_column("幽灵医嘱数", justify="right", style="red")

        for rank, (dept, count) in enumerate(self.dept_ranking, start=1):
            rank_str = f"#{rank}"
            table.add_row(rank_str, dept, str(count))

        return table

    def to_rich_panel(self) -> Panel:
        """
        生成 Rich Panel（用于 CLI 汇总信息展示）

        Returns:
            Rich Panel 对象
        """
        # 构建摘要文本
        lines = []

        mode_str = "（冷启动模式，数据敏感度有限）" if self.cold_start else ""
        lines.append(f"[bold]检测周期：[/bold]{self.period_days} 天 {mode_str}")
        lines.append(f"[bold]告警格子总数：[/bold]{self.total_alerts}")
        lines.append(f"[bold]涉及病区数：[/bold]{len(self.dept_ranking)}")

        if self.trend:
            lines.append("")
            lines.append(f"[bold]趋势：[/bold]{self.trend.description}")

        if self.top_offenders:
            lines.append("")
            lines.append("[bold]Top 3 可疑病区：[/bold]")
            for i, offender in enumerate(self.top_offenders[:3], start=1):
                rate_pct = offender["rate"] * 100
                lines.append(
                    f"  {i}. {offender['dept']} / {offender['doctor']} / {offender['order_type']} "
                    f"幽灵率={rate_pct:.1f}%（{offender['d_ghost']}/{offender['n_total']}）"
                )

        content = "\n".join(lines)
        return Panel(content, title="汇总报告", border_style="green")

    def to_dict(self) -> dict:
        """
        转换为字典格式（用于 JSON 导出）

        Returns:
            字典格式的汇总报告
        """
        result = {
            "report_time": datetime.now().isoformat(),
            "period_days": self.period_days,
            "cold_start": self.cold_start,
            "total_alerts": self.total_alerts,
            "dept_count": len(self.dept_ranking),
            "dept_ranking": [
                {"rank": rank, "dept": dept, "ghost_count": count}
                for rank, (dept, count) in enumerate(self.dept_ranking, start=1)
            ],
            "top_offenders": self.top_offenders,
        }

        if self.trend:
            result["trend"] = {
                "current_rate": self.trend.current_rate,
                "previous_rate": self.trend.previous_rate,
                "change_abs": self.trend.change_abs,
                "change_pct": self.trend.change_pct,
                "direction": self.trend.direction,
                "description": self.trend.description,
            }

        return result

    def to_json(self, indent: int = 2) -> str:
        """
        导出为 JSON 字符串

        Args:
            indent: JSON 缩进

        Returns:
            JSON 格式字符串
        """
        import json
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)

    def set_trend(self, current_rate: float, previous_rate: float | None = None) -> "SummaryReportGenerator":
        """
        设置趋势描述

        Args:
            current_rate: 当前周期幽灵率
            previous_rate: 上周期幽灵率（可选）

        Returns:
            self（链式调用）
        """
        if previous_rate is None or previous_rate == 0:
            direction = "unknown"
            change_abs = 0.0
            change_pct = 0.0
            if current_rate > 0.1:
                description = f"当前幽灵率为 {current_rate * 100:.2f}%，处于较高水平，建议关注。"
            elif current_rate > 0:
                description = f"当前幽灵率为 {current_rate * 100:.2f}%，处于可控范围。"
            else:
                description = "未检测到幽灵医嘱。"
        else:
            change_abs = current_rate - previous_rate
            change_pct = (change_abs / previous_rate) * 100 if previous_rate > 0 else 0

            if change_abs > 0.05:
                direction = "up"
                description = (
                    f"幽灵医嘱率较上周期上升 {change_abs * 100:.2f} 个百分点 "
                    f"（{previous_rate * 100:.2f}% → {current_rate * 100:.2f}%），"
                    f"增幅 {change_pct:.1f}%，需重点关注。"
                )
            elif change_abs < -0.05:
                direction = "down"
                description = (
                    f"幽灵医嘱率较上周期下降 {abs(change_abs) * 100:.2f} 个百分点 "
                    f"（{previous_rate * 100:.2f}% → {current_rate * 100:.2f}%），"
                    f"降幅 {abs(change_pct):.1f}%，趋势向好。"
                )
            else:
                direction = "stable"
                description = (
                    f"幽灵医嘱率较上周期基本持平 "
                    f"（{previous_rate * 100:.2f}% → {current_rate * 100:.2f}%），"
                    f"波动在正常范围内。"
                )

        self.trend = TrendDescription(
            current_rate=current_rate,
            previous_rate=previous_rate or 0.0,
            change_abs=change_abs,
            change_pct=change_pct,
            direction=direction,
            description=description,
        )
        return self

    def __len__(self) -> int:
        """告警格子总数"""
        return self.total_alerts


if __name__ == "__main__":
    # 简单测试
    print("SummaryReportGenerator 测试")

    from src.engine.multi_dim_engine import AlertCell

    # 创建测试告警
    alerts = [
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
        ),
        AlertCell(
            dept="Dept002",
            doctor="DoctorB",
            order_type="长期",
            p_val=0.18,
            ucl=0.20,
            lcl=0.01,
            p_bar=0.10,
            n_total=10,
            d_ghost=1,
            is_cold_start=False,
        ),
    ]

    # 创建汇总报告生成器
    reporter = SummaryReportGenerator(period_days=30, cold_start=False)

    # 模拟 ledger 数据
    class MockLedger:
        def get_dept_ranking(self):
            return [("Dept001", 5), ("Dept002", 3), ("Dept003", 2)]

        def get_summary_by_dept(self):
            return {
                "Dept001": {"count": 5, "orders": ["O1", "O2"]},
                "Dept002": {"count": 3, "orders": ["O3"]},
                "Dept003": {"count": 2, "orders": ["O4"]},
            }

    ledger = MockLedger()
    reporter.generate(alerts, ledger)

    # 测试 Rich 表格
    print("\n[Rich 表格]")
    table = reporter.to_rich_table()
    from rich.console import Console
    console = Console()
    console.print(table)

    # 测试 Rich Panel
    print("\n[Rich Panel]")
    panel = reporter.to_rich_panel()
    console.print(panel)

    # 测试 JSON
    print("\n[JSON]")
    json_str = reporter.to_json()
    print(json_str[:200])

    # 测试趋势
    print("\n[趋势描述]")
    reporter.set_trend(current_rate=0.15, previous_rate=0.10)
    if reporter.trend:
        print(reporter.trend.description)

    print("\n测试通过")
