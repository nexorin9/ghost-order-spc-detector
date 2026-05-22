"""
差异台账生成器：追溯核查清单
为每个可疑病区/医生生成「追溯核查清单」Markdown，
格式贴近中式医院内部督办清单风格。
"""
import os
from datetime import datetime

from jinja2 import Environment, FileSystemLoader, Template, select_autoescape


class AuditChecklistGenerator:
    """
    追溯核查清单生成器

    使用 Jinja2 模板渲染 Markdown 格式的核查清单，
    供医务科或医保办进行内部核查使用。
    """

    def __init__(self, template_path: str | None = None):
        """
        初始化生成器

        Args:
            template_path: 模板文件路径，默认使用 templates/audit_checklist.md.j2
        """
        if template_path is None:
            # 默认模板路径：项目根目录的 templates/audit_checklist.md.j2
            # 尝试从当前文件位置推算
            current_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(os.path.dirname(current_dir))
            template_path = os.path.join(project_root, "templates", "audit_checklist.md.j2")

        self.template_path = template_path
        self._env: Environment | None = None

        if os.path.exists(template_path):
            template_dir = os.path.dirname(template_path)
            self._env = Environment(
                loader=FileSystemLoader(template_dir),
                autoescape=select_autoescape(["html", "xml"])
            )

    def _get_template(self) -> Template:
        """获取 Jinja2 模板"""
        if self._env is not None:
            template_name = os.path.basename(self.template_path)
            return self._env.get_template(template_name)
        else:
            # 内联默认模板
            return Template(DEFAULT_TEMPLATE)

    def generate(
        self,
        dept: str,
        doctor: str,
        order_type: str,
        alert_summary: dict,
        orders: list,
        related_depts: list[str] | None = None,
        note: str | None = None,
        is_cold_start: bool = False,
    ) -> str:
        """
        生成追溯核查清单

        Args:
            dept: 病区/科室名称
            doctor: 关联医生
            order_type: 医嘱类型
            alert_summary: 告警汇总信息（含 p_bar, ucl, p_val, total_ghost_count, period_days）
            orders: TimelineEntry 列表（具体医嘱）
            related_depts: 关联责任科室列表
            note: 备注信息
            is_cold_start: 是否为冷启动模式

        Returns:
            Markdown 格式的核查清单字符串
        """
        template = self._get_template()

        # 计算异常描述
        p_val = alert_summary.get("p_val", 0)
        ucl = alert_summary.get("ucl", 0)
        p_bar = alert_summary.get("p_bar", 0)
        total_ghost_count = alert_summary.get("total_ghost_count", len(orders))

        if is_cold_start:
            alert_description = (
                f"本周期检测到 {total_ghost_count} 条幽灵医嘱（开立未执行且未取消）。"
                f"由于处于冷启动模式（历史基线不足），系统无法准确判断是否为统计异常，"
                f"建议人工核实这些医嘱的实际执行情况。"
            )
        elif p_val > ucl:
            alert_description = (
                f"本周期幽灵医嘱率为 {p_val * 100:.2f}%，超过控制上限 UCL={ucl * 100:.2f}%，"
                f"超出正常波动范围（基线 p̄={p_bar * 100:.2f}%），疑似存在系统性异常。"
            )
        else:
            alert_description = (
                f"本周期检测到 {total_ghost_count} 条幽灵医嘱，请核实具体情况。"
            )

        generate_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        context = {
            "dept": dept,
            "doctor": doctor,
            "order_type": order_type,
            "alert_description": alert_description,
            "orders": orders,
            "related_depts": related_depts or [dept],
            "note": note,
            "generate_time": generate_time,
            "is_cold_start": is_cold_start,
            # 额外的汇总信息
            "p_bar": alert_summary.get("p_bar"),
            "ucl": alert_summary.get("ucl"),
            "p_val": alert_summary.get("p_val"),
            "total_ghost_count": total_ghost_count,
            "period_days": alert_summary.get("period_days", 30),
        }

        return template.render(**context)

    def generate_to_file(
        self,
        output_path: str,
        dept: str,
        doctor: str,
        order_type: str,
        alert_summary: dict,
        orders: list,
        related_depts: list[str] | None = None,
        note: str | None = None,
        is_cold_start: bool = False,
    ) -> None:
        """
        直接生成文件

        Args:
            output_path: 输出文件路径
            dept: 病区/科室名称
            doctor: 关联医生
            order_type: 医嘱类型
            alert_summary: 告警汇总信息
            orders: TimelineEntry 列表
            related_depts: 关联责任科室列表
            note: 备注信息
            is_cold_start: 是否为冷启动模式
        """
        content = self.generate(
            dept=dept,
            doctor=doctor,
            order_type=order_type,
            alert_summary=alert_summary,
            orders=orders,
            related_depts=related_depts,
            note=note,
            is_cold_start=is_cold_start,
        )

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)


# 内联默认模板（当模板文件不存在时使用）
DEFAULT_TEMPLATE = """# {{ dept or "未知病区" }} 幽灵医嘱追溯核查清单

> 生成时间：{{ generate_time }}
{% if is_cold_start %}
> **注意**：当前处于冷启动模式，基线数据不足，检测结果仅供参考。
{% endif %}

---

## 一、异常概述

| 项目 | 内容 |
|------|------|
| 病区/科室 | {{ dept }} |
| 关联医生 | {{ doctor }} |
| 医嘱类型 | {{ order_type }} |
| 幽灵医嘱数 | {{ total_ghost_count }} |
| 检测周期 | {{ period_days }} 天 |
{% if p_bar is not none %}
| 基线幽灵率(p̄) | {{ "%.2f"|format(p_bar * 100) }}% |
| 控制上限(UCL) | {{ "%.2f"|format(ucl * 100) }}% |
| 当前幽灵率 | {{ "%.2f"|format(p_val * 100) }}% |
{% endif %}

---

## 二、异常描述

{{ alert_description }}

---

## 三、涉及订单清单

| 序号 | 医嘱号 | 患者ID | 开立时间 | 当前状态 |
|------|--------|--------|----------|----------|
{% for order in orders %}
| {{ loop.index }} | {{ order.order_no }} | {{ order.patient_id }} | {{ order.datetime.strftime("%Y-%m-%d %H:%M") if order.datetime else "未知" }} | {{ order.status }} |
{% endfor %}

---

## 四、建议核查步骤

1. **核对医嘱执行情况**：联系当班护士，确认上述医嘱是否已执行但未在系统中确认
2. **排查系统原因**：检查HIS系统接口是否存在故障导致执行记录未同步
3. **与开单医生确认**：确认是否存在实际操作后未完成确认流程的情况
4. **查看病区日志**：调取病区操作日志，还原医嘱执行全过程
5. **填写核查报告**：根据核查结果填写「异常医嘱核查反馈表」

---

## 五、关联责任科室

{% for dept_item in related_depts %}
- {{ dept_item }}
{% endfor %}

---

## 六、备注

{% if note %}
{{ note }}
{% else %}
无
{% endif %}

---

*本清单由 ghost-order-spc-detector 自动生成，仅供内部核查使用*
"""


if __name__ == "__main__":
    # 简单测试
    from datetime import datetime

    from src.ledger.ghost_ledger import TimelineEntry

    print("AuditChecklistGenerator 测试")

    # 创建测试数据
    orders = [
        TimelineEntry(
            datetime=datetime(2024, 1, 15, 10, 30),
            order_no="ORD0001",
            patient_id="P0001",
            doctor="DoctorA",
            dept="Dept001",
            order_type="长期",
            status="待执行",
        ),
        TimelineEntry(
            datetime=datetime(2024, 1, 16, 14, 20),
            order_no="ORD0002",
            patient_id="P0002",
            doctor="DoctorA",
            dept="Dept001",
            order_type="长期",
            status="待执行",
        ),
    ]

    alert_summary = {
        "p_bar": 0.10,
        "ucl": 0.20,
        "p_val": 0.25,
        "total_ghost_count": 2,
        "period_days": 30,
    }

    generator = AuditChecklistGenerator()
    result = generator.generate(
        dept="Dept001",
        doctor="DoctorA",
        order_type="长期",
        alert_summary=alert_summary,
        orders=orders,
        related_depts=["Dept001", "Dept002"],
        note="测试备注",
        is_cold_start=False,
    )

    print(result)
    print("\n测试通过" if "Dept001" in result else "测试失败")
