"""
CLI 报告导出：Markdown 格式
将检测结果导出为 Markdown 格式报告，供医务科存档或发送
"""
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from src.engine.multi_dim_engine import AlertCell
from src.ledger.ghost_ledger import GhostOrderLedger
from src.ledger.summary_report import SummaryReportGenerator


class MarkdownExporter:
    """
    Markdown 格式报告导出器

    生成结构化的 Markdown 报告，包含：
    - 超限概览表格
    - 病区详情
    - 时间线附录
    """

    def __init__(self, template_dir: str | None = None):
        """
        初始化 Markdown 导出器

        Args:
            template_dir: 模板目录路径，默认为 templates/
        """
        if template_dir is None:
            # 默认为项目根目录的 templates/
            template_dir = Path(__file__).parent.parent.parent / "templates"
        self.template_dir = Path(template_dir)
        self._env: Environment | None = None

    @property
    def env(self) -> Environment:
        """获取 Jinja2 环境（惰性初始化）"""
        if self._env is None:
            self._env = Environment(
                loader=FileSystemLoader(str(self.template_dir)),
                autoescape=False,
            )
        return self._env

    def export_report(
        self,
        alerts: list[AlertCell],
        ledger: GhostOrderLedger,
        summary: SummaryReportGenerator,
        output_path: str,
    ) -> None:
        """
        导出完整 Markdown 报告

        Args:
            alerts: 告警单元格列表
            ledger: 幽灵医嘱台账
            summary: 汇总报告生成器
            output_path: 输出文件路径
        """
        # 准备数据
        generate_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 超限概览表格数据
        alert_rows = []
        for i, alert in enumerate(alerts, 1):
            rate = alert.d_ghost / alert.n_total if alert.n_total > 0 else 0
            status = "超限" if rate > alert.ucl else ("边缘" if rate > alert.lcl else "正常")
            alert_rows.append({
                "rank": i,
                "dept": alert.dept,
                "doctor": alert.doctor,
                "order_type": alert.order_type,
                "ghost_rate": f"{rate * 100:.1f}%",
                "ghost_count": alert.d_ghost,
                "total_count": alert.n_total,
                "p_bar": f"{alert.p_bar:.3f}",
                "ucl": f"{alert.ucl:.3f}",
                "lcl": f"{alert.lcl:.3f}",
                "status": status,
            })

        # 病区排名数据
        dept_ranking = ledger.get_dept_ranking()

        # 时间线数据
        timeline_entries = ledger.to_dict_list()[:50]  # 最多50条

        # 尝试加载模板
        try:
            template = self.env.get_template("report.md.j2")
            content = template.render(
                generate_time=generate_time,
                total_alerts=summary.total_alerts,
                total_ghost_orders=summary.total_ghost_orders,
                total_orders=summary.total_orders,
                ghost_rate=summary.ghost_rate,
                num_depts=len(dept_ranking),
                alert_rows=alert_rows,
                dept_ranking=dept_ranking,
                timeline_entries=timeline_entries,
            )
        except FileNotFoundError:
            # 模板不存在时使用默认格式
            content = self._generate_default_format(
                generate_time=generate_time,
                alerts=alerts,
                ledger=ledger,
                summary=summary,
                alert_rows=alert_rows,
                dept_ranking=dept_ranking,
                timeline_entries=timeline_entries,
            )

        # 写入文件
        output_path_obj = Path(output_path)
        output_path_obj.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path_obj, "w", encoding="utf-8") as f:
            f.write(content)

    def _generate_default_format(
        self,
        generate_time: str,
        alerts: list[AlertCell],
        ledger: GhostOrderLedger,
        summary: SummaryReportGenerator,
        alert_rows: list,
        dept_ranking: list,
        timeline_entries: list,
    ) -> str:
        """生成默认 Markdown 格式（当模板不存在时使用）"""
        lines = [
            "# 幽灵医嘱检测报告",
            "",
            f"**生成时间**：{generate_time}",
            "",
            "---",
            "",
            "## 一、汇总信息",
            "",
            "| 项目 | 数值 |",
            "|------|------|",
            f"| 告警总数 | {summary.total_alerts} |",
            f"| 幽灵医嘱数 | {summary.total_ghost_orders} |",
            f"| 总医嘱数 | {summary.total_orders} |",
            f"| 幽灵率 | {summary.ghost_rate:.2f}% |",
            f"| 涉及病区 | {len(dept_ranking)} |",
            "",
            "---",
            "",
            "## 二、超限概览",
            "",
        ]

        if alert_rows:
            lines.extend([
                "| 排名 | 病区 | 医生 | 品规 | 幽灵率 | 幽灵/总数 | p̄ | UCL | LCL | 状态 |",
                "|------|------|------|------|--------|----------|-----|-----|-----|------|",
            ])
            for row in alert_rows:
                lines.append(
                    f"| {row['rank']} | {row['dept']} | {row['doctor']} | {row['order_type']} | "
                    f"{row['ghost_rate']} | {row['ghost_count']}/{row['total_count']} | "
                    f"{row['p_bar']} | {row['ucl']} | {row['lcl']} | {row['status']} |"
                )
        else:
            lines.append("*暂无超限告警*")

        lines.extend([
            "",
            "---",
            "",
            "## 三、病区排名",
            "",
        ])

        if dept_ranking:
            lines.extend([
                "| 排名 | 病区 | 幽灵医嘱数 |",
                "|------|------|------------|",
            ])
            for i, (dept, count) in enumerate(dept_ranking, 1):
                lines.append(f"| {i} | {dept} | {count} |")
        else:
            lines.append("*暂无数据*")

        lines.extend([
            "",
            "---",
            "",
            "## 四、时间线附录",
            "",
        ])

        if timeline_entries:
            lines.extend([
                "| 时间 | 医嘱号 | 患者ID | 医生 | 病区 | 品规 | 状态 |",
                "|------|--------|--------|------|------|------|------|",
            ])
            for entry in timeline_entries:
                dt = entry.get("datetime", "N/A")
                if dt and dt != "N/A":
                    # 格式化时间
                    try:
                        dt_str = datetime.fromisoformat(dt).strftime("%Y-%m-%d %H:%M")
                    except (ValueError, TypeError):
                        dt_str = str(dt)
                else:
                    dt_str = "N/A"
                lines.append(
                    f"| {dt_str} | {entry.get('order_no', 'N/A')} | "
                    f"{entry.get('patient_id', 'N/A')} | {entry.get('doctor', 'N/A')} | "
                    f"{entry.get('dept', 'N/A')} | {entry.get('order_type', 'N/A')} | "
                    f"{entry.get('status', 'N/A')} |"
                )
            if len(ledger) > 50:
                lines.append(f"\n*... 还有 {len(ledger) - 50} 条记录*")
        else:
            lines.append("*暂无时间线数据*")

        lines.extend([
            "",
            "---",
            "",
            "*本报告由 ghost-order-spc-detector 自动生成*",
        ])

        return "\n".join(lines)

    def export_checklist(
        self,
        dept: str,
        doctor: str,
        order_type: str,
        orders: list,
        output_path: str,
        **kwargs,
    ) -> None:
        """
        导出单个病区的追溯核查清单

        Args:
            dept: 病区名称
            doctor: 医生名称
            order_type: 医嘱类型
            orders: 医嘱列表
            output_path: 输出文件路径
            **kwargs: 其他参数（alert_description, p_bar, ucl, p_val 等）
        """
        try:
            template = self.env.get_template("audit_checklist.md.j2")
            content = template.render(
                dept=dept,
                doctor=doctor,
                order_type=order_type,
                orders=orders,
                generate_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                **kwargs,
            )
        except FileNotFoundError:
            # 模板不存在时使用默认格式
            content = self._generate_checklist_default(
                dept=dept,
                doctor=doctor,
                order_type=order_type,
                orders=orders,
                **kwargs,
            )

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)

    def _generate_checklist_default(
        self,
        dept: str,
        doctor: str,
        order_type: str,
        orders: list,
        **kwargs,
    ) -> str:
        """生成默认核查清单格式"""
        lines = [
            f"# {dept} 幽灵医嘱追溯核查清单",
            "",
            f"**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "---",
            "",
            "## 一、基本信息",
            "",
            "| 项目 | 内容 |",
            "|------|------|",
            f"| 病区 | {dept} |",
            f"| 医生 | {doctor} |",
            f"| 品规 | {order_type} |",
        ]

        p_bar = kwargs.get("p_bar")
        ucl = kwargs.get("ucl")
        p_val = kwargs.get("p_val")
        if p_bar is not None:
            lines.extend([
                f"| 基线幽灵率(p̄) | {p_bar * 100:.2f}% |",
                f"| 控制上限(UCL) | {ucl * 100:.2f}% |" if ucl is not None else "",
                f"| 当前幽灵率 | {p_val * 100:.2f}% |" if p_val is not None else "",
            ])

        lines.extend([
            "",
            "---",
            "",
            "## 二、涉及订单",
            "",
            "| 医嘱号 | 患者ID | 开立时间 | 状态 |",
            "|--------|--------|----------|------|",
        ])

        for order in orders:
            create_time = getattr(order, 'create_time', None)
            if create_time:
                time_str = create_time.strftime("%Y-%m-%d %H:%M") if hasattr(create_time, 'strftime') else str(create_time)
            else:
                time_str = "未知"
            lines.append(
                f"| {getattr(order, 'order_no', 'N/A')} | "
                f"{getattr(order, 'patient_id', 'N/A')} | "
                f"{time_str} | "
                f"{getattr(order, 'status', '待执行')} |"
            )

        lines.extend([
            "",
            "---",
            "",
            "*本清单由 ghost-order-spc-detector 自动生成*",
        ])

        return "\n".join(lines)


if __name__ == "__main__":
    # 简单测试
    from src.engine.multi_dim_engine import AlertCell
    from src.ledger.summary_report import SummaryReportGenerator

    print("MarkdownExporter 测试")

    # 创建测试告警
    alerts = [
        AlertCell(
            dept="内科",
            doctor="张医生",
            order_type="长期",
            p_val=0.25,
            ucl=0.20,
            lcl=0.01,
            p_bar=0.10,
            n_total=20,
            d_ghost=5,
            is_cold_start=False,
        ),
    ]

    # 创建测试台账
    from datetime import datetime

    ledger = GhostOrderLedger()
    # 模拟几条幽灵医嘱
    from src.adapters.his_model import Order

    test_orders = [
        Order(
            order_no=f"ORD{i:04d}",
            patient_id=f"P{i:04d}",
            doctor="张医生",
            dept="内科",
            order_type="长期",
            create_time=datetime(2024, 1, i + 1),
            execute_time=None,
            cancel_time=None,
        )
        for i in range(5)
    ]

    ledger.build_timeline(test_orders, alerts)

    # 创建汇总报告
    summary = SummaryReportGenerator(period_days=30)
    summary.total_alerts = 1
    summary.total_ghost_orders = 5
    summary.total_orders = 20
    summary.ghost_rate = 25.0

    # 导出测试
    exporter = MarkdownExporter()
    output_path = "/tmp/test_report.md"
    exporter.export_report(alerts, ledger, summary, output_path)

    print(f"报告已导出到 {output_path}")
    print("测试通过" if Path(output_path).exists() else "测试失败")
