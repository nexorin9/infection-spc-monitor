"""
院感SPC监控面板 CLI工具
提供 generate-data / analyze / export-viz / serve 等子命令
"""
import argparse
import json
import sys
import threading
import time
from datetime import date
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from typing import Optional, Dict, Any, List

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False

from src import data_generator
from src.data_models import Department, MetricType
from src.multi_analysis import MetricsOverview
from src.exporters import export_alerts_csv
from src.alerts import alert_from_spc_result, get_alert_severity_score, Alert
from src.visualizations import export_all_visualizations


def parse_department_arg(dept_str: str) -> Department:
    """解析科室参数，格式：code:name:category"""
    parts = dept_str.split(":")
    if len(parts) == 3:
        return Department(code=parts[0], name=parts[1], category=parts[2])
    elif len(parts) == 2:
        return Department(code=parts[0], name=parts[1], category="其他")
    else:
        return Department(code=parts[0], name=parts[0], category="其他")


def cmd_generate_data(args: argparse.Namespace) -> int:
    """
    实现 generate-data 子命令
    生成正常数据或注入暴发场景，输出CSV文件
    """
    # 解析科室列表
    if args.departments:
        departments = [parse_department_arg(d) for d in args.departments]
    else:
        departments = data_generator.DEFAULT_DEPARTMENTS

    # 起始日期（默认每月1日）
    start_date = date(args.start_year, args.start_month, 1)

    # 生成正常数据
    metrics = data_generator.generate_normal_metrics(
        departments=departments,
        start_date=start_date,
        months=args.months,
        seed=args.seed
    )

    # 注入漂移
    if args.inject_drift:
        for drift_spec in args.inject_drift:
            parts = drift_spec.split(":")
            if len(parts) >= 2:
                dept_name = parts[0]
                drift_pct = float(parts[1]) / 100.0  # 转换为小数
                metric_type = parts[2] if len(parts) > 2 else None
                mt = None
                if metric_type:
                    from src.data_models import MetricType
                    mt = MetricType(metric_type)
                metrics = data_generator.inject_drift(
                    metrics, dept_name, drift_pct, mt
                )

    # 注入暴发
    if args.inject_outbreak:
        for outbreak_spec in args.inject_outbreak:
            parts = outbreak_spec.split(":")
            if len(parts) >= 3:
                dept_name = parts[0]
                start_month = int(parts[1])
                duration = int(parts[2])
                multiplier = float(parts[3]) if len(parts) > 3 else 3.0
                metric_type = parts[4] if len(parts) > 4 else None
                mt = None
                if metric_type:
                    from src.data_models import MetricType
                    mt = MetricType(metric_type)
                metrics = data_generator.inject_outbreak(
                    metrics, dept_name, start_month, duration, multiplier, mt
                )

    # 保存CSV
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    data_generator.save_to_csv(metrics, str(output_path))

    print(f"数据已生成：{output_path}")
    print(f"  科室数：{len(departments)}")
    print(f"  月份数：{args.months}")
    print(f"  总记录数：{len(metrics)}")

    # 打印漂移/暴发注入信息
    if args.inject_drift:
        print(f"  已注入漂移：{args.inject_drift}")
    if args.inject_outbreak:
        print(f"  已注入暴发：{args.inject_outbreak}")

    return 0


def cmd_export_viz(args: argparse.Namespace) -> int:
    """
    实现 export-viz 子命令
    调用可视化模块生成HTML控制图并保存
    """
    # 加载数据
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误：输入文件不存在：{input_path}", file=sys.stderr)
        return 1

    metrics = data_generator.load_from_csv(str(input_path))
    if not metrics:
        print("错误：数据文件为空或格式不正确", file=sys.stderr)
        return 1

    # 按科室过滤
    if args.department:
        metrics = [m for m in metrics if m.department == args.department]
        if not metrics:
            print(f"错误：未找到科室 '{args.department}' 的数据", file=sys.stderr)
            return 1

    # 按感染类型过滤
    if args.metric_type:
        mt = MetricType(args.metric_type)
        metrics = [m for m in metrics if m.metric_type == mt]
        if not metrics:
            print(f"错误：未找到感染类型 '{args.metric_type}' 的数据", file=sys.stderr)
            return 1

    # 运行SPC分析
    overview = MetricsOverview(window_size=args.window_size)
    overview.compute_all(metrics)

    # 确定要导出的科室和指标类型
    departments = [args.department] if args.department else None
    metric_types = [args.metric_type] if args.metric_type else None

    # 导出可视化
    output_dir = args.output_dir
    generated_files = export_all_visualizations(
        output_dir=output_dir,
        overview=overview,
        metrics=metrics,
        departments=departments,
        metric_types=metric_types
    )

    # 输出文件清单
    print(f"HTML报告已生成到目录：{output_dir}")
    print(f"共生成 {len(generated_files)} 个文件：")
    for f in generated_files:
        print(f"  - {f}")

    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    """
    实现 analyze 子命令
    读取CSV数据运行SPC分析，输出文本摘要和CSV告警清单
    """
    # 加载数据
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误：输入文件不存在：{input_path}", file=sys.stderr)
        return 1

    metrics = data_generator.load_from_csv(str(input_path))
    if not metrics:
        print("错误：数据文件为空或格式不正确", file=sys.stderr)
        return 1

    # 按科室过滤
    if args.department:
        metrics = [m for m in metrics if m.department == args.department]
        if not metrics:
            print(f"错误：未找到科室 '{args.department}' 的数据", file=sys.stderr)
            return 1

    # 按感染类型过滤
    if args.metric_type:
        mt = MetricType(args.metric_type)
        metrics = [m for m in metrics if m.metric_type == mt]
        if not metrics:
            print(f"错误：未找到感染类型 '{args.metric_type}' 的数据", file=sys.stderr)
            return 1

    # 运行SPC分析
    overview = MetricsOverview(window_size=args.window_size)
    overview.compute_all(metrics)

    # 生成文本摘要报告
    report_lines = []
    report_lines.append("=" * 60)
    report_lines.append("院感SPC监控分析报告")
    report_lines.append("=" * 60)

    # 汇总统计
    stats = overview.get_summary_stats()
    report_lines.append(f"\n【汇总统计】")
    report_lines.append(f"  监测科室数：{stats['total_departments']}")
    report_lines.append(f"  总UCL/LCL违规数：{stats['total_violations']}")
    report_lines.append(f"  总Western Electric规则违反数：{stats['total_rules_violations']}")
    report_lines.append(f"  平均风险评分：{stats['avg_risk_score']:.1f}")
    report_lines.append(f"  最高风险评分：{stats['max_risk_score']:.1f}")
    report_lines.append(f"  有告警科室数：{stats['departments_with_alerts']}")

    # 收集所有告警
    all_alerts = []

    # 高风险科室列表
    top_depts = overview.get_top_risk_departments(5)
    if top_depts:
        report_lines.append(f"\n【高风险科室 TOP 5】")
        for i, dept_report in enumerate(top_depts, 1):
            report_lines.append(
                f"  {i}. {dept_report.department}: "
                f"风险评分={dept_report.risk_score:.1f}, "
                f"UCL/LCL违规={dept_report.total_violations}, "
                f"WE规则违反={dept_report.total_rules_violations}"
            )

    # 各科室详细分析
    report_lines.append(f"\n【各科室详细分析】")
    for dept_name in sorted(overview.get_all_departments()):
        dept_report = overview.get_department_report(dept_name)
        if dept_report is None:
            continue

        # 过滤指定科室
        if args.department and dept_name != args.department:
            continue

        report_lines.append(f"\n  --- {dept_name} ---")
        report_lines.append(f"  综合风险评分：{dept_report.risk_score:.1f}")

        for metric_type, result in dept_report.metric_results.items():
            spc = result.spc_result
            report_lines.append(f"    [{metric_type.value}]")
            report_lines.append(f"      总体均值：{spc.overall_mean:.4f}‰")
            report_lines.append(f"      上控制限(UCL)：{spc.ucl:.4f}‰")
            report_lines.append(f"      下控制限(LCL)：{spc.lcl:.4f}‰")
            report_lines.append(f"      UCL/LCL违规数：{len(spc.violation_indices)}")
            report_lines.append(f"      WE规则违反数：{len(spc.rules_violations)}")

            # 收集该科室该指标的告警
            # 计算对应的日期序列
            dept_type_metrics = [m for m in metrics
                               if m.department == dept_name and m.metric_type == metric_type]
            dept_type_metrics.sort(key=lambda m: m.date)
            dates = [m.date for m in dept_type_metrics]

            # 扩展日期以匹配means长度（由于window_size分组）
            if len(dates) >= args.window_size:
                n_groups = len(dates) // args.window_size
                # 取每个组的第一个数据的日期
                group_dates = [dates[i * args.window_size] for i in range(n_groups)]
                alerts = alert_from_spc_result(spc, dept_name, metric_type, group_dates)
                all_alerts.extend(alerts)

    report_lines.append("\n" + "=" * 60)

    # 输出文本报告
    report_text = "\n".join(report_lines)
    if args.output_report:
        report_path = Path(args.output_report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report_text)
        print(f"文本报告已保存：{report_path}")
    else:
        print(report_text)

    # 导出告警CSV
    if args.output_alerts:
        # 将Alert对象转换为字典
        alert_dicts = [alert.to_dict() for alert in all_alerts]
        export_alerts_csv(alert_dicts, args.output_alerts)
        print(f"告警CSV已保存：{args.output_alerts}")
        print(f"  共 {len(all_alerts)} 条告警")

    return 0


class SPCDataWatcher:
    """数据文件监视器，用于自动重新生成报告"""

    def __init__(self, data_dir: Path, output_dir: Path, window_size: int = 5):
        self.data_dir = data_dir
        self.output_dir = output_dir
        self.window_size = window_size
        self.metrics: Optional[List] = None
        self.overview: Optional[MetricsOverview] = None
        self.last_modified = 0
        self._lock = threading.Lock()

    def load_data(self):
        """加载数据并运行SPC分析"""
        csv_files = list(self.data_dir.glob("*.csv"))
        if not csv_files:
            return None, None

        # 使用最新的CSV文件
        latest_csv = max(csv_files, key=lambda f: f.stat().st_mtime)
        metrics = data_generator.load_from_csv(str(latest_csv))
        if not metrics:
            return None, None

        overview = MetricsOverview(window_size=self.window_size)
        overview.compute_all(metrics)
        return metrics, overview

    def reload_if_changed(self):
        """检查数据文件是否变化，如有则重新加载"""
        csv_files = list(self.data_dir.glob("*.csv"))
        if not csv_files:
            return False

        latest_mtime = max(f.stat().st_mtime for f in csv_files)
        if latest_mtime > self.last_modified:
            self.last_modified = latest_mtime
            self.metrics, self.overview = self.load_data()
            return True
        return False

    def get_overview_json(self) -> Optional[str]:
        """获取概览JSON"""
        with self._lock:
            if self.overview is None:
                return None
            stats = self.overview.get_summary_stats()
            top_depts = self.overview.get_top_risk_departments(5)
            risk_matrix = self.overview.get_risk_matrix()

            result = {
                "stats": stats,
                "top_departments": [
                    {
                        "department": d.department,
                        "risk_score": d.risk_score,
                        "total_violations": d.total_violations,
                        "total_rules_violations": d.total_rules_violations
                    }
                    for d in top_depts
                ],
                "risk_matrix": risk_matrix,
                "departments": list(self.overview.get_all_departments())
            }
            return json.dumps(result, ensure_ascii=False)

    def get_alerts_json(self) -> Optional[str]:
        """获取告警JSON"""
        with self._lock:
            if self.overview is None or self.metrics is None:
                return None

            all_alerts = []
            for dept_name in self.overview.get_all_departments():
                dept_report = self.overview.get_department_report(dept_name)
                if dept_report is None:
                    continue

                for metric_type, result in dept_report.metric_results.items():
                    spc = result.spc_result
                    dept_type_metrics = [
                        m for m in self.metrics
                        if m.department == dept_name and m.metric_type == metric_type
                    ]
                    dept_type_metrics.sort(key=lambda m: m.date)
                    dates = [m.date for m in dept_type_metrics]

                    if len(dates) >= self.window_size:
                        n_groups = len(dates) // self.window_size
                        group_dates = [dates[i * self.window_size] for i in range(n_groups)]
                        alerts = alert_from_spc_result(spc, dept_name, metric_type, group_dates)
                        all_alerts.extend([alert.to_dict() for alert in alerts])

            return json.dumps({"alerts": all_alerts, "total": len(all_alerts)}, ensure_ascii=False)

    def regenerate_reports(self):
        """重新生成HTML报告"""
        with self._lock:
            if self.metrics is None or self.overview is None:
                return
            export_all_visualizations(
                output_dir=str(self.output_dir),
                overview=self.overview,
                metrics=self.metrics
            )


class SPCHandler(SimpleHTTPRequestHandler):
    """自定义HTTP处理器，处理API请求和静态文件"""

    watcher: Optional[SPCDataWatcher] = None

    def __init__(self, *args, **kwargs):
        # 获取output_dir作为静态文件目录
        output_dir = self.watcher.output_dir if self.watcher else None
        super().__init__(*args, directory=output_dir, **kwargs)

    def do_GET(self):
        if self.path == "/api/overview":
            self.send_json_response(self.watcher.get_overview_json())
        elif self.path == "/api/alerts":
            self.send_json_response(self.watcher.get_alerts_json())
        elif self.path == "/api/health":
            self.send_json_response(json.dumps({"status": "ok"}))
        else:
            super().do_GET()

    def send_json_response(self, data: Optional[str]):
        if data is None:
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error": "no data"}')
        else:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(data.encode("utf-8"))

    def log_message(self, format, *args):
        """只记录错误，不记录正常请求"""
        if args[1] != "200":
            super().log_message(format, *args)


def cmd_serve(args: argparse.Namespace) -> int:
    """
    实现 serve 子命令
    启动本地HTTP服务器托管生成的HTML报告，支持动态刷新数据
    """
    data_dir = Path(args.data_dir)
    output_dir = Path(args.output_dir)
    port = args.port
    auto_reload = args.auto_reload

    # 创建输出目录
    output_dir.mkdir(parents=True, exist_ok=True)

    # 初始化数据监视器
    watcher = SPCDataWatcher(data_dir, output_dir, window_size=args.window_size)

    # 初始加载数据
    print(f"正在加载数据目录：{data_dir}")
    watcher.last_modified = 0  # 强制重新加载
    metrics, overview = watcher.load_data()

    if metrics is None or overview is None:
        print("警告：未找到数据文件，服务器将以空数据模式启动", file=sys.stderr)
    else:
        # 设置watcher的metrics和overview
        watcher.metrics = metrics
        watcher.overview = overview
        print(f"已加载 {len(metrics)} 条记录")
        # 生成初始报告
        print("正在生成初始HTML报告...")
        watcher.regenerate_reports()
        print("报告已生成")

    # 设置处理器的watcher
    SPCHandler.watcher = watcher

    # 启动HTTP服务器
    server_address = ("", port)
    httpd = HTTPServer(server_address, SPCHandler)

    # 自动重载线程
    reload_thread: Optional[threading.Thread] = None
    if auto_reload:
        if WATCHDOG_AVAILABLE:
            # 使用watchdog监控文件变化
            class DataFileHandler(FileSystemEventHandler):
                def on_modified(self, event):
                    if not event.is_directory and event.path.endswith(".csv"):
                        print(f"\n检测到数据文件变化：{event.path}")
                        watcher.reload_if_changed()
                        watcher.regenerate_reports()
                        print("报告已自动更新")

            observer = Observer()
            event_handler = DataFileHandler()
            observer.schedule(event_handler, str(data_dir), recursive=False)
            observer.start()
            reload_thread = observer
        else:
            # 简单轮询方式
            def poll_for_changes():
                while True:
                    time.sleep(5)
                    if watcher.reload_if_changed():
                        print(f"\n检测到数据文件变化，正在重新生成报告...")
                        watcher.regenerate_reports()
                        print("报告已自动更新")

            poll_thread = threading.Thread(target=poll_for_changes, daemon=True)
            poll_thread.start()
            reload_thread = poll_thread

    url = f"http://localhost:{port}"
    print(f"\n院感SPC监控面板服务器已启动")
    print(f"访问地址：{url}")
    print(f"数据目录：{data_dir}")
    print(f"输出目录：{output_dir}")
    print(f"自动重载：{'开启' if auto_reload else '关闭'}")
    print(f"\n按 Ctrl+C 停止服务器")
    print(f"\nAPI端点：")
    print(f"  {url}/api/overview - 获取SPC分析概览JSON")
    print(f"  {url}/api/alerts - 获取告警JSON")
    print(f"  {url}/api/health - 健康检查")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n正在停止服务器...")
        if reload_thread and hasattr(reload_thread, 'stop'):
            reload_thread.stop()
        elif reload_thread:
            # 对于线程，设置停止标志
            pass
        httpd.shutdown()
        print("服务器已停止")
        return 0

    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="infection-spc-monitor",
        description="院感SPC监控面板：统计过程控制X-bar/S控制图监控工具"
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # generate-data 子命令
    gen_parser = subparsers.add_parser(
        "generate-data",
        help="生成合成院感指标数据（含可选漂移/暴发注入）"
    )
    gen_parser.add_argument(
        "--departments", "-d",
        nargs="+",
        help="科室列表，格式：code:name:category（默认使用预定义8个科室）"
    )
    gen_parser.add_argument(
        "--months", "-m",
        type=int,
        default=12,
        help="生成月份数（默认12）"
    )
    gen_parser.add_argument(
        "--start-year",
        type=int,
        default=2024,
        help="起始年份（默认2024）"
    )
    gen_parser.add_argument(
        "--start-month",
        type=int,
        default=1,
        help="起始月份（默认1）"
    )
    gen_parser.add_argument(
        "--output", "-o",
        type=str,
        default="data/metrics.csv",
        help="输出CSV路径（默认 data/metrics.csv）"
    )
    gen_parser.add_argument(
        "--inject-drift",
        nargs="+",
        help="注入均值漂移，格式：科室名:百分比[:UTI|CLABSI|VAP]"
    )
    gen_parser.add_argument(
        "--inject-outbreak",
        nargs="+",
        help="注入暴发，格式：科室名:起始月:持续月[:倍数[:UTI|CLABSI|VAP]]"
    )
    gen_parser.add_argument(
        "--seed", "-s",
        type=int,
        default=None,
        help="随机种子（用于复现）"
    )

    # analyze 子命令
    analyze_parser = subparsers.add_parser(
        "analyze",
        help="读取CSV数据运行SPC分析，输出文本摘要和CSV告警清单"
    )
    analyze_parser.add_argument(
        "--input", "-i",
        type=str,
        required=True,
        help="输入CSV文件路径"
    )
    analyze_parser.add_argument(
        "--department",
        type=str,
        default=None,
        help="指定单个科室（默认分析所有）"
    )
    analyze_parser.add_argument(
        "--metric-type",
        type=str,
        choices=["UTI", "CLABSI", "VAP"],
        default=None,
        help="指定感染类型（默认 UTI/CLABSI/VAP 全部）"
    )
    analyze_parser.add_argument(
        "--output-report",
        type=str,
        default=None,
        help="文本报告输出路径"
    )
    analyze_parser.add_argument(
        "--output-alerts",
        type=str,
        default=None,
        help="告警CSV输出路径"
    )
    analyze_parser.add_argument(
        "--window-size", "-w",
        type=int,
        default=5,
        help="控制图窗口大小（默认5）"
    )

    # export-viz 子命令
    export_parser = subparsers.add_parser(
        "export-viz",
        help="调用可视化模块生成HTML控制图并保存"
    )
    export_parser.add_argument(
        "--input", "-i",
        type=str,
        required=True,
        help="输入CSV文件路径"
    )
    export_parser.add_argument(
        "--output-dir", "-o",
        type=str,
        default="output/",
        help="HTML输出目录（默认 output/）"
    )
    export_parser.add_argument(
        "--department",
        type=str,
        default=None,
        help="指定单个科室（默认所有）"
    )
    export_parser.add_argument(
        "--metric-type",
        type=str,
        choices=["UTI", "CLABSI", "VAP"],
        default=None,
        help="指定感染类型（默认所有）"
    )
    export_parser.add_argument(
        "--window-size", "-w",
        type=int,
        default=5,
        help="控制图窗口大小（默认5）"
    )

    # serve 子命令
    serve_parser = subparsers.add_parser(
        "serve",
        help="启动本地HTTP服务器托管生成的HTML报告，支持动态刷新数据"
    )
    serve_parser.add_argument(
        "--port", "-p",
        type=int,
        default=8080,
        help="HTTP服务器端口（默认8080）"
    )
    serve_parser.add_argument(
        "--data-dir", "-d",
        type=str,
        default="data/",
        help="数据目录路径（默认 data/）"
    )
    serve_parser.add_argument(
        "--output-dir", "-o",
        type=str,
        default="output/",
        help="HTML输出目录（默认 output/）"
    )
    serve_parser.add_argument(
        "--auto-reload",
        action="store_true",
        help="数据文件变化时自动重新生成报告"
    )
    serve_parser.add_argument(
        "--window-size", "-w",
        type=int,
        default=5,
        help="控制图窗口大小（默认5）"
    )

    args = parser.parse_args(argv)

    if args.command == "generate-data":
        return cmd_generate_data(args)
    elif args.command == "analyze":
        return cmd_analyze(args)
    elif args.command == "export-viz":
        return cmd_export_viz(args)
    elif args.command == "serve":
        return cmd_serve(args)
    elif args.command is None:
        parser.print_help()
        return 0
    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main())