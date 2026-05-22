"""
CLI 可视化：Rich 彩色报告
使用 Rich 库实现彩色终端输出
"""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from src.engine.multi_dim_engine import AlertCell
from src.ledger.ghost_ledger import GhostOrderLedger


class RichReportPrinter:
    """Rich CLI 彩色报告输出器"""

    def __init__(self, console: Console | None = None):
        self.console = console or Console()

    def print_alert_table(self, alerts: list[AlertCell]) -> None:
        """
        打印超限告警表格
        红色 = 超限，黄色 = 边缘
        """
        if not alerts:
            self.console.print("[yellow]暂无超限告警[/yellow]")
            return

        table = Table(title="[bold red]幽灵医嘱超限告警[/bold red]", show_lines=True)
        table.add_column("排名", justify="right", style="cyan")
        table.add_column("病区", style="cyan")
        table.add_column("医生", style="cyan")
        table.add_column("品规", style="cyan")
        table.add_column("幽灵率", justify="right", style="magenta")
        table.add_column("幽灵/总数", justify="right")
        table.add_column("p̄", justify="right", style="blue")
        table.add_column("UCL", justify="right", style="red")
        table.add_column("LCL", justify="right", style="green")
        table.add_column("状态", style="bold")

        for i, alert in enumerate(alerts, 1):
            rate = alert.d_ghost / alert.n_total if alert.n_total > 0 else 0
            rate_str = f"{rate * 100:.1f}%"

            # 判断状态：超限（红）或边缘（黄）
            if rate > alert.ucl:
                status = "🔴 超限"
                status_style = "bold red"
            elif rate > alert.lcl:
                status = "🟡 边缘"
                status_style = "bold yellow"
            else:
                status = "🟢 正常"
                status_style = "bold green"

            # 幽灵率着色
            if rate > alert.ucl:
                rate_style = "bold red"
            elif rate > alert.lcl:
                rate_style = "bold yellow"
            else:
                rate_style = "green"

            table.add_row(
                str(i),
                alert.dept,
                alert.doctor,
                alert.order_type,
                f"[{rate_style}]{rate_str}[/{rate_style}]",
                f"{alert.d_ghost}/{alert.n_total}",
                f"{alert.p_bar:.3f}",
                f"{alert.ucl:.3f}",
                f"{alert.lcl:.3f}",
                f"[{status_style}]{status}[/{status_style}]",
            )

        self.console.print(table)

    def print_timeline(self, ledger: GhostOrderLedger, limit: int = 20) -> None:
        """
        打印幽灵医嘱时间线 Panel
        展示最近 N 条可疑医嘱的时间线
        """
        entries = ledger.to_dict_list()
        if not entries:
            self.console.print("[yellow]暂无时间线数据[/yellow]")
            return

        # 取前 limit 条
        display_entries = entries[:limit]

        # 构建时间线文本
        timeline_lines = []
        for entry in display_entries:
            order_no = entry.get("order_no", "N/A")
            patient_id = entry.get("patient_id", "N/A")
            doctor = entry.get("doctor", "N/A")
            dept = entry.get("dept", "N/A")
            order_type = entry.get("order_type", "N/A")
            create_time = entry.get("create_time", "N/A")

            line = f"[cyan]{create_time}[/cyan] | {order_type} | {doctor}@{dept} | 患者:{patient_id} | 医嘱:{order_no}"
            timeline_lines.append(line)

        if len(entries) > limit:
            timeline_lines.append(f"\n... 还有 {len(entries) - limit} 条记录")

        timeline_text = Text("\n".join(timeline_lines), style="white")
        panel = Panel(
            timeline_text,
            title="[bold yellow]幽灵医嘱时间线[/bold yellow]",
            border_style="yellow",
            padding=(1, 1),
        )
        self.console.print(panel)

    def print_dept_bar_chart(self, ledger: GhostOrderLedger, limit: int = 10) -> None:
        """
        打印病区幽灵医嘱横向柱状图
        展示幽灵医嘱数量最多的病区
        """
        # 使用 get_dept_ranking() 获取已排序的列表
        dept_ranking = ledger.get_dept_ranking()
        if not dept_ranking:
            self.console.print("[yellow]暂无病区数据[/yellow]")
            return

        # 取前 limit 个
        sorted_depts = dept_ranking[:limit]

        # 使用表格模拟柱状图
        table = Table(title="[bold cyan]病区幽灵医嘱排名[/bold cyan]", show_header=False, box=None)
        table.add_column("病区", style="cyan")
        table.add_column("数量", justify="right")

        for dept, count in sorted_depts:
            # 生成柱状条
            bar_length = min(count, 50)  # 最大50个字符
            bar = "█" * bar_length
            table.add_row(dept, f"[bold magenta]{bar} {count}[/bold magenta]")

        self.console.print(table)

    def print_summary(
        self,
        total_alerts: int,
        total_ghost_orders: int,
        total_orders: int,
        num_depts: int,
        cold_start: bool = False,
    ) -> None:
        """
        打印汇总信息 Panel
        展示整体检测概况
        """
        ghost_rate = (total_ghost_orders / total_orders * 100) if total_orders > 0 else 0

        summary_lines = [
            f"[bold]告警总数：[/bold] [red]{total_alerts}[/red] 个超限格子",
            f"[bold]幽灵医嘱：[/bold] [magenta]{total_ghost_orders}[/magenta] 条",
            f"[bold]总医嘱数：[/bold] [blue]{total_orders}[/blue] 条",
            f"[bold]幽灵率：[/bold] [yellow]{ghost_rate:.2f}%[/yellow]",
            f"[bold]涉及病区：[/bold] [cyan]{num_depts}[/cyan] 个",
        ]

        if cold_start:
            summary_lines.append("[bold yellow]⚠️ 冷启动模式（数据敏感度有限）[/bold yellow]")

        summary_text = Text("\n".join(summary_lines), style="white")
        panel = Panel(
            summary_text,
            title="[bold green]检测汇总[/bold green]",
            border_style="green",
            padding=(1, 2),
        )
        self.console.print(panel)

    def print_control_limits(self, p_bar: float, ucl: float, lcl: float) -> None:
        """打印控制限信息"""
        self.console.print("\n[bold]SPC 控制限：[/bold]")
        self.console.print(f"  p̄ (中心线) = [blue]{p_bar:.4f}[/blue]")
        self.console.print(f"  UCL (控制上限) = [red]{ucl:.4f}[/red]")
        self.console.print(f"  LCL (控制下限) = [green]{lcl:.4f}[/green]")
