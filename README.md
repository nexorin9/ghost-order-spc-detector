# 医嘱闭环「幽灵检测」工具

交叉比对 HIS 医嘱系统「开立」与「执行确认」记录，用统计过程控制（SPC）检测每个病区/医生/品规的「开立未执行且未取消」异常医嘱，输出「幽灵医嘱时间线」+「可疑病区清单」，供医务科核查。

## 核心功能

- **SPC P-Chart 检测**：基于统计过程控制算法识别异常医嘱率
- **多维度分析**：按病区、医生、药品/检验项目三个维度独立检测
- **差异台账生成**：输出幽灵医嘱时间线与追溯核查清单
- **多种输出格式**：支持 Rich CLI 彩色输出、JSON、Markdown、HTML 格式报告

## 技术栈

- Python 3.11+
- Pandas（数据处理）
- Rich（CLI 彩色输出）
- Click（命令行框架）
- Jinja2（模板渲染）
- PyYAML（配置管理）

## 项目结构

```
ghost-order-spc-detector/
├── src/
│   ├── adapters/      # 数据适配层（CSV/SQLite/His厂商适配）
│   ├── engine/        # SPC 检测引擎（P-Chart、多维检测矩阵）
│   ├── ledger/        # 差异台账生成器
│   ├── cli/           # 命令行接口
│   └── utils/         # 工具函数
├── data/              # 配置与示例数据
├── templates/         # 报告模板
├── tests/             # 测试用例
└── README.md
```

## 快速开始（5 步上手）

```bash
# 第 1 步：安装依赖
pip install -r requirements.txt

# 第 2 步：准备 HIS 数据（参考 data/his_config.yaml 字段映射）
# 确保 CSV 包含必要字段：order_no, patient_id, doctor, dept, order_type, create_time, execute_time, cancel_time

# 第 3 步：配置字段映射（如需适配不同 HIS 厂商）
# 编辑 data/his_config.yaml，按实际列名修改 field_mapping

# 第 4 步：运行完整检测流程
python -m src.cli run --config data/his_config.yaml --input data/example_orders.csv --format rich

# 第 5 步：查看报告
# - CLI 彩色输出直接显示在终端
# - JSON 报告：python -m src.cli report --format json --output data/report.json
# - Markdown 报告：python -m src.cli report --format md --output data/report.md
# - HTML 报告：python -m src.cli report --format html --output data/report.html
```

### Docker 部署

```bash
# 构建镜像
docker build -t ghost-order-spc .

# 运行 CLI
docker run ghost-order-spc --help

# 运行完整流程
docker run -v $(pwd)/data:/app/data ghost-order-spc run --config data/his_config.yaml --input data/example_orders.csv --format rich
```

## 输出说明

### Rich CLI 彩色输出

终端直接显示带颜色的告警表格：
- 红色：超出控制上限（UCL），幽灵医嘱率异常偏高
- 黄色：接近控制限，敏感提醒
- 幽灵医嘱时间线以 Panel 形式展示

### JSON 格式

```json
{
  "summary": { "total_alerts": 5, "total_ghost_orders": 23 },
  "dept_ranking": [...],
  "alerts": [...]
}
```

### Markdown 格式

适合存档或发送邮件，含超限概览表格 + 病区详情 + 时间线附录。

### HTML 格式

单文件报表，可浏览器直接打开，含 Chart.js 交互图表。

### 超限告警表格

| 病区 | 医生 | 品规 | 幽灵医嘱率 | P值 | 控制上限 |
|------|------|------|-----------|-----|---------|

### 幽灵医嘱时间线

列出每个可疑格子的具体异常订单，包含：
- 患者ID
- 医嘱号
- 开立时间
- 当前状态

## 使用场景

- **医务科核查**：定期检测异常医嘱，生成追溯清单
- **信息科运维**：监控 HIS 医嘱闭环情况
- **医保办对账**：辅助核查开立未执行的医嘱

## 冷启动说明

首次运行无历史基线时，系统会自动使用首期数据计算基线，并在报告中标注「冷启动，数据敏感度有限」。

## 数据准备

1. 配置 HIS 数据适配（参考 `data/his_config.yaml`）
2. 准备医嘱数据 CSV 文件（需包含必要字段）

## FAQ

**Q: 首次运行提示"冷启动"是什么意思？**
A: SPC 算法需要历史基线来计算控制限。首次运行无 baseline.json 时，系统自动用首期数据计算基线，敏感性有限。后续运行会自动加载保存的基线。

**Q: 如何适配东软/卫宁/创业 HIS？**
A: 编辑 `data/his_config.yaml`，修改 `field_mapping` 部分，将标准字段名映射到实际列名。具体参考文件内的注释说明。

**Q: 幽灵医嘱率怎么算？**
A: 幽灵医嘱率 = 某病区/医生/品规的「开立未执行且未取消」医嘱数 / 该维度总开立数。SPC P-Chart 基于此比率计算控制限。

**Q: 输出的核查清单如何使用？**
A: 清单为 Markdown 格式，可直接发给医务科或信息科作为督办依据。建议结合 HIS 系统中的实际执行记录进行人工复核。

**Q: 支持批量检测多个 CSV 文件吗？**
A: 当前版本支持单次检测。如需批量处理，可将多个 CSV 合并后运行，或多次调用 CLI。

**Q: 输出的告警是否需要人工复核？**
A: 需要。SPC 是统计工具，告警表示「该维度幽灵医嘱率较历史基线异常偏高」，但具体原因（系统故障、科室工作流变化等）需人工确认。

**Q: 如何查看所有可用命令？**
A: 运行 `python -m src.cli --help`，或 `python -m src.cli run --help` 查看子命令详情。

## 测试数据说明

项目内置边缘场景测试数据，位于 `tests/edge_cases/` 目录：

| 文件 | 场景说明 |
|------|---------|
| `empty_orders.csv` | 空数据（无任何医嘱） |
| `all_ghosts.csv` | 全部为幽灵医嘱（长期医嘱全部未执行未取消） |
| `all_normal.csv` | 全部为正常医嘱（无幽灵医嘱） |
| `only_temporary.csv` | 仅有临时医嘱（无长期医嘱） |
| `single_point.csv` | 单一数据点（SPC 需要至少2个数据点） |

运行边缘测试：
```bash
python -m pytest tests/test_edge_cases.py -v
```

## 许可

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |