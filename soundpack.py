"""音效包（.zihaisound）匯出與匯入：把自己的音效打包成一個檔案分享給別人。

格式：zip，內含 pack.json {"format": 1, "type": "profile"|"sound", "label": 名稱} 與 WAV。
    profile  一整組音效，<kind>_<nn>.wav（kind 與 sampler 的軸體資料夾相同）
    sound    單一音效，sound_00.wav

匯出不含原始錄音（可能錄到旁邊的說話聲）。匯入的檔案來源不可信：不解壓到磁碟，只讀檔名符合規則的項目，
限制數量與大小，WAV 逐一解析檢查後才重新寫檔；全部通過才會建立。
"""

from __future__ import annotations

import json
import re
import time
import zipfile
import zlib
from pathlib import Path

import numpy as np

from i18n import t
import library
import sampler
import soundbank as sg
import wavio

EXT = "zihaisound"
MAX_FILE = 50 * 1024 * 1024       # 音效包本身
MAX_TOTAL = 50 * 1024 * 1024      # 解壓後總量
MAX_ENTRY = 4 * 1024 * 1024
MAX_ENTRIES = 200
MAX_SECONDS = 5
MAX_LABEL = 40
_WAV_NAME = re.compile(r"([a-z_]+)_(\d{2})\.wav")


class PackError(ValueError):
    pass


def exportable(lib: library.SoundLibrary) -> list[tuple[str, str]]:
    """可以匯出的音效：自己從錄音建立的，以及匯入的。"""
    return sampler.user_profiles() + lib.user_options()


# ---------------------------------------------------------------- 匯出
def export_pack(sid: str, label: str, dest: str | Path) -> None:
    if sid.startswith("user:"):
        kind, files = "sound", {"sound_00.wav": sg.get_bank(sid)["normal"][0]}
    else:
        kind = "profile"
        files = {f"{k}_{i:02d}.wav": s for k, samples in sg.get_bank(sid).items() for i, s in enumerate(samples)}
    dest = Path(dest)
    tmp = dest.with_name(dest.name + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("pack.json", json.dumps({"format": 1, "type": kind, "label": label}, ensure_ascii=False))
            for name, s in files.items():
                z.writestr(name, wavio.wav_bytes(sg.SAMPLE_RATE, s, pcm16=True))
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------- 匯入
def _entry(z: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
    if info.file_size > MAX_ENTRY:
        raise PackError(t("音效包內容異常"))
    with z.open(info) as f:
        data = f.read(MAX_ENTRY + 1)  # 不相信標示的大小
    if len(data) > MAX_ENTRY:
        raise PackError(t("音效包內容異常"))
    return data


def _sample(data: bytes) -> np.ndarray:
    sr, x = wavio.parse_wav(data)
    if sr != sg.SAMPLE_RATE or x.ndim != 1 or not 0 < len(x) <= MAX_SECONDS * sr or not np.isfinite(x).all():
        raise PackError(t("音效包內容異常"))
    return np.clip(x, -1.0, 1.0).astype(np.float32)


def read_pack(path: str | Path) -> tuple[str, str, dict[str, list[np.ndarray]]]:
    """讀取並檢查音效包，回傳（類型、名稱、{kind: 樣本}）。有任何不對就拋 PackError。"""
    path = Path(path)
    try:
        if path.stat().st_size > MAX_FILE:
            raise PackError(t("音效包太大"))
        with zipfile.ZipFile(path) as z:
            infos = z.infolist()
            if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_TOTAL:
                raise PackError(t("音效包內容異常"))
            meta = json.loads(_entry(z, z.getinfo("pack.json")))
            if not isinstance(meta, dict) or meta.get("type") not in ("profile", "sound"):
                raise PackError(t("音效包內容異常"))
            if meta.get("format") != 1:
                raise PackError(t("這個音效包需要較新版本的程式"))
            allowed = {"sound"} if meta["type"] == "sound" else set(sampler.ALL_KINDS)
            bank: dict[str, list[np.ndarray]] = {}
            for info in sorted(infos, key=lambda i: i.filename):
                m = _WAV_NAME.fullmatch(info.filename)
                if m and m.group(1) in allowed:
                    bank.setdefault(m.group(1), []).append(_sample(_entry(z, info)))
    except PackError:
        raise
    except (OSError, ValueError, KeyError, RuntimeError, NotImplementedError, RecursionError,
            zipfile.BadZipFile, zlib.error, EOFError) as e:
        raise PackError(t("這不是有效的音效包")) from e
    need = ["sound"] if meta["type"] == "sound" else sampler.ALL_KINDS[:10]
    if not all(k in bank for k in need):
        raise PackError(t("音效包缺少必要的聲音"))
    label = "".join(c for c in str(meta.get("label", "")) if c.isprintable()).strip()[:MAX_LABEL]
    return meta["type"], label or t("音效包"), bank


def import_pack(path: str | Path) -> str:
    """匯入音效包，回傳新音效的 ID。呼叫端要重新載入音效庫。"""
    kind, label, bank = read_pack(path)
    if kind == "sound":
        return library.add_sound(bank["sound"][0], label, label)
    name = f"my_{int(time.time() * 1000):x}"
    sampler.save_profile(name, label, bank, [{"file": Path(path).name, "license": "匯入的音效包"}],
                         order=500, bundled=False)
    return f"rec:{name}"
