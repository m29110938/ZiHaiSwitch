"""按鍵分類與播放控制：依按鍵類型、每鍵自訂挑選音效，加上隨機音高與音量。"""

from __future__ import annotations

import random
import threading
from enum import Enum

import numpy as np

import library
import soundbank as sg
from audio_engine import AudioEngine, volume_to_gain


class KeyKind(Enum):
    NORMAL = "normal"
    SPACE = "space"
    ENTER = "enter"
    BACKSPACE = "backspace"
    MODIFIER = "modifier"


# macOS 虛擬鍵碼（只用來分類，不轉成字元）
_KC_ENTER = {36, 76}          # Return、Keypad Enter
_KC_SPACE = {49}
_KC_BACKSPACE = {51, 117}     # Delete、Forward Delete
_KC_MODIFIER = {54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 179}  # cmd/shift/caps/opt/ctrl/fn/globe


def classify(keycode: int) -> KeyKind:
    if keycode in _KC_ENTER:
        return KeyKind.ENTER
    if keycode in _KC_SPACE:
        return KeyKind.SPACE
    if keycode in _KC_BACKSPACE:
        return KeyKind.BACKSPACE
    if keycode in _KC_MODIFIER:
        return KeyKind.MODIFIER
    return KeyKind.NORMAL


class SwitchPlayer:
    def __init__(self, engine: AudioEngine, cfg: dict, lib: library.SoundLibrary):
        self.engine = engine
        self.cfg = cfg
        self.lib = lib
        self.trial = None  # 「從錄音建立音效」編輯中的音效：設定時所有鍵暫時改播它
        for p in sg.PROFILES:  # 啟動時預先合成並快取全部軸體
            sg.get_bank(p)
        self.engine.master = volume_to_gain(cfg["volume"])

    def _default_samples(self, kind: KeyKind, up: bool) -> list[np.ndarray]:
        bank = sg.get_bank(self.cfg["profile"])
        name = kind.value
        if name == "enter" and self.cfg["bell"] and "enter_bell" in bank:
            name = "enter_bell"
        return bank[f"{name}_up" if up else name]

    def _samples(self, kind: KeyKind, up: bool, keycode: int | None):
        """回傳要播放的樣本變體；None 表示這個鍵被設成無聲。"""
        trial = self.trial
        if trial is not None:
            return trial.get(f"{kind.value}_up" if up else kind.value)
        if keycode is not None:
            override = self.cfg["keys"].get(str(keycode))
            if override:
                sid = override.get("up" if up else "down", "default")
                if sid == "none":
                    return None
                if sid != "default":
                    found = self.lib.samples(sid, up)
                    if found:
                        return found
        return self._default_samples(kind, up)

    def trigger(self, kind: KeyKind, up: bool = False, keycode: int | None = None) -> None:
        if self.cfg["muted"]:
            return
        samples = self._samples(kind, up, keycode)
        if not samples:
            return
        jitter = random.uniform(0.97, 1.03)   # Pitch Jitter ±3%
        gain = random.uniform(0.85, 1.0)      # 音量微調
        self.engine.play(random.choice(samples), gain=gain, pitch=jitter)

    def preview(self, keycode: int) -> None:
        """設定視窗試聽：按下 → 90ms 後放開（不受靜音影響）。"""
        kind = classify(keycode)
        for up, delay in ((False, 0.0), (True, 0.09)):
            samples = self._samples(kind, up, keycode)
            if samples:
                s = random.choice(samples)
                threading.Timer(delay, self.engine.play, args=(s,)).start()
