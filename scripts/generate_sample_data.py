#!/usr/bin/env python3
"""
示例数据生成脚本

生成8个科室×3种感染类型×12个月（2024-01至2024-12）的合成院感监测数据：
- 科室1（ICU）：UTI均值轻微上升趋势（+5%/月）
- 科室2（神外）：VAP在10-11月发生暴发（发生率翻3倍）
- 其余科室：正常随机波动

输出：
- data/sample_metrics.csv  院感指标时间序列
- data/sample_readme.md    数据内容说明

Usage:
    python scripts/generate_sample_data.py
"""

import sys
from datetime import date
from pathlib import Path

# 确保 src 在路径中
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_generator import (
    DEFAULT_DEPARTMENTS,
    generate_normal_metrics,
    inject_drift,
    inject_outbreak,
    save_to_csv,
)
from src.data_models import MetricType


def main():
    # 输出路径
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    csv_path = project_root / "data" / "sample_metrics.csv"
    readme_path = project_root / "data" / "sample_readme.md"

    # 固定种子保证可复现
    seed = 42

    # 生成正常数据：12个月（2024-01至2024-12）
    start_date = date(2024, 1, 1)
    months = 12

    metrics = generate_normal_metrics(
        departments=DEFAULT_DEPARTMENTS,
        start_date=start_date,
        months=months,
        seed=seed,
    )

    # 科室1（ICU）：UTI均值轻微上升趋势（+5%/月）
    metrics = inject_drift(
        metrics,
        department="ICU",
        drift_pct=0.05,
        metric_type=MetricType.UTI,
    )

    # 科室2（神外）：VAP在10-11月发生暴发（发生率×3）
    # start_month=9（0-based，10月），duration=2（10月和11月）
    metrics = inject_outbreak(
        metrics,
        department="神外",
        start_month=9,
        duration=2,
        multiplier=3.0,
        metric_type=MetricType.VAP,
    )

    # 保存CSV
    save_to_csv(metrics, str(csv_path))
    print(f"示例数据已生成：{csv_path}")
    print(f"  - 科室数：{len(DEFAULT_DEPARTMENTS)}")
    print(f"  - 感染类型：UTI / CLABSI / VAP")
    print(f"  - 时间范围：2024-01 至 2024-12（共{months}个月）")
    print(f"  - 总记录数：{len(metrics)}")

    # 生成说明文档
    readme_content = f"""# 示例数据集说明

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
"""

    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(readme_content)
    print(f"数据说明已生成：{readme_path}")


if __name__ == "__main__":
    main()
