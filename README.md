# 院感SPC监控面板

用统计过程控制（SPC）X-bar/S控制图对院感监测指标（UTI/CLABSI/VAP发生率）进行科室级时间序列监控，检测统计漂移而非简单阈值告警，提前发现暴发趋势。

## 项目简介

本工具面向医院感染管理科、信息科、质控办，帮助快速识别院感指标异常：

- **SPC引擎**：基于移动极差的X-bar控制图，支持UCL/LCL检测和Western Electric规则
- **多科室对比**：热力图视角快速定位高风险科室+感染类型组合
- **合成数据生成**：内置模拟器，支持注入漂移/暴发场景用于演练
- **HTML可视化面板**：交互式Plotly图表，支持导出PPT或打印
- **CLI工具**：一条命令完成数据生成→分析→导出报告

## 技术栈

- Python 3.9+
- numpy / scipy：SPC统计计算
- plotly：交互式HTML可视化
- matplotlib：静态图表备选
- pyyaml：配置文件管理
- pytest：测试框架

## 快速开始

### 安装

```bash
pip install -r requirements.txt
```

### 生成示例数据

```bash
python -m src.cli generate-data --months 12 --inject-outbreak ICU:10:2
```

### 运行SPC分析

```bash
python -m src.cli analyze --input data/sample_metrics.csv
```

### 导出HTML报告

```bash
python -m src.cli export-viz --input data/sample_metrics.csv --output-dir output/
```

### 启动本地服务器

```bash
python -m src.cli serve --data-dir data/
```

## 核心模块

| 模块 | 说明 |
|------|------|
| `src/data_models.py` | 数据模型：InfectionMetric、MetricType枚举 |
| `src/data_generator.py` | 合成数据生成器，支持注入漂移/暴发 |
| `src/spc_engine.py` | SPC X-bar控制图引擎 + Western Electric规则 |
| `src/multi_analysis.py` | 多科室多指标聚合分析 |
| `src/alerts.py` | 告警等级与类型定义 |
| `src/config.py` | SPC参数配置（YAML） |
| `src/visualizations.py` | Plotly HTML可视化 |
| `src/exporters.py` | CSV/JSON导出 |
| `src/cli.py` | CLI主入口（generate-data/analyze/export-viz/serve） |

## 目录结构

```
infection-spc-monitor/
├── src/               # 源代码
├── data/              # 示例数据
├── tests/             # 测试
├── scripts/           # 辅助脚本
├── README.md
├── requirements.txt
├── pyproject.toml
└── buymeacoffee.png
```

## 使用示例

### 完整使用流程

以下展示从数据生成到报告导出的完整流程：

**1. 安装依赖**

```bash
pip install -r requirements.txt
```

**2. 生成示例数据（含暴发场景）**

```bash
python -m src.cli generate-data --months 12 --inject-outbreak ICU:10:2
```

参数说明：
- `--months 12`：生成12个月的数据
- `--inject-outbreak ICU:10:2`：在ICU科室10月-11月注入VAP暴发（发生率×3倍）

注入暴发的格式为 `科室名:起始月:持续月[:倍数[:感染类型]]`，漂移注入格式为 `科室名:百分比[:感染类型]`。

**3. 运行SPC分析**

```bash
python -m src.cli analyze --input data/sample_metrics.csv
```

参数说明：
- `--input`：指定输入CSV文件
- `--department`（可选）：只分析指定科室
- `--metric-type`（可选）：只分析指定感染类型（UTI/CLABSI/VAP）
- `--output-report`（可选）：保存文本报告到文件
- `--output-alerts`（可选）：导出告警CSV

**4. 导出HTML可视化报告**

```bash
python -m src.cli export-viz --input data/sample_metrics.csv --output-dir output/
```

生成的HTML文件包含：
- 首页仪表盘（风险矩阵+告警列表）
- 各科室控制图详情
- 风险趋势图

**5. 启动本地服务器（支持动态刷新）**

```bash
python -m src.cli serve --data-dir data/ --auto-reload
```

参数说明：
- `--port`：HTTP端口（默认8080）
- `--data-dir`：数据目录（默认data/）
- `--output-dir`：HTML输出目录（默认output/）
- `--auto-reload`：数据文件变化时自动重新生成报告

启动后可访问 http://localhost:8080 查看监控面板。

## 适用场景

- 院感科日常监测：发现UTI/CLABSI/VAP指标统计漂移
- 信息科集成：对院感上报系统做SPC规则引擎封装
- 质控演练：合成数据模拟暴发，测试应急流程
- 等级评审准备：生成符合SPC规范的监测报告

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8qaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
