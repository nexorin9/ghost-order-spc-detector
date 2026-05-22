# Ghost Order SPC Detector

Cross-references "Order Creation" and "Execution Confirmation" records from the HIS (Hospital Information System) order module, using Statistical Process Control (SPC) to detect anomalous "ordered but never executed (and not cancelled)" orders per ward/doctor/product. Outputs a "Ghost Order Timeline" and a "Suspicious Ward List" for the medical affairs department to investigate.

## Core Features

- **SPC P-Chart Detection**: Identifies anomalous order rates using statistical process control algorithms
- **Multi-Dimensional Analysis**: Independent detection across three dimensions — ward, doctor, and drug/test item
- **Difference Ledger Generation**: Outputs ghost order timelines with traceable investigation checklists
- **Multiple Output Formats**: Rich CLI color output, JSON, Markdown, and HTML report formats

## Tech Stack

- Python 3.11+
- Pandas (data processing)
- Rich (CLI color output)
- Click (command-line framework)
- Jinja2 (template rendering)
- PyYAML (configuration management)

## Project Structure

```
ghost-order-spc-detector/
├── src/
│   ├── adapters/      # Data adapters (CSV/SQLite/HIS vendor adapters)
│   ├── engine/        # SPC detection engine (P-Chart, multi-dimensional detection matrix)
│   ├── ledger/        # Difference ledger generator
│   ├── cli/           # Command-line interface
│   └── utils/         # Utility functions
├── data/              # Configuration and sample data
├── templates/         # Report templates
├── tests/             # Test cases
└── README.md
```

## Quick Start (5 Steps)

```bash
# Step 1: Install dependencies
pip install -r requirements.txt

# Step 2: Prepare HIS data (see data/his_config.yaml for field mapping)
# Ensure CSV contains required fields: order_no, patient_id, doctor, dept, order_type, create_time, execute_time, cancel_time

# Step 3: Configure field mapping (if adapting to a different HIS vendor)
# Edit data/his_config.yaml and modify field_mapping to match actual column names

# Step 4: Run the full detection workflow
python -m src.cli run --config data/his_config.yaml --input data/example_orders.csv --format rich

# Step 5: View reports
# - Rich CLI color output is displayed directly in the terminal
# - JSON report: python -m src.cli report --format json --output data/report.json
# - Markdown report: python -m src.cli report --format md --output data/report.md
# - HTML report: python -m src.cli report --format html --output data/report.html
```

### Docker Deployment

```bash
# Build image
docker build -t ghost-order-spc .

# Run CLI
docker run ghost-order-spc --help

# Run full workflow
docker run -v $(pwd)/data:/app/data ghost-order-spc run --config data/his_config.yaml --input data/example_orders.csv --format rich
```

## Output Description

### Rich CLI Color Output

Terminal displays color-coded alert tables:
- Red: Exceeds control limit (UCL), ghost order rate abnormally high
- Yellow: Near control limit, sensitivity reminder
- Ghost order timeline displayed as a Panel

### JSON Format

```json
{
  "summary": { "total_alerts": 5, "total_ghost_orders": 23 },
  "dept_ranking": [...],
  "alerts": [...]
}
```

### Markdown Format

Suitable for archiving or emailing, includes out-of-limit overview table + ward details + timeline appendix.

### HTML Format

Single-file report, openable directly in a browser, includes Chart.js interactive charts.

### Out-of-Limit Alert Table

| Ward | Doctor | Product | Ghost Order Rate | P-Value | Control Limit |
|------|--------|---------|------------------|---------|--------------|

### Ghost Order Timeline

Lists specific anomalous orders for each suspicious cell, including:
- Patient ID
- Order Number
- Creation Time
- Current Status

## Use Cases

- **Medical Affairs Investigation**: Regularly detect anomalous orders and generate traceable checklists
- **IT/Ops Monitoring**: Monitor HIS order closed-loop status
- **Medical Insurance Reconciliation**: Assist in investigating ordered-but-never-executed orders

## Cold Start Note

On first run with no historical baseline, the system automatically uses the first batch of data to calculate the baseline and marks the report as "Cold Start — data sensitivity is limited."

## Data Preparation

1. Configure HIS data adapter (see `data/his_config.yaml`)
2. Prepare order data CSV file (must include required fields)

## FAQ

**Q: What does "Cold Start" mean on first run?**
A: The SPC algorithm requires a historical baseline to calculate control limits. On first run without baseline.json, the system automatically computes a baseline from the first batch of data, which has limited sensitivity. Subsequent runs will automatically load the saved baseline.

**Q: How do I adapt to Neusoft/Winning/Chuangye HIS systems?**
A: Edit `data/his_config.yaml`, modify the `field_mapping` section to map standard field names to your actual column names. See the comments inside the file for details.

**Q: How is the ghost order rate calculated?**
A: Ghost Order Rate = number of "ordered but not executed and not cancelled" orders for a given ward/doctor/product, divided by the total orders for that dimension. The SPC P-Chart calculates control limits based on this ratio.

**Q: How do I use the output investigation checklist?**
A: The checklist is in Markdown format and can be sent directly to the medical affairs or IT department as a supervisory reference. It is recommended to cross-reference with actual execution records in the HIS for manual review.

**Q: Does it support batch detection of multiple CSV files?**
A: The current version supports single detection per run. For batch processing, you can merge multiple CSVs and run once, or call the CLI multiple times.

**Q: Do the output alerts require manual review?**
A: Yes. SPC is a statistical tool; an alert indicates "ghost order rate for this dimension is abnormally high relative to the historical baseline," but the specific cause (system failure, departmental workflow changes, etc.) requires manual confirmation.

**Q: How do I view all available commands?**
A: Run `python -m src.cli --help`, or `python -m src.cli run --help` for subcommand details.

## Test Data Description

The project includes edge case test data in the `tests/edge_cases/` directory:

| File | Scenario |
|------|---------|
| `empty_orders.csv` | Empty data (no orders) |
| `all_ghosts.csv` | All ghost orders (all long-term orders unexecuted and uncancelled) |
| `all_normal.csv` | All normal orders (no ghost orders) |
| `only_temporary.csv` | Temporary orders only (no long-term orders) |
| `single_point.csv` | Single data point (SPC requires at least 2 data points) |

Run edge case tests:
```bash
python -m pytest tests/test_edge_cases.py -v
```

## License

MIT License

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
