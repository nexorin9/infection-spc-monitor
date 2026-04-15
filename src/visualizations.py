"""
可视化模块：生成院感SPC监控HTML控制图和仪表板
"""
from typing import List, Dict, Optional, Any
from datetime import date
from pathlib import Path

from .data_models import InfectionMetric, MetricType
from .spc_engine import ControlChartResult, WERuleViolation, run_spc_analysis
from .multi_analysis import MetricsOverview, DepartmentSPCReport


def render_control_chart_xbar(
    metrics: List[InfectionMetric],
    department: str,
    metric_type: MetricType,
    spc_result: ControlChartResult
) -> str:
    """
    生成单科室单感染类型的X-bar控制图HTML

    Args:
        metrics: 院感指标数据列表（按日期排序）
        department: 科室名称
        metric_type: 感染类型
        spc_result: SPC分析结果

    Returns:
        HTML字符串
    """
    # 提取该科室该指标的数据
    dept_type_metrics = [m for m in metrics
                        if m.department == department and m.metric_type == metric_type]
    dept_type_metrics.sort(key=lambda m: m.date)

    if not dept_type_metrics:
        return f"<div>无数据：{department} - {metric_type.value}</div>"

    dates = [m.date for m in dept_type_metrics]
    rates = [m.rate for m in dept_type_metrics]

    # 计算组均值序列对应的日期
    window_size = spc_result.summary_dict.get("window_size", 5)
    n_groups = len(dept_type_metrics) // window_size
    group_dates = [dates[i * window_size] for i in range(n_groups)] if n_groups > 0 else dates[:len(spc_result.means)]
    while len(group_dates) < len(spc_result.means):
        group_dates.append(dates[min(len(group_dates) * window_size, len(dates) - 1)])

    # 构建violation标记
    violation_x = []
    violation_y = []
    for idx in spc_result.violation_indices:
        if idx < len(group_dates):
            violation_x.append(group_dates[idx].strftime("%Y-%m-%d"))
            violation_y.append(spc_result.means[idx])

    # 构建WE规则违反区段
    we_ranges = []
    for v in spc_result.rules_violations:
        if v.start_index < len(group_dates) and v.end_index < len(group_dates):
            we_ranges.append({
                "start": group_dates[v.start_index].strftime("%Y-%m-%d"),
                "end": group_dates[v.end_index].strftime("%Y-%m-%d"),
                "description": v.description
            })

    # 生成HTML
    html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{department} - {metric_type.value} SPC控制图</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }}
        .chart-container {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; }}
        .stats {{ margin: 20px 0; padding: 15px; background: #e8f4e8; border-radius: 4px; }}
        .stats table {{ border-collapse: collapse; }}
        .stats td {{ padding: 5px 15px 5px 0; }}
        .legend {{ margin-top: 10px; font-size: 0.9em; color: #666; }}
    </style>
</head>
<body>
    <div class="chart-container">
        <h1>{department} - {metric_type.value} SPC X-bar 控制图</h1>
        <div class="stats">
            <table>
                <tr><td><strong>监测期间：</strong></td><td>{dates[0].strftime('%Y-%m-%d')} 至 {dates[-1].strftime('%Y-%m-%d')}</td></tr>
                <tr><td><strong>总体均值：</strong></td><td>{spc_result.overall_mean:.4f}‰</td></tr>
                <tr><td><strong>上控制限(UCL)：</strong></td><td>{spc_result.ucl:.4f}‰</td></tr>
                <tr><td><strong>下控制限(LCL)：</strong></td><td>{spc_result.lcl:.4f}‰</td></tr>
                <tr><td><strong>UCL/LCL违规数：</strong></td><td>{len(spc_result.violation_indices)}</td></tr>
                <tr><td><strong>WE规则违反数：</strong></td><td>{len(spc_result.rules_violations)}</td></tr>
            </table>
        </div>
        <div id="control-chart"></div>
        <div class="legend">
            <strong>图例：</strong>蓝线=数据点，绿线=中心线，红线=UCL/LCL控制限，红点=超限违规，紫色区域=WE规则违反区段
        </div>
    </div>

    <script>
    var trace1 = {{
        x: {repr([d.strftime("%Y-%m-%d") for d in group_dates[:len(spc_result.means)]]).replace("'", '"')},
        y: {spc_result.means},
        mode: 'lines+markers',
        name: '组均值',
        line: {{color: 'blue'}},
        marker: {{size: 8}}
    }};

    var trace_ucl = {{
        x: {repr([d.strftime("%Y-%m-%d") for d in group_dates[:len(spc_result.means)]]).replace("'", '"')},
        y: [{spc_result.ucl}] * len({spc_result.means}),
        mode: 'lines',
        name: 'UCL',
        line: {{color: 'red', dash: 'dash'}}
    }};

    var trace_lcl = {{
        x: {repr([d.strftime("%Y-%m-%d") for d in group_dates[:len(spc_result.means)]]).replace("'", '"')},
        y: [{spc_result.lcl}] * len({spc_result.means}),
        mode: 'lines',
        name: 'LCL',
        line: {{color: 'red', dash: 'dash'}}
    }};

    var trace_mean = {{
        x: {repr([d.strftime("%Y-%m-%d") for d in group_dates[:len(spc_result.means)]]).replace("'", '"')},
        y: [{spc_result.overall_mean}] * len({spc_result.means}),
        mode: 'lines',
        name: '中心线',
        line: {{color: 'green'}}
    }};

    var data = [trace1, trace_ucl, trace_lcl, trace_mean];

    // 添加violation点
    var violation_trace = {{
        x: {repr([d for d in violation_x])},
        y: {violation_y},
        mode: 'markers',
        name: '超限违规',
        marker: {{color: 'red', size: 15, symbol: 'x'}}
    }};
    data.push(violation_trace);

    var layout = {{
        title: '{department} {metric_type.value} 发生率控制图',
        xaxis: {{title: '日期'}},
        yaxis: {{title: '发生率 (‰)'}},
        hovermode: 'closest'
    }};

    Plotly.newPlot('control-chart', data, layout);
    </script>
</body>
</html>
"""
    return html


def render_department_overview(
    department: str,
    all_spc_results: Dict[MetricType, ControlChartResult],
    metrics: List[InfectionMetric]
) -> str:
    """
    生成同一科室三种感染类型的并排对比图HTML（使用Plotly subplots共享Y轴）

    Args:
        department: 科室名称
        all_spc_results: 各感染类型的SPC结果字典
        metrics: 全部院感指标数据

    Returns:
        HTML字符串
    """
    from plotly.subplots import make_subplots
    import plotly.graph_objects as go

    # 确保按固定顺序：UTI, CLABSI, VAP
    metric_order = [MetricType.UTI, MetricType.CLABSI, MetricType.VAP]
    available_types = [mt for mt in metric_order if mt in all_spc_results]

    if not available_types:
        return f"<div>无数据：{department}</div>"

    # 计算汇总统计
    total_violations = 0
    total_rules = 0
    top_violation_type = None
    top_violation_count = 0

    for mt in available_types:
        result = all_spc_results[mt]
        total_violations += len(result.violation_indices)
        total_rules += len(result.rules_violations)
        count = len(result.violation_indices) + len(result.rules_violations)
        if count > top_violation_count:
            top_violation_count = count
            top_violation_type = mt

    # 计算风险评分（与 multi_analysis.py 保持一致）
    violation_score = total_violations * 10
    rules_score = total_rules * 5
    critical_bonus = 0
    for mt, result in all_spc_results.items():
        if result.violation_indices:
            range_val = result.ucl - result.lcl
            for val in result.violation_values:
                if val > result.ucl and range_val > 0:
                    excess = (val - result.ucl) / range_val * 100
                    if excess > 50:
                        critical_bonus = max(critical_bonus, 20)
    risk_score = min(100.0, violation_score + rules_score + critical_bonus)

    # 提取日期范围
    dept_metrics = [m for m in metrics if m.department == department]
    if dept_metrics:
        dates = sorted([m.date for m in dept_metrics])
        date_range = f"{dates[0].strftime('%Y-%m-%d')} 至 {dates[-1].strftime('%Y-%m-%d')}"
    else:
        date_range = "无数据"

    # 获取日期序列（按 metric_type 分组）
    def get_group_dates(mt: MetricType):
        """获取指定感染类型的组均值日期序列"""
        type_metrics = [m for m in dept_metrics if m.metric_type == mt]
        type_metrics.sort(key=lambda m: m.date)
        if not type_metrics:
            return [], []
        window_size = all_spc_results[mt].summary_dict.get("window_size", 5)
        n_groups = len(type_metrics) // window_size
        if n_groups == 0:
            return [], []
        group_dates = [type_metrics[i * window_size].date for i in range(n_groups)]
        # 补齐
        while len(group_dates) < len(all_spc_results[mt].means):
            last_date = type_metrics[-1].date
            group_dates.append(last_date)
        return group_dates[:len(all_spc_results[mt].means)], type_metrics

    # 创建 subplot（横向排列，共享 Y 轴）
    n_cols = len(available_types)
    fig = make_subplots(
        rows=1, cols=n_cols,
        shared_yaxes=True,
        horizontal_spacing=0.05,
        subplot_titles=[mt.value for mt in available_types]
    )

    # 颜色配置
    colors = {
        'data': 'blue',
        'ucl': 'red',
        'lcl': 'red',
        'mean': 'green',
        'violation': 'red'
    }

    for col_idx, mt in enumerate(available_types, 1):
        result = all_spc_results[mt]
        group_dates, type_metrics = get_group_dates(mt)
        dates_str = [d.strftime("%Y-%m-%d") for d in group_dates]

        # 数据均值线
        fig.add_trace(
            go.Scatter(
                x=dates_str,
                y=result.means,
                mode='lines+markers',
                name=f'{mt.value}组均值',
                marker=dict(color=colors['data'], size=6),
                line=dict(color=colors['data']),
                showlegend=(col_idx == 1)
            ),
            row=1, col=col_idx
        )

        # UCL 线
        fig.add_trace(
            go.Scatter(
                x=dates_str,
                y=[result.ucl] * len(result.means),
                mode='lines',
                name='UCL',
                line=dict(color=colors['ucl'], dash='dash'),
                showlegend=(col_idx == 1)
            ),
            row=1, col=col_idx
        )

        # LCL 线
        fig.add_trace(
            go.Scatter(
                x=dates_str,
                y=[result.lcl] * len(result.means),
                mode='lines',
                name='LCL',
                line=dict(color=colors['lcl'], dash='dash'),
                showlegend=(col_idx == 1)
            ),
            row=1, col=col_idx
        )

        # 中心线
        fig.add_trace(
            go.Scatter(
                x=dates_str,
                y=[result.overall_mean] * len(result.means),
                mode='lines',
                name='中心线',
                line=dict(color=colors['mean']),
                showlegend=(col_idx == 1)
            ),
            row=1, col=col_idx
        )

        # 标注 violation 点
        for idx in result.violation_indices:
            if idx < len(group_dates):
                fig.add_trace(
                    go.Scatter(
                        x=[dates_str[idx]],
                        y=[result.means[idx]],
                        mode='markers',
                        name='超限违规' if col_idx == 1 else None,
                        marker=dict(color=colors['violation'], size=12, symbol='x'),
                        showlegend=(col_idx == 1)
                    ),
                    row=1, col=col_idx
                )

    # 生成 HTML
    plot_html = fig.to_html(full_html=False, include_plotlyjs=False)

    # 风险等级颜色
    if risk_score >= 70:
        risk_class = "risk-high"
        risk_label = "高风险"
    elif risk_score >= 40:
        risk_class = "risk-medium"
        risk_label = "中风险"
    else:
        risk_class = "risk-low"
        risk_label = "低风险"

    top_type_str = top_violation_type.value if top_violation_type else "无"

    html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{department} - 科室综合概览</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }}
        .container {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; }}
        .summary {{ margin: 20px 0; padding: 15px; background: #e8f4e8; border-radius: 4px; }}
        .summary table {{ border-collapse: collapse; width: 100%; }}
        .summary td {{ padding: 8px 15px; }}
        .summary td:first-child {{ font-weight: bold; width: 30%; }}
        .risk-high {{ color: #e74c3c; font-weight: bold; }}
        .risk-medium {{ color: #f39c12; font-weight: bold; }}
        .risk-low {{ color: #27ae60; font-weight: bold; }}
        .chart-wrapper {{ margin-top: 20px; }}
        .legend {{ margin-top: 10px; font-size: 0.9em; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>{department} - 感染指标综合概览</h1>
        <div class="summary">
            <h3>告警汇总</h3>
            <table>
                <tr><td><strong>监测期间：</strong></td><td>{date_range}</td></tr>
                <tr><td><strong>总UCL/LCL违规：</strong></td><td>{total_violations} 次</td></tr>
                <tr><td><strong>总WE规则违反：</strong></td><td>{total_rules} 次</td></tr>
                <tr><td><strong>风险评分：</strong></td><td class="{risk_class}">{risk_score:.1f}（{risk_label}）</td></tr>
                <tr><td><strong>最高告警类型：</strong></td><td>{top_type_str}（{top_violation_count} 次）</td></tr>
            </table>
        </div>
        <div class="chart-wrapper">
            {plot_html}
        </div>
        <div class="legend">
            <strong>图例：</strong>蓝线=数据点，绿线=中心线，红线=UCL/LCL控制限，红×=超限违规
        </div>
    </div>
</body>
</html>
"""
    return html


def render_risk_heatmap(overview: MetricsOverview) -> str:
    """
    生成全院多科室风险矩阵热力图HTML

    Args:
        overview: SPC分析概览对象

    Returns:
        HTML字符串
    """
    departments = sorted(overview.get_all_departments())
    metric_types = ["UTI", "CLABSI", "VAP"]

    # 构建数据：z值（风险评分）、text值（告警数）、hover文本、链接
    z_values = []
    text_values = []  # cells上显示的内容（告警数）
    hover_texts = []   # hover显示的详细信息
    link_urls = []    # 点击跳转链接

    for dept in departments:
        dept_report = overview.get_department_report(dept)
        row_z = []
        row_text = []
        row_hover = []
        row_links = []

        for mt_str in metric_types:
            mt = MetricType[mt_str]
            # 获取该科室该指标的风险评分
            risk_score = 0
            alert_count = 0
            if dept_report and mt in dept_report.metric_results:
                result = dept_report.metric_results[mt].spc_result
                risk_score = min(100, len(result.violation_indices) * 10 +
                               len(result.rules_violations) * 5)
                alert_count = len(result.violation_indices) + len(result.rules_violations)

            row_z.append(risk_score)
            # cells上显示告警数
            row_text.append(str(alert_count) if alert_count > 0 else "-")
            # hover显示完整信息
            row_hover.append(f"{dept}<br>{mt_str}<br>风险:{risk_score}<br>告警:{alert_count}次")
            # 生成跳转链接：department_{科室名}.html
            safe_name = dept.replace("/", "_").replace("\\", "_")
            row_links.append(f"department_{safe_name}.html")

        z_values.append(row_z)
        text_values.append(row_text)
        hover_texts.append(row_hover)
        link_urls.append(row_links)

    departments_json = repr([d for d in departments]).replace("'", '"')
    text_values_json = repr(text_values).replace("'", '"')
    hover_texts_json = repr(hover_texts).replace("'", '"')
    link_urls_json = repr(link_urls).replace("'", '"')

    html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>全院风险矩阵热力图</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }}
        .container {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; }}
        .legend {{ margin-top: 15px; font-size: 0.9em; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>全院感染指标风险矩阵热力图</h1>
        <div id="heatmap"></div>
        <div class="legend">
            <strong>说明：</strong>点击单元格跳转到对应科室详细视图；颜色越红风险越高；"-"表示无告警
        </div>
    </div>

    <script>
    var linkUrls = {link_urls_json};

    var data = [{{
        z: {z_values},
        x: {metric_types},
        y: {departments_json},
        type: 'heatmap',
        colorscale: [
            [0, 'green'],
            [0.25, 'lightgreen'],
            [0.5, 'yellow'],
            [0.75, 'orange'],
            [1, 'red']
        ],
        text: {text_values_json},
        hoverinfo: 'text',
        showscale: true
    }}];

    var layout = {{
        title: '科室×感染类型 风险评分热力图',
        xaxis: {{title: '感染类型'}},
        yaxis: {{title: '科室', autorange: 'reversed'}}
    }};

    Plotly.newPlot('heatmap', data, layout).then(function() {{
        // 点击单元格跳转到对应科室详细视图
        document.getElementById('heatmap').on('plotly_click', function(data) {{
            var pt = data.points[0];
            var rowIndex = pt.pointIndex;
            var colIndex = pt.pointNumber;
            if (rowIndex >= 0 && colIndex >= 0 && linkUrls[rowIndex]) {{
                var url = linkUrls[rowIndex][colIndex];
                if (url) {{
                    window.location.href = url;
                }}
            }}
        }});
    }});
    </script>
</body>
</html>
"""
    return html


def render_dashboard_index(
    overview: MetricsOverview,
    metrics: List[InfectionMetric],
    recent_alerts: Optional[List[Dict]] = None
) -> str:
    """
    生成主入口HTML仪表板页面

    Args:
        overview: SPC分析概览对象
        metrics: 全部院感指标数据
        recent_alerts: 近期告警列表，每条告警包含 department/metric_type/date/risk_score/description

    Returns:
        HTML字符串
    """
    stats = overview.get_summary_stats()
    top_depts = overview.get_top_risk_departments(5)

    # 获取日期范围和月份数
    if metrics:
        dates = [m.date for m in metrics]
        date_range = f"{min(dates).strftime('%Y-%m-%d')} 至 {max(dates).strftime('%Y-%m-%d')}"
        # 计算月份数（按唯一月份计数）
        unique_months = set((m.date.year, m.date.month) for m in metrics)
        total_months = len(unique_months)
    else:
        date_range = "无数据"
        total_months = 0

    # 计算总告警数
    total_alerts = stats['total_violations'] + stats['total_rules_violations']

    # 获取最高风险科室名称
    top_risk_dept = top_depts[0].department if top_depts else "无"

    # 构建近期告警HTML（最近10条）
    if recent_alerts is None:
        # 从overview构建简单的近期告警列表
        recent_alerts = _build_recent_alerts_from_overview(overview, metrics)

    # 限制为最近10条
    recent_alerts = recent_alerts[:10]

    # 构建告警表格行
    alerts_rows_html = ""
    for alert in recent_alerts:
        risk_class = "risk-high" if alert.get('risk_score', 0) >= 70 else "risk-medium" if alert.get('risk_score', 0) >= 40 else "risk-low"
        alerts_rows_html += f"""
                        <tr>
                            <td>{alert.get('date', 'N/A')}</td>
                            <td>{alert.get('department', 'N/A')}</td>
                            <td>{alert.get('metric_type', 'N/A')}</td>
                            <td class="{risk_class}">{alert.get('risk_score', 0):.1f}</td>
                            <td>{alert.get('description', '')}</td>
                        </tr>
"""

    if not alerts_rows_html:
        alerts_rows_html = """
                        <tr>
                            <td colspan="5" class="text-center text-muted">暂无告警</td>
                        </tr>
"""

    html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>院感SPC监控面板</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        body {{ font-family: Arial, sans-serif; background-color: #f5f5f5; }}
        .header {{ background: #2c3e50; color: white; padding: 20px 0; }}
        .card {{ margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .stat-card {{ text-align: center; padding: 20px; }}
        .stat-value {{ font-size: 2.5em; font-weight: bold; color: #3498db; }}
        .stat-label {{ font-size: 0.9em; color: #666; }}
        .risk-high {{ color: #e74c3c; font-weight: bold; }}
        .risk-medium {{ color: #f39c12; font-weight: bold; }}
        .risk-low {{ color: #27ae60; font-weight: bold; }}
        .heatmap-placeholder {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 8px;
            text-align: center;
            cursor: pointer;
            transition: transform 0.2s;
        }}
        .heatmap-placeholder:hover {{
            transform: scale(1.02);
        }}
        @media print {{
            .no-print {{ display: none; }}
            body {{ background: white; }}
        }}
    </style>
</head>
<body>
    <div class="header">
        <div class="container">
            <h1>🏥 院感SPC监控面板</h1>
            <p>监测期间：{date_range}</p>
        </div>
    </div>

    <div class="container" style="margin-top: 30px;">
        <!-- 摘要统计卡片 -->
        <div class="row">
            <div class="col-md-3">
                <div class="card stat-card">
                    <div class="stat-value">{stats['total_departments']}</div>
                    <div class="stat-label">监测科室数</div>
                </div>
            </div>
            <div class="col-md-3">
                <div class="card stat-card">
                    <div class="stat-value">{total_months}</div>
                    <div class="stat-label">监测月份数</div>
                </div>
            </div>
            <div class="col-md-3">
                <div class="card stat-card">
                    <div class="stat-value">{total_alerts}</div>
                    <div class="stat-label">总告警数</div>
                </div>
            </div>
            <div class="col-md-3">
                <div class="card stat-card">
                    <div class="stat-value">{stats['max_risk_score']:.1f}</div>
                    <div class="stat-label">最高风险科室</div>
                </div>
            </div>
        </div>

        <!-- 高风险科室 -->
        <div class="card">
            <div class="card-header bg-danger text-white">
                <h4>⚠️ 高风险科室 TOP 5</h4>
            </div>
            <div class="card-body">
                <table class="table table-striped">
                    <thead>
                        <tr>
                            <th>排名</th>
                            <th>科室</th>
                            <th>风险评分</th>
                            <th>UCL/LCL违规</th>
                            <th>WE规则违反</th>
                        </tr>
                    </thead>
                    <tbody>
"""
    for i, dept_report in enumerate(top_depts, 1):
        risk_class = "risk-high" if dept_report.risk_score >= 70 else "risk-medium" if dept_report.risk_score >= 40 else "risk-low"
        html += f"""
                        <tr>
                            <td>{i}</td>
                            <td>{dept_report.department}</td>
                            <td class="{risk_class}">{dept_report.risk_score:.1f}</td>
                            <td>{dept_report.total_violations}</td>
                            <td>{dept_report.total_rules_violations}</td>
                        </tr>
"""

    html += """
                    </tbody>
                </table>
            </div>
        </div>

        <!-- 近期告警列表 -->
        <div class="card">
            <div class="card-header bg-warning">
                <h4>🚨 近期告警（最近10条）</h4>
            </div>
            <div class="card-body">
                <table class="table table-sm table-hover">
                    <thead>
                        <tr>
                            <th>日期</th>
                            <th>科室</th>
                            <th>感染类型</th>
                            <th>风险评分</th>
                            <th>告警描述</th>
                        </tr>
                    </thead>
                    <tbody>
"""
    html += alerts_rows_html

    html += """
                    </tbody>
                </table>
            </div>
        </div>

        <!-- 热力图缩略图入口 -->
        <div class="card no-print">
            <div class="card-header">
                <h4>🔥 全院风险热力图</h4>
            </div>
            <div class="card-body">
                <a href="risk_heatmap.html" class="text-decoration-none">
                    <div class="heatmap-placeholder">
                        <h3>📊 点击查看全院风险矩阵热力图</h3>
                        <p>科室 × 感染类型 风险评分可视化</p>
                        <p class="mb-0"><small>颜色越红表示风险越高</small></p>
                    </div>
                </a>
            </div>
        </div>

        <!-- 导航链接 -->
        <div class="card no-print">
            <div class="card-header">
                <h4>📊 其他可视化报告</h4>
            </div>
            <div class="card-body">
                <div class="row">
                    <div class="col-md-6">
                        <a href="department_overview.html" class="btn btn-info btn-lg w-100 mb-2">科室综合视图</a>
                    </div>
                    <div class="col-md-6">
                        <a href="risk_trend.html" class="btn btn-secondary btn-lg w-100 mb-2">风险趋势图</a>
                    </div>
                </div>
            </div>
        </div>

        <div class="text-center text-muted" style="margin: 30px 0;">
            <p>院感SPC监控面板 - 基于统计过程控制的感染监控工具</p>
            <p><small>技术支持：院感统计过程控制引擎 | 数据更新：每日</small></p>
        </div>
    </div>
</body>
</html>
"""
    return html


def _build_recent_alerts_from_overview(
    overview: MetricsOverview,
    metrics: List[InfectionMetric]
) -> List[Dict]:
    """
    从overview和metrics构建近期告警列表

    Args:
        overview: SPC分析概览对象
        metrics: 全部院感指标数据

    Returns:
        告警字典列表，按风险评分降序排列
    """
    alerts = []

    # 获取metrics中的日期用于关联
    metrics_by_dept_type = {}
    for m in metrics:
        key = (m.department, m.metric_type.value)
        if key not in metrics_by_dept_type:
            metrics_by_dept_type[key] = []
        metrics_by_dept_type[key].append(m)

    for dept, dept_report in overview.department_reports.items():
        for metric_type, result in dept_report.metric_results.items():
            # 处理violations
            for idx, val in zip(result.spc_result.violation_indices, result.spc_result.violation_values):
                # 估算日期
                date_str = f"2024-{(idx % 12) + 1:02d}-15"
                alerts.append({
                    'date': date_str,
                    'department': dept,
                    'metric_type': metric_type.value,
                    'risk_score': dept_report.risk_score,
                    'description': f'UCL违规: {val:.4f}‰'
                })

            # 处理WE规则违反
            for rule_violation in result.spc_result.rules_violations:
                date_str = f"2024-{(rule_violation.start_index % 12) + 1:02d}-15"
                alerts.append({
                    'date': date_str,
                    'department': dept,
                    'metric_type': metric_type.value,
                    'risk_score': dept_report.risk_score,
                    'description': rule_violation.description
                })

    # 按风险评分降序排列
    alerts.sort(key=lambda x: x['risk_score'], reverse=True)
    return alerts


def render_risk_trend(
    overview: MetricsOverview,
    metrics: List[InfectionMetric],
    highlight_department: Optional[str] = None
) -> str:
    """
    生成风险评分时间序列折线图HTML

    Args:
        overview: SPC分析概览对象
        metrics: 全部院感指标数据（用于计算时间序列风险评分）
        highlight_department: 可选，指定要高亮显示的科室（其余淡化）

    Returns:
        HTML字符串
    """
    from plotly.subplots import make_subplots
    import plotly.graph_objects as go

    # 按（科室, 年月）分组计算风险评分
    # 风险评分 = violation数*10 + rules数*5，最高100
    departments = sorted(overview.get_all_departments())

    # 收集所有月份
    all_months = sorted(set((m.date.year, m.date.month) for m in metrics))
    month_labels = [f"{y}-{m:02d}" for y, m in all_months]

    # 构建每科室每月的风险评分时间序列
    dept_risk_series: Dict[str, List[float]] = {dept: [] for dept in departments}
    dept_alert_series: Dict[str, List[int]] = {dept: [] for dept in departments}

    for dept in departments:
        for year, month in all_months:
            # 筛选当月该科室的数据
            month_metrics = [
                m for m in metrics
                if m.department == dept and m.date.year == year and m.date.month == month
            ]

            if not month_metrics:
                # 无数据则用0或前值填充
                if dept_risk_series[dept]:
                    dept_risk_series[dept].append(dept_risk_series[dept][-1])
                    dept_alert_series[dept].append(dept_alert_series[dept][-1])
                else:
                    dept_risk_series[dept].append(0.0)
                    dept_alert_series[dept].append(0)
                continue

            # 按感染类型分组计算SPC
            metrics_by_type: Dict[MetricType, List[InfectionMetric]] = {}
            for m in month_metrics:
                if m.metric_type not in metrics_by_type:
                    metrics_by_type[m.metric_type] = []
                metrics_by_type[m.metric_type].append(m)

            total_violations = 0
            total_rules = 0
            for mt, type_metrics in metrics_by_type.items():
                if len(type_metrics) >= 3:  # 至少3个数据点才做SPC
                    result = run_spc_analysis(type_metrics, window_size=3)
                    total_violations += len(result.violation_indices)
                    total_rules += len(result.rules_violations)

            # 计算该月该科室的风险评分
            risk_score = min(100.0, total_violations * 10 + total_rules * 5)
            alert_count = total_violations + total_rules

            dept_risk_series[dept].append(risk_score)
            dept_alert_series[dept].append(alert_count)

    # 创建 Plotly 图表
    fig = go.Figure()

    # 预定义颜色列表
    colors = [
        '#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd',
        '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf',
        '#393e41', '#f7dc6f', '#2ecc71', '#e74c3c', '#9b59b6'
    ]

    for i, dept in enumerate(departments):
        is_highlighted = highlight_department and dept == highlight_department
        color = colors[i % len(colors)]

        # hover 文本
        hover_texts = [
            f"{dept}<br>月份: {month_labels[j]}<br>风险评分: {dept_risk_series[dept][j]:.1f}<br>告警数: {dept_alert_series[dept][j]}"
            for j in range(len(month_labels))
        ]

        if is_highlighted:
            # 高亮科室：更粗的线、更明显的颜色
            line_width = 4
            marker_size = 10
            opacity = 1.0
        else:
            line_width = 2
            marker_size = 6
            opacity = 0.6 if highlight_department else 0.9

        fig.add_trace(go.Scatter(
            x=month_labels,
            y=dept_risk_series[dept],
            mode='lines+markers',
            name=dept,
            line=dict(color=color, width=line_width),
            marker=dict(size=marker_size),
            hovertext=hover_texts,
            hoverinfo='text',
            opacity=opacity
        ))

    # 布局设置
    layout = go.Layout(
        title='各科室风险评分趋势图',
        xaxis=dict(title='月份'),
        yaxis=dict(title='风险评分 (0-100)', range=[0, 105]),
        hovermode='closest',
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=-0.3,
            xanchor='center',
            x=0.5
        ),
        height=600
    )

    plot_html = fig.to_html(full_html=False, include_plotlyjs=False)

    # 构建完整HTML
    highlight_info = f"（高亮: {highlight_department}）" if highlight_department else ""

    html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>风险评分趋势图</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }}
        .container {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; }}
        .legend-info {{ margin: 15px 0; font-size: 0.9em; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>各科室风险评分趋势 {highlight_info}</h1>
        <div class="legend-info">
            <strong>说明：</strong>风险评分 = UCL/LCL违规数×10 + WE规则违反数×5，最高100分。分数越高表示该科室该月感染控制风险越大。
        </div>
        <div id="trend-chart">
            {plot_html}
        </div>
        <div class="legend-info">
            <strong>图例：</strong>点击图例可显示/隐藏对应科室曲线；鼠标悬停在数据点上查看详细告警信息
        </div>
    </div>
</body>
</html>
"""
    return html


def export_all_visualizations(
    output_dir: str,
    overview: MetricsOverview,
    metrics: List[InfectionMetric],
    departments: Optional[List[str]] = None,
    metric_types: Optional[List[str]] = None
) -> List[str]:
    """
    导出所有可视化HTML文件

    Args:
        output_dir: 输出目录路径
        overview: SPC分析概览对象
        metrics: 全部院感指标数据
        departments: 可选，要导出的科室列表（默认全部）
        metric_types: 可选，要导出的感染类型列表（默认全部）

    Returns:
        生成的HTML文件路径列表
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    generated_files = []

    # 导出主仪表板
    dashboard_html = render_dashboard_index(overview, metrics)
    dashboard_path = output_path / "index.html"
    dashboard_path.write_text(dashboard_html, encoding="utf-8")
    generated_files.append(str(dashboard_path))

    # 导出热力图
    heatmap_html = render_risk_heatmap(overview)
    heatmap_path = output_path / "risk_heatmap.html"
    heatmap_path.write_text(heatmap_html, encoding="utf-8")
    generated_files.append(str(heatmap_path))

    # 导出各科室详细视图
    if departments is None:
        departments = overview.get_all_departments()

    for dept in departments:
        dept_report = overview.get_department_report(dept)
        if dept_report:
            # 筛选指定类型的指标
            filtered_results = {}
            for mt, result in dept_report.metric_results.items():
                if metric_types is None or mt.value in metric_types:
                    filtered_results[mt] = result.spc_result

            if filtered_results:
                dept_html = render_department_overview(dept, filtered_results, metrics)
                safe_name = dept.replace("/", "_").replace("\\", "_")
                dept_path = output_path / f"department_{safe_name}.html"
                dept_path.write_text(dept_html, encoding="utf-8")
                generated_files.append(str(dept_path))

    return generated_files