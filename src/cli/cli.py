"""
CLI 主入口：命令行接口
支持 load-data、detect、report、run 四个子命令
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import click
from rich.console import Console

# 确保 src 在路径中
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.adapters.his_model import CsvAdapter
from src.engine.multi_dim_engine import MultiDimSpCEngine
from src.ledger.ghost_ledger import GhostOrderLedger
from src.ledger.summary_report import SummaryReportGenerator
from src.ledger.trend_describer import TrendDescriber
from src.utils.baseline_store import BaselineStore
from src.utils.config_loader import ConfigLoader

console = Console()


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """
    幽灵医嘱 SPC 检测工具

    交叉比对 HIS 医嘱系统「开立」与「执行确认」记录，
    用统计过程控制（SPC）检测每个病区/医生/品规的异常医嘱。
    """
    pass


@cli.command("load-data")
@click.option("--config", "-c", required=True, type=click.Path(exists=True), help="HIS 配置文件路径")
@click.option("--input", "-i", required=True, type=click.Path(exists=True), help="输入数据文件（CSV）")
@click.option("--output", "-o", default=None, type=click.Path(), help="输出 JSON 文件路径")
def load_data(config: str, input: str, output: str | None):
    """
    加载 HIS 医嘱数据
    """
    console.print(f"[bold cyan]加载数据：[/bold cyan] {input}")
    try:
        # 加载配置
        loader = ConfigLoader()
        cfg = loader.load(config)

        # 加载医嘱数据
        adapter = CsvAdapter(cfg)
        orders = adapter.load_orders(file_path=input)
        console.print(f"[green]成功加载 {len(orders)} 条医嘱[/green]")

        # 输出到 JSON（可选）
        if output:
            data = [o.__dict__ for o in orders]
            with open(output, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2, default=str)
            console.print(f"[green]数据已保存到 {output}[/green]")

    except Exception as e:
        console.print(f"[bold red]错误：[/bold red] {e}")
        raise click.Abort() from e


@cli.command("detect")
@click.option("--config", "-c", required=True, type=click.Path(exists=True), help="HIS 配置文件路径")
@click.option("--input", "-i", required=True, type=click.Path(exists=True), help="输入数据文件（CSV）")
@click.option("--period", "-p", default=30, type=int, help="检测周期（天）")
@click.option("--cold-start", is_flag=True, default=False, help="冷启动模式（无历史基线）")
@click.option("--output", "-o", default=None, type=click.Path(), help="输出告警 JSON 文件路径")
def detect(config: str, input: str, period: int, cold_start: bool, output: str | None):
    """
    运行 SPC 幽灵医嘱检测
    """
    console.print(f"[bold cyan]运行检测：[/bold cyan] 周期={period}天, 冷启动={cold_start}")
    try:
        # 加载配置和数据
        loader = ConfigLoader()
        cfg = loader.load(config)
        adapter = CsvAdapter(cfg)
        orders = adapter.load_orders(file_path=input)

        console.print(f"[cyan]加载 {len(orders)} 条医嘱，开始 SPC 检测...[/cyan]")

        # 构建多维 SPC 引擎
        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)

        # 尝试加载历史基线（除非显式使用冷启动）
        baseline_store = BaselineStore("data/baseline.json")
        baseline_loaded = False
        if not cold_start:
            baseline_loaded = baseline_store.load_into_engine(engine)
            if baseline_loaded:
                console.print("[cyan]已加载历史基线[/cyan]")
            else:
                console.print("[yellow]未找到历史基线，将从当前数据计算基线[/yellow]")

        alerts = engine.detect(cold_start=cold_start or not baseline_loaded, use_existing_baseline=baseline_loaded)

        console.print(f"[green]检测完成：发现 {len(alerts)} 个超限格子[/green]")

        # 输出告警
        if output:
            alert_data = [
                {
                    "dept": a.dept,
                    "doctor": a.doctor,
                    "order_type": a.order_type,
                    "p_val": a.p_val,
                    "ucl": a.ucl,
                    "lcl": a.lcl,
                    "p_bar": a.p_bar,
                    "n_total": a.n_total,
                    "d_ghost": a.d_ghost,
                    "is_cold_start": a.is_cold_start,
                }
                for a in alerts
            ]
            with open(output, "w", encoding="utf-8") as f:
                json.dump(alert_data, f, ensure_ascii=False, indent=2)
            console.print(f"[green]告警已保存到 {output}[/green]")

        return alerts

    except Exception as e:
        console.print(f"[bold red]错误：[/bold red] {e}")
        raise click.Abort() from e


@cli.command("report")
@click.option("--alerts", "-a", required=True, type=click.Path(exists=True), help="告警 JSON 文件路径")
@click.option("--orders", "-o", required=True, type=click.Path(exists=True), help="医嘱 CSV 文件路径")
@click.option("--config", "-c", required=True, type=click.Path(exists=True), help="HIS 配置文件路径")
@click.option("--format", "-f", type=click.Choice(["rich", "json", "md", "html"]), default="rich", help="输出格式")
@click.option("--output", "-O", default=None, type=click.Path(), help="输出文件路径")
def report(alerts: str, orders: str, config: str, format: str, output: str | None):
    """
    生成检测报告
    """
    console.print(f"[bold cyan]生成报告：[/bold cyan] 格式={format}")
    try:
        # 加载配置和医嘱
        loader = ConfigLoader()
        cfg = loader.load(config)
        adapter = CsvAdapter(cfg)
        order_list = adapter.load_orders(file_path=orders)

        # 加载告警
        with open(alerts, encoding="utf-8") as f:
            alert_data = json.load(f)

        from src.engine.multi_dim_engine import AlertCell
        alerts = [
            AlertCell(
                dept=a["dept"],
                doctor=a["doctor"],
                order_type=a["order_type"],
                p_val=a["p_val"],
                ucl=a["ucl"],
                lcl=a["lcl"],
                p_bar=a["p_bar"],
                n_total=a["n_total"],
                d_ghost=a["d_ghost"],
                is_cold_start=a.get("is_cold_start", False),
            )
            for a in alert_data
        ]

        # 构建台账
        ledger = GhostOrderLedger()
        ledger.build_timeline(order_list, alerts)

        # 生成汇总报告
        reporter = SummaryReportGenerator(period_days=30)
        reporter.generate(alerts, ledger)

        # 输出
        if format == "json":
            json_str = reporter.to_json()
            if output:
                with open(output, "w", encoding="utf-8") as f:
                    f.write(json_str)
                console.print(f"[green]报告已保存到 {output}[/green]")
            else:
                console.print(json_str)
        elif format == "md":
            lines = [
                "# 幽灵医嘱检测报告",
                f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                "",
                "## 汇总信息",
                f"- 告警总数：{reporter.total_alerts}",
                f"- 涉及病区：{len(reporter.dept_ranking)}",
                "",
                "## 病区排名",
            ]
            for rank, (dept, count) in enumerate(reporter.dept_ranking, 1):
                lines.append(f"{rank}. {dept}：{count} 条幽灵医嘱")

            md_content = "\n".join(lines)
            if output:
                with open(output, "w", encoding="utf-8") as f:
                    f.write(md_content)
                console.print(f"[green]报告已保存到 {output}[/green]")
            else:
                console.print(md_content)
        elif format == "html":
            from src.ledger.html_exporter import HtmlExporter
            html_exporter = HtmlExporter()
            html_path = output or "data/report.html"
            html_exporter.export_html(
                alerts=alerts,
                ledger=ledger,
                output_path=html_path,
                period_days=30,
                cold_start=alerts[0].is_cold_start if alerts else False,
            )
            console.print(f"[green]HTML 报告已保存到 {html_path}[/green]")
        else:
            # rich 格式
            console.print(reporter.to_rich_panel())
            table = reporter.to_rich_table()
            console.print(table)

    except Exception as e:
        console.print(f"[bold red]错误：[/bold red] {e}")
        raise click.Abort() from e


@cli.command("run")
@click.option("--config", "-c", required=True, type=click.Path(exists=True), help="HIS 配置文件路径")
@click.option("--input", "-i", required=True, type=click.Path(exists=True), help="输入数据文件（CSV）")
@click.option("--format", "-f", type=click.Choice(["rich", "json", "md", "html"]), default="rich", help="输出格式")
@click.option("--output", "-O", default=None, type=click.Path(), help="输出文件路径")
@click.option("--cold-start", is_flag=True, default=False, help="冷启动模式")
@click.option("--serve", is_flag=True, default=False, help="启动 FastAPI 服务（不执行检测）")
def run(config: str, input: str, format: str, output: str | None, cold_start: bool, serve: bool):
    """
    一键运行全流程：加载数据 → SPC 检测 → 生成报告

    使用 --serve 可启动 FastAPI REST API 服务
    """
    if serve:
        console.print("[bold cyan]启动 FastAPI REST API 服务...[/bold cyan]")
        import uvicorn

        from src.api.main import app
        console.print("[green]API 服务已启动，访问 http://localhost:8000/docs 查看接口文档[/green]")
        uvicorn.run(app, host="0.0.0.0", port=8000)
        return

    console.print("[bold yellow]一键运行幽灵医嘱检测[/bold yellow]")
    try:
        # Step 1: 加载数据
        loader = ConfigLoader()
        cfg = loader.load(config)
        adapter = CsvAdapter(cfg)
        orders = adapter.load_orders(file_path=input)
        console.print(f"[cyan]已加载 {len(orders)} 条医嘱[/cyan]")

        # Step 2: SPC 检测
        engine = MultiDimSpCEngine()
        engine.build_matrix(orders)

        # 尝试加载历史基线（除非显式使用冷启动）
        baseline_store = BaselineStore("data/baseline.json")
        baseline_loaded = False
        if not cold_start:
            baseline_loaded = baseline_store.load_into_engine(engine)
            if baseline_loaded:
                console.print("[cyan]已加载历史基线[/cyan]")
            else:
                console.print("[yellow]未找到历史基线，将从当前数据计算基线[/yellow]")

        # 使用已有基线时跳过 fit()，直接 check
        alerts = engine.detect(cold_start=cold_start or not baseline_loaded, use_existing_baseline=baseline_loaded)
        console.print(f"[cyan]发现 {len(alerts)} 个超限格子[/cyan]")

        # Step 3: 保存基线（供下次使用）
        baseline_store.save(engine)
        console.print("[cyan]基线已保存[/cyan]")

        # Step 3: 构建台账
        ledger = GhostOrderLedger()
        ledger.build_timeline(orders, alerts)

        # Step 4: 生成汇总报告
        reporter = SummaryReportGenerator(period_days=30, cold_start=cold_start)
        reporter.generate(alerts, ledger)

        # Step 5: 计算当前幽灵率并生成趋势描述
        summary = engine.get_dept_summary()
        total_orders = sum(s["total"] for s in summary.values())
        total_ghosts = sum(s["ghosts"] for s in summary.values())
        current_rate = total_ghosts / total_orders if total_orders > 0 else 0.0

        # 尝试从 baseline 获取上次幽灵率（如果存在）
        previous_rate = None
        baseline_info = baseline_store.get_baseline_info()
        if baseline_info and not cold_start:
            # 从历史基线中推算上周期幽灵率（间接方式）
            # 注：baseline 只保存控制限，不保存原始幽灵率；
            # 此处简单取 0 表示无直接历史对比，仍能生成单周期描述
            previous_rate = None

        describer = TrendDescriber()
        trend_desc = describer.describe_trend(current_rate, previous_rate)
        reporter.set_trend(current_rate, previous_rate)

        # Step 6: 输出
        if format == "json":
            json_str = reporter.to_json()
            if output:
                with open(output, "w", encoding="utf-8") as f:
                    f.write(json_str)
                console.print(f"[green]报告已保存到 {output}[/green]")
            else:
                console.print(json_str)
        elif format == "md":
            lines = [
                "# 幽灵医嘱检测报告",
                f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                "",
                "## 汇总信息",
                f"- 告警总数：{reporter.total_alerts}",
                f"- 涉及病区：{len(reporter.dept_ranking)}",
                "",
                "## 病区排名",
            ]
            for rank, (dept, count) in enumerate(reporter.dept_ranking, 1):
                lines.append(f"{rank}. {dept}：{count} 条幽灵医嘱")

            md_content = "\n".join(lines)
            if output:
                with open(output, "w", encoding="utf-8") as f:
                    f.write(md_content)
                console.print(f"[green]报告已保存到 {output}[/green]")
            else:
                console.print(md_content)
        elif format == "html":
            from src.ledger.html_exporter import HtmlExporter
            html_exporter = HtmlExporter()
            html_path = output or "data/report.html"
            html_exporter.export_html(
                alerts=alerts,
                ledger=ledger,
                output_path=html_path,
                period_days=30,
                cold_start=cold_start or not baseline_loaded,
            )
            console.print(f"[green]HTML 报告已保存到 {html_path}[/green]")
        else:
            # rich 格式
            console.print("[bold green]=== 幽灵医嘱检测报告 ===[/bold green]")
            console.print(reporter.to_rich_panel())
            table = reporter.to_rich_table()
            console.print(table)

            # 显示 Top 告警
            if alerts:
                console.print("\n[bold red]Top 5 可疑格子：[/bold red]")
                for i, alert in enumerate(alerts[:5], 1):
                    rate = alert.d_ghost / alert.n_total if alert.n_total > 0 else 0
                    console.print(
                        f"  {i}. {alert.dept} / {alert.doctor} / {alert.order_type} "
                        f"幽灵率={rate*100:.1f}% ({alert.d_ghost}/{alert.n_total})"
                    )

    except Exception as e:
        console.print(f"[bold red]错误：[/bold red] {e}")
        raise click.Abort() from e


if __name__ == "__main__":
    cli()
