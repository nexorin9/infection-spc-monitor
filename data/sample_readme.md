# 示例数据集说明

## 数据概述

本数据集为院感SPC监控面板的示例合成数据，用于演示和分析。

## 生成参数

- **时间跨度**：2024-01 至 2024-12（共12个月）
- **科室数量**：8个
- **感染类型**：UTI（尿路感染）、CLABSI（中央导管相关血流感染）、VAP（呼吸机相关肺炎）

## 科室列表

| 科室代码 | 科室名称 | 类别 |
|---------|---------|------|
| ICU | ICU | ICU |
| NSU | 神外 | 外科 |
| RES | 呼吸 | 内科 |
| URO | 泌尿 | 外科 |
| GEN | 普外 | 外科 |
| CSU | 心外 | 外科 |
| ORT | 骨科 | 外科 |
| ONC | 肿瘤 | 内科 |

## 异常场景

### 场景1：ICU — UTI趋势漂移（+5%/月）
- **科室**：ICU
- **感染类型**：UTI（尿路感染）
- **异常类型**：均值持续漂移（轻微上升趋势）
- **说明**：模拟ICU UTI感染率每月环比增长约5%，反映潜在管理问题或患者结构变化

### 场景2：神外 — VAP暴发（10-11月，×3倍）
- **科室**：神外
- **感染类型**：VAP（呼吸机相关肺炎）
- **异常类型**：集中暴发
- **说明**：10月和11月VAP发生率突然升至基线3倍，反映神外病区短期内呼吸机使用相关的感染暴发

## 正常科室

其余6个科室（呼吸、泌尿、普外、心外、骨科、肿瘤）均为正常随机波动数据，
符合各感染类型基线发生率的正态分布。

## 基线发生率参考

| 感染类型 | 基线均值（‰） | 基线标准差（‰） |
|---------|--------------|----------------|
| UTI | 5.0 | 1.5 |
| CLABSI | 2.0 | 0.8 |
| VAP | 3.0 | 1.0 |

## 文件格式

CSV格式（department,metric_type,date,cases,patient_days,rate）：
- `department`：科室名称
- `metric_type`：感染类型（UTI/CLABSI/VAP）
- `date`：统计月份（YYYY-MM-DD）
- `cases`：发生例数
- `patient_days`：住院患者日数
- `rate`：发生率（‰，即 cases/patient_days×1000）

## 使用方式

```bash
# 运行SPC分析
python -m src.cli analyze --input data/sample_metrics.csv

# 导出HTML可视化报告
python -m src.cli export-viz --input data/sample_metrics.csv --output-dir output/

# 启动本地服务器
python -m src.cli serve --data-dir data/
```

## 生成脚本

本数据集由 `scripts/generate_sample_data.py` 生成，固定随机种子=42保证可复现。
