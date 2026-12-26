"""自我測試：不監聽鍵盤，播放全部音效並回報延遲參數（main.py --selftest）。"""

from __future__ import annotations

import time

import numpy as np

import library
import sampler
import soundbank as sg
from audio_engine import BLOCKSIZE, AudioEngine
from key_tap import secure_input_enabled
from player import KeyKind, SwitchPlayer


def run_selftest() -> None:
    print(f"recorded profiles    : {sampler.load_profiles()}")
    engine = AudioEngine()
    engine.start()
    lib = library.SoundLibrary()
    cfg = library.load_config()
    cfg.update(muted=False, keys={})
    player = SwitchPlayer(engine, cfg, lib)
    print(f"audio output latency : {engine.output_latency_ms:.1f} ms")
    print(f"block size           : {BLOCKSIZE} ({BLOCKSIZE / sg.SAMPLE_RATE * 1000:.2f} ms)")
    print(f"secure input now     : {secure_input_enabled()}")

    # 量測 trigger() 本身的耗時（分類→挑樣本→重取樣→排入混音器）
    cost = []
    for _ in range(200):
        t0 = time.perf_counter()
        player.trigger(KeyKind.NORMAL, keycode=0)
        cost.append(time.perf_counter() - t0)
        engine._pending.clear()
    print(f"trigger() cost       : avg {np.mean(cost) * 1e6:.0f} µs, max {np.max(cost) * 1e6:.0f} µs")

    seq = [KeyKind.NORMAL] * 6 + [KeyKind.SPACE, KeyKind.NORMAL, KeyKind.NORMAL,
                                  KeyKind.BACKSPACE, KeyKind.MODIFIER, KeyKind.ENTER]
    for prof, label in sg.PROFILES.items():
        print(f"playing {prof} ({label}) ...")
        cfg["profile"] = prof
        for k in seq:
            player.trigger(k)
            time.sleep(0.07)
            player.trigger(k, up=True)
            time.sleep(0.06)
        time.sleep(0.4)

    print("polyphony: 20 keys @ 25ms interval (rec:blue)")
    cfg["profile"] = "rec:blue"
    for _ in range(20):
        player.trigger(KeyKind.NORMAL)
        time.sleep(0.025)
        player.trigger(KeyKind.NORMAL, up=True)
    time.sleep(0.4)
    engine.stop()
    print("selftest done")
