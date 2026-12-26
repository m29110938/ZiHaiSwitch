"""發版工具。

    .venv/bin/python tools/release.py keygen   # 第一次：產生更新簽章金鑰（私鑰只存在本機）
    .venv/bin/python tools/release.py build    # 測試 → 打包 Apple 晶片與 Intel 兩版 → zip → 簽章，輸出到 dist/
    .venv/bin/python tools/release.py publish  # 把 dist/ 的版本發佈成 GitHub Release（需要 gh 已登入）
    .venv/bin/python tools/release.py ship     # build ＋ publish 一次完成

打包前要先執行一次 tools/build_env.py 建立打包環境。

發佈前會檢查：程式碼已 commit 並 push、dist/ 的版本與簽章正確、該版本的 tag 還不存在。

私鑰位置：~/.zihaiswitch/update_signing.key（權限 600，絕不能進 git 或分享）。
私鑰遺失 = 舊版使用者再也無法自動更新；請另外備份到安全的地方。
"""

from __future__ import annotations

import argparse
import hashlib
import os
import plistlib
import re
import secrets
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import build_env  # noqa: E402
import ed25519  # noqa: E402
import updater  # noqa: E402
import version as V  # noqa: E402

KEY_PATH = Path.home() / ".zihaiswitch" / "update_signing.key"
DIST = ROOT / "dist"
BUILD = ROOT / "build"
ARCHS = tuple(build_env.PYTHONS)
DISPLAY_NAMES = {"en": "ZiHaiSwitch", "zh_TW": "自嗨軸"}


def run(cmd: list[str], **kw) -> None:
    print("$", " ".join(cmd))
    subprocess.run(cmd, check=True, **kw)


# ---------------------------------------------------------------- keygen
def keygen() -> None:
    if KEY_PATH.exists():
        sk = bytes.fromhex(KEY_PATH.read_text().strip())
        print(f"金鑰已存在：{KEY_PATH}")
    else:
        KEY_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        sk = secrets.token_bytes(32)
        fd = os.open(KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(sk.hex())
        print(f"已產生私鑰：{KEY_PATH}（請備份，勿外流）")
    pk = ed25519.public_key(sk).hex()
    vf = ROOT / "version.py"
    text = re.sub(r'UPDATE_PUBLIC_KEY = "[0-9a-f]*"', f'UPDATE_PUBLIC_KEY = "{pk}"', vf.read_text())
    vf.write_text(text)
    print(f"公鑰已寫入 version.py：{pk}")


# ---------------------------------------------------------------- build
def changelog_section(ver: str) -> str:
    text = (ROOT / "CHANGELOG.md").read_text("utf-8")
    m = re.search(rf"^## v?{re.escape(ver)}\b.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else ""


def build() -> None:
    if not KEY_PATH.exists():
        sys.exit("找不到簽章私鑰，請先執行 keygen")
    sk = bytes.fromhex(KEY_PATH.read_text().strip())
    if ed25519.public_key(sk).hex() != V.UPDATE_PUBLIC_KEY:
        sys.exit("私鑰與 version.py 的公鑰不符")
    notes = changelog_section(V.VERSION)
    if not notes:
        sys.exit(f"CHANGELOG.md 沒有 v{V.VERSION} 的段落")

    missing = [a for a in ARCHS if not build_env.ready(a)]
    if missing:
        sys.exit(f"還沒有 {'、'.join(missing)} 的打包環境，請先執行 tools/build_env.py")
    with ThreadPoolExecutor() as pool:  # 兩種架構都要通過測試
        list(pool.map(lambda a: run([*build_env.command(a), "-m", "unittest", "-q"], cwd=ROOT), ARCHS))

    shutil.rmtree(BUILD, ignore_errors=True)
    shutil.rmtree(DIST, ignore_errors=True)
    with ThreadPoolExecutor() as pool:
        zips = list(pool.map(lambda a: build_arch(a, sk), ARCHS))
    (DIST / "release-notes.md").write_text(notes + "\n", "utf-8")
    print("\n完成：")
    for z in zips:
        print(f"  {z}（{z.stat().st_size / 1024 / 1024:.1f} MB）")


def zip_path(arch: str) -> Path:
    return DIST / f"ZiHaiSwitch-{V.VERSION}-macos-{arch}.zip"


def app_path(arch: str) -> Path:
    return DIST / arch / "ZiHaiSwitch.app"


def build_arch(arch: str, sk: bytes) -> Path:
    work = BUILD / arch
    run([*build_env.command(arch), "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--log-level", "WARN",
         "--name", "ZiHaiSwitch",
         "--icon", str(ROOT / "assets/icons/AppIcon.icns"),
         "--osx-bundle-identifier", V.BUNDLE_ID,
         "--add-data", f"{ROOT / 'assets/profiles'}:assets/profiles",
         "--add-data", f"{ROOT / 'assets/icons'}:assets/icons",
         # 輕量化：排除用不到的大型套件
         "--exclude-module", "scipy", "--exclude-module", "tkinter",
         "--exclude-module", "unittest", "--exclude-module", "pydoc",
         "--distpath", str(DIST / arch), "--workpath", str(work), "--specpath", str(work),
         str(ROOT / "main.py")],
        cwd=ROOT, env={**os.environ, "PYINSTALLER_CONFIG_DIR": str(work / "cache")})  # 兩個架構的快取分開

    app = app_path(arch)
    plist_path = app / "Contents" / "Info.plist"
    info = plistlib.loads(plist_path.read_bytes())
    info.update({
        "CFBundleName": "ZiHaiSwitch",
        "CFBundleDisplayName": "ZiHaiSwitch",
        "CFBundleShortVersionString": V.VERSION,
        "CFBundleVersion": V.VERSION,
        "CFBundleDevelopmentRegion": "en",   # 系統語言不是中文就用英文
        "CFBundleLocalizations": list(DISPLAY_NAMES),
        "LSUIElement": True,                 # 不在 Dock 顯示
        "LSMinimumSystemVersion": build_env.MIN_MACOS,
        "NSHumanReadableCopyright": "ZiHaiSwitch",
    })
    plist_path.write_bytes(plistlib.dumps(info))
    for lang, name in DISPLAY_NAMES.items():
        d = app / "Contents" / "Resources" / f"{lang}.lproj"
        d.mkdir(exist_ok=True)
        (d / "InfoPlist.strings").write_bytes(plistlib.dumps({"CFBundleDisplayName": name}))
    # 改過 Info.plist 必須重新簽章（ad-hoc）
    run(["/usr/bin/codesign", "--force", "--deep", "--sign", "-", str(app)])
    run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)])
    check_binaries(app, arch)

    zpath = zip_path(arch)
    run(["/usr/bin/ditto", "-c", "-k", "--keepParent", str(app), str(zpath)])
    digest = hashlib.sha256(zpath.read_bytes()).hexdigest()
    sig = ed25519.sign(sk, updater.signed_message(V.VERSION, arch, digest)).hex()
    Path(str(zpath) + ".sig").write_text(sig + "\n")
    return zpath


def check_binaries(app: Path, arch: str) -> None:
    """每個執行檔都要包含目標架構，而且能在宣稱的最低 macOS 版本執行。"""
    limit = tuple(int(n) for n in build_env.MIN_MACOS.split("."))
    count = 0
    for f in app.rglob("*"):
        if f.is_symlink() or not f.is_file() or f.open("rb").read(4) not in _MACHO:
            continue
        count += 1
        if arch not in _out(["/usr/bin/lipo", "-archs", str(f)]).split():
            sys.exit(f"{f.name} 不是 {arch}")
        text = _out(["/usr/bin/vtool", "-arch", arch, "-show-build", str(f)])
        m = re.search(r"^\s*(?:minos|version) (\d+)\.(\d+)", text, re.M)
        if not m or (int(m[1]), int(m[2])) > limit:
            sys.exit(f"{f.name} 需要 macOS {m[1] + '.' + m[2] if m else '？'}，超過宣稱的 {build_env.MIN_MACOS}")
    if not count:
        sys.exit("App 裡找不到執行檔")
    print(f"[{arch}] {count} 個執行檔都支援 macOS {build_env.MIN_MACOS}")


_MACHO = {bytes.fromhex(h) for h in ("cffaedfe", "cefaedfe", "cafebabe", "cafebabf")}


def sync_obsidian() -> None:
    """同步 Obsidian 筆記（有設定資料夾才做；失敗不影響發版）。"""
    try:
        import obsidian_sync
        note = obsidian_sync.sync()
        print(f"Obsidian 筆記已同步：{note}" if note else "Obsidian：未設定資料夾，略過（tools/obsidian_sync.py --dir ...）")
    except Exception as e:  # noqa: BLE001
        print(f"Obsidian 同步失敗（不影響發版）：{e}")


# ---------------------------------------------------------------- publish
def _out(cmd: list[str]) -> str:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True).stdout.strip()


def publish() -> None:
    ver, tag = V.VERSION, f"v{V.VERSION}"
    notes = DIST / "release-notes.md"
    if not shutil.which("gh"):
        sys.exit("找不到 gh（GitHub CLI），請先安裝並 gh auth login")

    # 1. dist/ 是這個版本、兩種架構都有、簽章對得上內建公鑰
    files, digests = [], {}
    for arch in ARCHS:
        zpath = zip_path(arch)
        spath = Path(str(zpath) + ".sig")
        for f in (zpath, spath, notes):
            if not f.is_file():
                sys.exit(f"缺少 {f.name}，請先執行 build")
        info = plistlib.loads((app_path(arch) / "Contents" / "Info.plist").read_bytes())
        if info.get("CFBundleShortVersionString") != ver:
            sys.exit(f"dist/ 的 App 版本是 {info.get('CFBundleShortVersionString')}，不是 {ver}，請重新 build")
        digests[arch] = hashlib.sha256(zpath.read_bytes()).hexdigest()
        sig = bytes.fromhex(spath.read_text().strip())
        if not ed25519.verify(bytes.fromhex(V.UPDATE_PUBLIC_KEY), updater.signed_message(ver, arch, digests[arch]), sig):
            sys.exit(f"{arch} 簽章驗證失敗，停止發佈")
        files += [str(zpath), str(spath)]

    # 2. 程式碼已 commit 並 push（Release 的 tag 要指向 GitHub 上看得到的那一版）
    if _out(["git", "status", "--porcelain"]):
        sys.exit("還有沒 commit 的修改，請先 commit 並 push")
    subprocess.run(["git", "fetch", "-q", "origin"], cwd=ROOT, check=True)
    head = _out(["git", "rev-parse", "HEAD"])
    if head != _out(["git", "rev-parse", "origin/main"]):
        sys.exit("本機與 GitHub 的 main 不一致，請先 push")

    # 3. 這個版本還沒發佈過
    if subprocess.run(["gh", "release", "view", tag, "-R", V.UPDATE_REPO],
                      capture_output=True).returncode == 0:
        sys.exit(f"{tag} 已經發佈過了；要發新版請先改 version.py 的 VERSION")

    run(["gh", "release", "create", tag, *files, "-R", V.UPDATE_REPO,
         "--target", head, "--title", tag, "--notes-file", str(notes)])
    subprocess.run(["git", "fetch", "-q", "--tags", "origin"], cwd=ROOT)

    # 4. 用 App 的更新流程確認兩種架構都抓得到、下載回來的檔案一模一樣
    for arch in ARCHS:
        rel = updater.latest_release(arch)
        got = hashlib.sha256(updater._get(rel.zip_url, updater.MAX_ZIP_BYTES)).hexdigest() if rel.zip_url else ""
        if rel.version != ver or not rel.sig_url or got != digests[arch]:
            sys.exit(f"已建立 {tag}，但 {arch} 驗證不符（最新版 {rel.version}），請到 GitHub 檢查")
    print(f"\n已發佈 {tag}：{rel.page_url}")
    print("  檢查更新抓得到這個版本，兩種架構的下載檔案都與本機一致")
    sync_obsidian()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["keygen", "build", "publish", "ship"])
    a = ap.parse_args()
    if a.cmd == "keygen":
        keygen()
    elif a.cmd == "build":
        build()
    elif a.cmd == "publish":
        publish()
    else:
        build()
        publish()
