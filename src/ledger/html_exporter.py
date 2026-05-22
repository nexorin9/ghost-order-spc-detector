"""
差异台账生成器：HTML 可视化导出
生成单文件 HTML 报表（含 Chart.js 折线图），可浏览器直接打开
"""
from datetime import datetime
from typing import Any


class HtmlExporter:
    """
    HTML 报表导出器

    生成单文件 HTML 报表，含 Chart.js 折线图展示超限趋势、
    表格展示幽灵医嘱清单，可浏览器直接打开。
    """

    def __init__(self):
        self._template = None

    def export_html(
        self,
        alerts: list,
        ledger: Any,
        output_path: str,
        generate_time: str | None = None,
        period_days: int = 30,
        cold_start: bool = False,
    ) -> None:
        """
        导出 HTML 报表

        Args:
            alerts: AlertCell 列表
            ledger: GhostOrderLedger 实例
            output_path: 输出 HTML 文件路径
            generate_time: 报告生成时间（可选，默认当前时间）
            period_days: 检测周期天数
            cold_start: 是否冷启动
        """
        if generate_time is None:
            generate_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 准备数据
        alert_rows = self._prepare_alert_rows(alerts)
        dept_ranking = ledger.get_dept_ranking() if ledger else []
        timeline_entries = ledger.to_dict_list() if ledger else []
        total_ghost = len(timeline_entries)

        # 生成 HTML
        html_content = self._generate_html(
            alert_rows=alert_rows,
            dept_ranking=dept_ranking,
            timeline_entries=timeline_entries,
            generate_time=generate_time,
            period_days=period_days,
            cold_start=cold_start,
            total_ghost=total_ghost,
        )

        # 写入文件
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

    def _prepare_alert_rows(self, alerts: list) -> list[dict]:
        """准备告警行数据"""
        rows = []
        for rank, alert in enumerate(alerts[:20], start=1):  # 最多20条
            ghost_rate = (alert.d_ghost / alert.n_total * 100) if alert.n_total > 0 else 0
            status = "🔴 超限" if alert.p_val > alert.ucl else "🟡 边缘"
            rows.append({
                "rank": rank,
                "dept": alert.dept,
                "doctor": alert.doctor,
                "order_type": alert.order_type,
                "ghost_rate": f"{ghost_rate:.1f}%",
                "ghost_count": alert.d_ghost,
                "total_count": alert.n_total,
                "p_bar": f"{alert.p_bar:.3f}",
                "ucl": f"{alert.ucl:.3f}",
                "lcl": f"{alert.lcl:.3f}",
                "status": status,
            })
        return rows

    def _generate_html(
        self,
        alert_rows: list[dict],
        dept_ranking: list[tuple[str, int]],
        timeline_entries: list[dict],
        generate_time: str,
        period_days: int,
        cold_start: bool,
        total_ghost: int,
    ) -> str:
        """生成完整 HTML 内容"""

        # 构建告警表格 HTML
        alert_table_html = self._build_alert_table(alert_rows)

        # 构建病区排名图表数据
        dept_labels = [d[0] for d in dept_ranking[:10]]
        dept_values = [d[1] for d in dept_ranking[:10]]

        # 构建时间线表格 HTML（限制50条）
        timeline_html = self._build_timeline_table(timeline_entries[:50], total_ghost)

        mode_str = "（冷启动模式，数据敏感度有限）" if cold_start else ""

        return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>幽灵医嘱检测报告</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; background: #f5f7fa; color: #333; line-height: 1.6; }}
        .container {{ max-width: 1200px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 12px; margin-bottom: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }}
        .header h1 {{ font-size: 28px; margin-bottom: 10px; }}
        .header .meta {{ opacity: 0.9; font-size: 14px; }}
        .card {{ background: white; border-radius: 12px; padding: 24px; margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.05); }}
        .card h2 {{ font-size: 18px; color: #667eea; margin-bottom: 16px; border-bottom: 2px solid #667eea; padding-bottom: 8px; }}
        .summary-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; }}
        .summary-item {{ background: #f8f9fc; padding: 16px; border-radius: 8px; text-align: center; }}
        .summary-item .value {{ font-size: 32px; font-weight: bold; color: #667eea; }}
        .summary-item .label {{ color: #666; font-size: 14px; margin-top: 4px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
        th {{ background: #667eea; color: white; padding: 12px 8px; text-align: left; font-size: 14px; }}
        td {{ padding: 10px 8px; border-bottom: 1px solid #eee; font-size: 14px; }}
        tr:hover {{ background: #f8f9fc; }}
        .status-red {{ color: #e74c3c; font-weight: bold; }}
        .status-yellow {{ color: #f39c12; font-weight: bold; }}
        .chart-container {{ position: relative; height: 300px; margin: 20px 0; }}
        .footer {{ text-align: center; color: #999; font-size: 12px; margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; }}
        .badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; background: #667eea; color: white; }}
        .cold-start-badge {{ background: #f39c12; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>👻 幽灵医嘱检测报告</h1>
            <div class="meta">
                <span>检测周期：{period_days} 天 {mode_str}</span> |
                <span>生成时间：{generate_time}</span>
            </div>
        </div>

        <div class="summary-grid">
            <div class="summary-item">
                <div class="value">{len(alert_rows)}</div>
                <div class="label">超限告警数</div>
            </div>
            <div class="summary-item">
                <div class="value">{total_ghost}</div>
                <div class="label">幽灵医嘱数</div>
            </div>
            <div class="summary-item">
                <div class="value">{len(dept_ranking)}</div>
                <div class="label">涉及病区</div>
            </div>
            <div class="summary-item">
                <div class="value">{dept_ranking[0][1] if dept_ranking else 0}</div>
                <div class="label">最高病区幽灵数</div>
            </div>
        </div>

        <div class="card">
            <h2>📊 病区幽灵医嘱排名 TOP 10</h2>
            <div class="chart-container">
                <canvas id="deptChart"></canvas>
            </div>
        </div>

        <div class="card">
            <h2>🚨 超限告警详情</h2>
            {alert_table_html if alert_rows else '<p style="color:#666;text-align:center;padding:20px;">暂无超限告警</p>'}
        </div>

        <div class="card">
            <h2>📋 幽灵医嘱时间线（最新50条）</h2>
            {timeline_html}
        </div>

        <div class="footer">
            本报告由 ghost-order-spc-detector 自动生成
        </div>
    </div>

    <script>
        // 病区排名图表
        const deptCtx = document.getElementById('deptChart').getContext('2d');
        new Chart(deptCtx, {{
            type: 'bar',
            data: {{
                labels: {dept_labels},
                datasets: [{{
                    label: '幽灵医嘱数',
                    data: {dept_values},
                    backgroundColor: 'rgba(102, 126, 234, 0.8)',
                    borderColor: 'rgba(102, 126, 234, 1)',
                    borderWidth: 1,
                    borderRadius: 4,
                }}]
            }},
            options: {{
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{
                    legend: {{ display: false }},
                    tooltip: {{
                        callbacks: {{
                            label: function(context) {{
                                return context.raw + ' 条幽灵医嘱';
                            }}
                        }}
                    }}
                }},
                scales: {{
                    x: {{
                        beginAtZero: true,
                        grid: {{ color: '#f0f0f0' }}
                    }},
                    y: {{
                        grid: {{ display: false }}
                    }}
                }}
            }}
        }});
    </script>
</body>
</html>'''

    def _build_alert_table(self, alert_rows: list[dict]) -> str:
        """构建告警表格 HTML"""
        if not alert_rows:
            return '<p style="color:#666;text-align:center;padding:20px;">暂无数据</p>'

        rows_html = ""
        for row in alert_rows:
            status_class = "status-red" if "🔴" in row["status"] else "status-yellow"
            rows_html += f'''<tr>
                <td>{row["rank"]}</td>
                <td>{row["dept"]}</td>
                <td>{row["doctor"]}</td>
                <td>{row["order_type"]}</td>
                <td style="text-align:center;">{row["ghost_rate"]}</td>
                <td style="text-align:center;">{row["ghost_count"]}/{row["total_count"]}</td>
                <td style="text-align:center;">{row["p_bar"]}</td>
                <td style="text-align:center;">{row["ucl"]}</td>
                <td style="text-align:center;">{row["lcl"]}</td>
                <td class="{status_class}">{row["status"]}</td>
            </tr>'''

        return f'''<table>
            <thead>
                <tr>
                    <th>排名</th>
                    <th>病区</th>
                    <th>医生</th>
                    <th>品规</th>
                    <th>幽灵率</th>
                    <th>幽灵/总数</th>
                    <th>p̄</th>
                    <th>UCL</th>
                    <th>LCL</th>
                    <th>状态</th>
                </tr>
            </thead>
            <tbody>{rows_html}</tbody>
        </table>'''

    def _build_timeline_table(self, entries: list[dict], total: int) -> str:
        """构建时间线表格 HTML"""
        if not entries:
            return '<p style="color:#666;text-align:center;padding:20px;">暂无数据</p>'

        rows_html = ""
        for entry in entries:
            dt = entry.get("datetime", "")
            if dt:
                try:
                    dt = datetime.fromisoformat(dt.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M")
                except:
                    pass
            rows_html += f'''<tr>
                <td style="white-space:nowrap;">{dt}</td>
                <td>{entry.get("order_no", "")}</td>
                <td>{entry.get("patient_id", "")}</td>
                <td>{entry.get("doctor", "")}</td>
                <td>{entry.get("dept", "")}</td>
                <td>{entry.get("order_type", "")}</td>
                <td><span class="badge">待执行</span></td>
            </tr>'''

        more_note = f'<p style="color:#999;font-size:12px;margin-top:10px;">... 还有 {total - len(entries)} 条记录</p>' if total > len(entries) else ''

        return f'''<table>
            <thead>
                <tr>
                    <th>时间</th>
                    <th>医嘱号</th>
                    <th>患者ID</th>
                    <th>医生</th>
                    <th>病区</th>
                    <th>品规</th>
                    <th>状态</th>
                </tr>
            </thead>
            <tbody>{rows_html}</tbody>
        </table>{more_note}'''


if __name__ == "__main__":
    # 简单测试
    print("HtmlExporter 测试")

    exporter = HtmlExporter()

    # 创建临时测试数据
    class MockLedger:
        def get_dept_ranking(self):
            return [("内科", 12), ("外科", 8), ("儿科", 5), ("妇产科", 3)]

        def to_dict_list(self):
            from datetime import datetime, timedelta
            entries = []
            base = datetime.now() - timedelta(hours=48)
            for i in range(55):
                entries.append({
                    "datetime": (base + timedelta(hours=i)).isoformat(),
                    "order_no": f"ORD{i:04d}",
                    "patient_id": f"P{i:04d}",
                    "doctor": f"Doctor{i % 3}",
                    "dept": ["内科", "外科", "儿科"][i % 3],
                    "order_type": "长期",
                    "status": "待执行",
                })
            return entries

    # 创建测试告警
    from src.engine.multi_dim_engine import AlertCell

    alerts = [
        AlertCell(
            dept="内科", doctor="DoctorA", order_type="长期",
            p_val=0.28, ucl=0.20, lcl=0.01, p_bar=0.10,
            n_total=10, d_ghost=3, is_cold_start=False,
        ),
        AlertCell(
            dept="外科", doctor="DoctorB", order_type="长期",
            p_val=0.22, ucl=0.20, lcl=0.01, p_bar=0.10,
            n_total=10, d_ghost=2, is_cold_start=False,
        ),
    ]

    ledger = MockLedger()

    # 导出 HTML
    output_path = "data/test_report.html"
    exporter.export_html(
        alerts=alerts,
        ledger=ledger,
        output_path=output_path,
        period_days=30,
        cold_start=False,
    )

    print(f"HTML 报告已生成：{output_path}")
    print("测试通过")
