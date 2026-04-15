"""
测试CLI serve子命令
"""
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest


def find_free_port():
    """获取一个可用端口"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return s.getsockname()[1]


def wait_for_server(port, timeout=10):
    """等待服务器启动"""
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.create_connection(("localhost", port), timeout=1):
                return True
        except (ConnectionRefusedError, OSError):
            time.sleep(0.5)
    return False


def kill_process_tree(pid):
    """杀死进程树"""
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass


class TestServeCommand:
    """测试serve子命令"""

    def test_serve_help(self):
        """验证serve --help输出"""
        result = subprocess.run(
            [sys.executable, "-m", "src.cli", "serve", "--help"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            cwd=Path(__file__).parent.parent
        )
        assert result.returncode == 0
        assert "--port" in result.stdout
        assert "--data-dir" in result.stdout
        assert "--output-dir" in result.stdout
        assert "--auto-reload" in result.stdout

    def test_serve_start_and_stop(self):
        """测试服务器启动和关闭"""
        port = find_free_port()
        data_dir = Path(__file__).parent.parent / "data"

        # 启动服务器（后台运行）
        proc = subprocess.Popen(
            [sys.executable, "-m", "src.cli", "serve",
             "--port", str(port),
             "--data-dir", str(data_dir)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=Path(__file__).parent.parent
        )

        try:
            # 等待服务器启动
            assert wait_for_server(port, timeout=15), "服务器启动超时"

            # 测试健康检查端点
            import urllib.request
            response = urllib.request.urlopen(f"http://localhost:{port}/api/health", timeout=5)
            data = json.loads(response.read().decode("utf-8"))
            assert data["status"] == "ok"

        finally:
            # 关闭服务器
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    def test_serve_api_overview(self):
        """测试/api/overview端点"""
        port = find_free_port()
        data_dir = Path(__file__).parent.parent / "data"

        proc = subprocess.Popen(
            [sys.executable, "-m", "src.cli", "serve",
             "--port", str(port),
             "--data-dir", str(data_dir)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=Path(__file__).parent.parent
        )

        try:
            assert wait_for_server(port, timeout=15), "服务器启动超时"

            import urllib.request
            response = urllib.request.urlopen(f"http://localhost:{port}/api/overview", timeout=5)
            data = json.loads(response.read().decode("utf-8"))

            # 验证响应结构
            assert "stats" in data or "departments" in data or "error" in data

        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    def test_serve_api_alerts(self):
        """测试/api/alerts端点"""
        port = find_free_port()
        data_dir = Path(__file__).parent.parent / "data"

        proc = subprocess.Popen(
            [sys.executable, "-m", "src.cli", "serve",
             "--port", str(port),
             "--data-dir", str(data_dir)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=Path(__file__).parent.parent
        )

        try:
            assert wait_for_server(port, timeout=15), "服务器启动超时"

            import urllib.request
            response = urllib.request.urlopen(f"http://localhost:{port}/api/alerts", timeout=5)
            data = json.loads(response.read().decode("utf-8"))

            # 验证响应结构
            assert "alerts" in data or "error" in data

        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    def test_serve_static_files(self):
        """测试静态文件服务"""
        port = find_free_port()
        data_dir = Path(__file__).parent.parent / "data"

        proc = subprocess.Popen(
            [sys.executable, "-m", "src.cli", "serve",
             "--port", str(port),
             "--data-dir", str(data_dir)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=Path(__file__).parent.parent
        )

        try:
            assert wait_for_server(port, timeout=15), "服务器启动超时"

            import urllib.request
            # 尝试访问一个已知存在的文件
            # 先检查output目录是否已有文件
            output_dir = Path(__file__).parent.parent / "output"
            if output_dir.exists():
                html_files = list(output_dir.glob("*.html"))
                if html_files:
                    # 访问存在的文件
                    filename = html_files[0].name
                    response = urllib.request.urlopen(
                        f"http://localhost:{port}/{filename}", timeout=5
                    )
                    content = response.read().decode("utf-8")
                    assert len(content) > 0
            else:
                # output目录不存在，检查服务器是否正常运行
                response = urllib.request.urlopen(f"http://localhost:{port}/api/health", timeout=5)
                assert response.status == 200

        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    def test_serve_auto_reload_flag(self):
        """测试auto-reload参数解析"""
        result = subprocess.run(
            [sys.executable, "-m", "src.cli", "serve", "--help"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            cwd=Path(__file__).parent.parent
        )
        assert result.returncode == 0
        # auto-reload应该是一个标志，不需要值
        assert "--auto-reload" in result.stdout


if __name__ == "__main__":
    pytest.main([__file__, "-v"])