"""建立打包用的 Python 環境（Apple 晶片與 Intel 各一套，最低支援 macOS 12）。

    python3 tools/build_env.py            # 建立兩套到 .build-env/<架構>/（已存在就略過）
    python3 tools/build_env.py --force    # 重新建立

不能用 Homebrew 的 Python 打包：它是為這台電腦的 macOS 版本編譯的，舊系統會打不開。
這裡用固定版本的 python-build-standalone（核對 SHA-256），相依套件也只選支援 macOS 12 的版本。
Apple 晶片的 Mac 需要有 Rosetta 才能建立 Intel 版。
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_DIR = ROOT / ".build-env"
MIN_MACOS = "12.0"

_BASE = "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/"
_NAME = "cpython-3.14.11%2B20261215-{}-apple-darwin-install_only_stripped.tar.gz"
PYTHONS = {
    "arm64": ("aarch64", "31560ea435133f1f81691492e56a84471e618ce242a835eb87e24c79c57c993c"),
    "x86_64": ("x86_64", "9e108fdb39f20ebcd1e618c3ece8d34e9b98731429e5f81729c867e94604b191"),
}
SDIST_ONLY = ["rumps==0.4.0"]  # 沒有提供 wheel 的純 Python 套件
PACKAGES = ["numpy==2.5.5", "sounddevice==0.5.6", "pyobjc-framework-Quartz==13.0", "pyobjc-framework-Cocoa==13.0",
            "pyobjc-core==13.0", "certifi==2026.10.23", "pyinstaller==6.22.3"]


def python_path(arch: str) -> Path:
    return ENV_DIR / arch / "python" / "bin" / "python3"


def command(arch: str) -> list[str]:
    """用指定架構執行該環境 Python 的指令開頭。"""
    return ["/usr/bin/arch", f"-{arch}", str(python_path(arch))]


def ready(arch: str) -> bool:
    return (ENV_DIR / arch / "ok").is_file()


def create(arch: str) -> None:
    triple, want = PYTHONS[arch]
    d = ENV_DIR / arch
    shutil.rmtree(d, ignore_errors=True)
    wheels = d / "wheels"
    wheels.mkdir(parents=True)
    print(f"[{arch}] 下載 Python…", flush=True)
    with urllib.request.urlopen(_BASE + _NAME.format(triple), timeout=60) as r:
        data = r.read()
    if hashlib.sha256(data).hexdigest() != want:
        raise SystemExit(f"[{arch}] SHA-256 不符，停止")
    tgz = d / "python.tar.gz"
    tgz.write_bytes(data)
    with tarfile.open(tgz) as t:
        t.extractall(d, filter="data")
    tgz.unlink()

    pip = [*command(arch), "-m", "pip", "--disable-pip-version-check"]
    print(f"[{arch}] 安裝套件…", flush=True)
    subprocess.run([*pip, "wheel", "-q", "--no-deps", "-w", str(wheels), *SDIST_ONLY], check=True)
    plat = f"macosx_{MIN_MACOS.replace('.', '_')}_{arch}"
    subprocess.run([*pip, "download", "-q", "--only-binary=:all:", "--platform", plat, "--find-links", str(wheels),
                    "-d", str(wheels), *PACKAGES, *SDIST_ONLY], check=True)
    subprocess.run([*pip, "install", "-q", "--no-index", "--find-links", str(wheels), *PACKAGES, *SDIST_ONLY],
                   check=True)
    shutil.rmtree(wheels)
    (d / "ok").write_text("")
    print(f"[{arch}] 完成", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--arch", choices=list(PYTHONS), action="append")
    a = ap.parse_args()
    for arch in a.arch or PYTHONS:
        if a.force or not ready(arch):
            create(arch)
        else:
            print(f"[{arch}] 已建立")
