# Infection SPC Monitor Dashboard

Use Statistical Process Control (SPC) X-bar/S control charts to monitor hospital infection indicators (UTI/CLABSI/VAP incidence rates) at the department level via time series analysis, detecting statistical shifts rather than simple threshold alerts, to proactively identify outbreak trends.

## Project Overview

This tool is designed for Hospital Infection Management Department, Information Technology Department, and Quality Control Office to help quickly identify infection indicator anomalies:

- **SPC Engine**: X-bar control chart based on moving range, supporting UCL/LCL detection and Western Electric rules
- **Multi-Department Comparison**: Heatmap view for quick identification of high-risk department + infection type combinations
- **Synthetic Data Generation**: Built-in simulator supporting injection of drift/outbreak scenarios for drills
- **HTML Visualization Dashboard**: Interactive Plotly charts with PPT export or print support
- **CLI Tool**: One command to complete data generation → analysis → report export

## Tech Stack

- Python 3.9+
- numpy / scipy: SPC statistical calculations
- plotly: Interactive HTML visualization
- matplotlib: Alternative static charts
- pyyaml: Configuration file management
- pytest: Testing framework

## Quick Start

### Installation

```bash
pip install -r requirements.txt
```

### Generate Sample Data

```bash
python -m src.cli generate-data --months 12 --inject-outbreak ICU:10:2
```

### Run SPC Analysis

```bash
python -m src.cli analyze --input data/sample_metrics.csv
```

### Export HTML Report

```bash
python -m src.cli export-viz --input data/sample_metrics.csv --output-dir output/
```

### Start Local Server

```bash
python -m src.cli serve --data-dir data/
```

## Core Modules

| Module | Description |
|--------|-------------|
| `src/data_models.py` | Data models: InfectionMetric, MetricType enum |
| `src/data_generator.py` | Synthetic data generator with drift/outbreak injection |
| `src/spc_engine.py` | SPC X-bar control chart engine + Western Electric rules |
| `src/multi_analysis.py` | Multi-department multi-indicator aggregated analysis |
| `src/alerts.py` | Alert levels and type definitions |
| `src/config.py` | SPC parameter configuration (YAML) |
| `src/visualizations.py` | Plotly HTML visualization |
| `src/exporters.py` | CSV/JSON export |
| `src/cli.py` | CLI main entry (generate-data/analyze/export-viz/serve) |

## Directory Structure

```
infection-spc-monitor/
├── src/               # Source code
├── data/              # Sample data
├── tests/             # Tests
├── scripts/           # Helper scripts
├── README.md
├── requirements.txt
├── pyproject.toml
└── buymeacoffee.png
```

## Usage Examples

### Complete Workflow

The following demonstrates the full workflow from data generation to report export:

**1. Install Dependencies**

```bash
pip install -r requirements.txt
```

**2. Generate Sample Data (with outbreak scenario)**

```bash
python -m src.cli generate-data --months 12 --inject-outbreak ICU:10:2
```

Parameter description:
- `--months 12`: Generate 12 months of data
- `--inject-outbreak ICU:10:2`: Inject VAP outbreak in ICU department for October-November (incidence rate ×3)

The format for injecting outbreaks is `department:start_month:duration_months[:multiplier[:infection_type]]`. The format for drift injection is `department:percentage[:infection_type]`.

**3. Run SPC Analysis**

```bash
python -m src.cli analyze --input data/sample_metrics.csv
```

Parameter description:
- `--input`: Specify input CSV file
- `--department` (optional): Only analyze specified department
- `--metric-type` (optional): Only analyze specified infection type (UTI/CLABSI/VAP)
- `--output-report` (optional): Save text report to file
- `--output-alerts` (optional): Export alerts CSV

**4. Export HTML Visualization Report**

```bash
python -m src.cli export-viz --input data/sample_metrics.csv --output-dir output/
```

Generated HTML file contains:
- Home dashboard (risk matrix + alert list)
- Department control chart details
- Risk trend charts

**5. Start Local Server (with dynamic refresh support)**

```bash
python -m src.cli serve --data-dir data/ --auto-reload
```

Parameter description:
- `--port`: HTTP port (default 8080)
- `--data-dir`: Data directory (default data/)
- `--output-dir`: HTML output directory (default output/)
- `--auto-reload`: Auto-regenerate reports when data files change

After starting, visit http://localhost:8080 to view the monitoring dashboard.

## Use Cases

- Infection Control Department Daily Monitoring: Detect UTI/CLABSI/VAP indicator statistical shifts
- IT Department Integration: Encapsulate SPC rule engine for infection reporting system
- Quality Control Drills: Synthetic data to simulate outbreaks and test emergency procedures
- Grade Review Preparation: Generate monitoring reports conforming to SPC standards
