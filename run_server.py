# -*- coding: utf-8 -*-
"""
Web 系统一键启动脚本
=========================================================
支持：
  1. 自动检测端口占用（若服务已在运行则直接打开浏览器；若被其他程序占用则自动顺延空闲端口）
  2. 待 FastAPI 服务真正就绪监听后再自动弹出浏览器，彻底避免“127.0.0.1 拒绝连接”
  3. 缺失依赖时给出清晰自动安装引导
"""

import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

os.environ.setdefault("MPMATH_NOGMPY", "1")
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT_DIR)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)


def _ensure_dependencies() -> None:
    missing = []
    for mod, pkg in [
        ("sympy", "sympy"),
        ("fastapi", "fastapi"),
        ("uvicorn", "uvicorn"),
        ("httpx", "httpx"),
        ("docx", "python-docx"),
        ("multipart", "python-multipart"),
    ]:
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        print(f"[提示] 当前 Python ({sys.executable}) 缺少依赖: {', '.join(missing)}")
        print("[提示] 正在自动为你安装所需依赖，请稍候...")
        subprocess.check_call([
            sys.executable, "-m", "pip", "install",
            "-i", "https://pypi.tuna.tsinghua.edu.cn/simple",
            *missing,
        ])


def _is_port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex((host, port)) == 0


def _is_our_service_running(host: str, port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/api/health", timeout=1.2) as resp:
            return resp.status == 200
    except Exception:
        return False


def _open_browser_when_ready(url: str, host: str, port: int) -> None:
    for _ in range(60):
        if _is_port_in_use(host, port):
            time.sleep(0.25)
            webbrowser.open(url)
            return
        time.sleep(0.25)


def main() -> None:
    _ensure_dependencies()
    import uvicorn

    host = "127.0.0.1"
    port = 8000

    if _is_port_in_use(host, port):
        if _is_our_service_running(host, port):
            url = f"http://{host}:{port}"
            print(f"[就绪] 检测到诊断系统已在 {url} 运行中，正在打开浏览器...")
            webbrowser.open(url)
            return
        for cand in range(8001, 8020):
            if not _is_port_in_use(host, cand):
                port = cand
                break

    url = f"http://{host}:{port}"
    print("=" * 68)
    print("  基于大模型的《模拟电子技术》解题诊断与变式练习系统")
    print(f"  Python 环境 : {sys.executable}")
    print(f"  Web 访问地址: {url}  (服务就绪后将自动打开浏览器)")
    print(f"  API 接口文档: {url}/docs")
    print("  提示: 请保持此黑色窗口开启；关闭此窗口即停止本地服务。")
    print("=" * 68)

    if "--no-browser" not in sys.argv:
        threading.Thread(target=_open_browser_when_ready, args=(url, host, port), daemon=True).start()

    uvicorn.run("app.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
