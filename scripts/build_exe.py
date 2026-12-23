#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
长龙航空 · 智能大盘与航网规划助手 (一键 PyInstaller 封包脚本)
GitHub: https://github.com/eureka-wu/clairline

执行本脚本将生成无需 Python/Node.js 环境的单文件绿色版桌面程序：
dist/长龙航空畅飞助手.exe
"""

import os
import re
import sys
import shutil
import subprocess
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
ROUTES_SEED = ROOT_DIR / "backend" / "data" / "routes_seed.json"

def _resolve_app_version(default: str = "v2.2.5") -> str:
    try:
        server_py = (ROOT_DIR / "backend" / "server.py").read_text(encoding="utf-8")
        m = re.search(r'^APP_VERSION\s*=\s*["\']([^"\']+)["\']', server_py, re.MULTILINE)
        if m:
            return m.group(1).strip()
    except Exception:
        pass
    return default

VERSION = _resolve_app_version()

def build():
    print("=" * 65)
    print(f"[*] 开始构建 长龙航空畅飞助手 {VERSION} (Windows 绿色单文件 Exe)")
    print("[*] GitHub: https://github.com/eureka-wu/clairline")
    print("=" * 65)

    # 0. 仅终止同名当前构建版本进程，避免意外关闭用户正在浏览的其他版本窗口
    try:
        subprocess.run(f"taskkill /F /IM LoongAirHelper-{VERSION}.exe /T", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

    # 1. 始终重新构建最新前端静态产物，杜绝打包进旧版 dist 缓存
    if (ROOT_DIR / "frontend" / "package.json").exists():
        print("[*] 正在执行前端最新构建 (npm run build)...")
        subprocess.run("npm run build", shell=True, cwd=str(ROOT_DIR / "frontend"), check=True)
        print("[+] 前端静态产物构建完成 (frontend/dist)")
    elif not (FRONTEND_DIST / "index.html").exists():
        raise RuntimeError("未检测到 frontend/dist 构建产物！")

    # 2. 检查种子数据
    if not ROUTES_SEED.exists():
        print(f"[!] 警告：未检测到 {ROUTES_SEED}")
    else:
        print("[+] 航网直飞种子数据已就绪")

    # 3. 构造 PyInstaller 命令行 (默认生成英文名 LoongAirHelper-v2.1.1.exe，完美兼容 GitHub Releases)
    icon_path = ASSETS_DIR / "app_icon.ico"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        f"--name=LoongAirHelper-{VERSION}",
        f"--icon={icon_path}",
        "--paths=backend",
        "--paths=.",
        f"--add-data={FRONTEND_DIST};frontend/dist",
        f"--add-data={ROUTES_SEED};backend/data",
    ]

    for fname in ["db.py", "seccard_client.py", "loongair_client.py", "auto_patrol.py", "scheduler.py", "webhook_notifier.py", "server.py"]:
        fpath = ROOT_DIR / "backend" / fname
        if fpath.exists():
            cmd.append(f"--add-data={fpath};backend")
            cmd.append(f"--add-data={fpath};.")

    splash_path = ASSETS_DIR / "splash.png"
    if splash_path.exists():
        cmd.append(f"--splash={splash_path}")

    cmd.extend([
        "--hidden-import=server",
        "--hidden-import=db",
        "--hidden-import=seccard_client",
        "--hidden-import=auto_patrol",
        "--hidden-import=scheduler",
        "--hidden-import=webhook_notifier",
        "--hidden-import=loongair_client",
        "--hidden-import=qrcode",
        "--hidden-import=webview",
        "--hidden-import=webview.platforms.edgechromium",
        "--hidden-import=pythonnet",
        "--hidden-import=clr_loader",
        "--hidden-import=bottle",
        "--hidden-import=requests",
        "--hidden-import=sqlite3",
        "--hidden-import=qrcode",
        "--hidden-import=qrcode.image.pil",
        # 极致瘦身：彻底剔除被误扫描引入的庞大无用 GUI 库与科学计算库
        "--exclude-module=PyQt5",
        "--exclude-module=PyQt6",
        "--exclude-module=PySide2",
        "--exclude-module=PySide6",
        "--exclude-module=tkinter",
        "--exclude-module=matplotlib",
        "--exclude-module=numpy",
        "--exclude-module=pandas",
        "--exclude-module=scipy",
        "--exclude-module=unittest",
        "--exclude-module=pydoc",
        "--exclude-module=pdb",
        "--exclude-module=doctest",
        "--exclude-module=difflib",
        "--exclude-module=test",
        "app_desktop.py"
    ])

    print("\n[*] 正在调用 PyInstaller 封包中 (耗时约 30~50 秒，请稍候)...")
    res = subprocess.run(cmd, cwd=str(ROOT_DIR))
    if res.returncode == 0:
        dist_dir = ROOT_DIR / "dist"
        v2_exe = dist_dir / f"LoongAirHelper-{VERSION}.exe"
        en_exe = dist_dir / "LoongAirHelper.exe"

        # 在 dist 目录下复制一份无版本号别名文件，方便调用
        try:
            if v2_exe.exists():
                shutil.copy2(str(v2_exe), str(en_exe))
        except Exception:
            pass

        # 强制通知 Windows 资源管理器即时刷新图标缓存
        try:
            import ctypes
            ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
        except Exception:
            pass

        size_mb = v2_exe.stat().st_size / (1024 * 1024) if v2_exe.exists() else 0
        print("\n" + "=" * 65)
        print("[SUCCESS] 打包圆满成功！英文标准发布版已就绪于 dist/ 目录：")
        print(f"[FILE 1] {v2_exe}")
        print(f"[FILE 2] {en_exe}")
        print(f"[INFO]   文件体积: {size_mb:.2f} MB")
        print("[TIP]    发布方式：直接将 dist/LoongAirHelper-v2.0.0.exe 上传至 GitHub Releases")
        print("=" * 65)
    else:
        print("[!] 打包过程中发生异常，请检查上方控制台报错。")

if __name__ == "__main__":
    build()
