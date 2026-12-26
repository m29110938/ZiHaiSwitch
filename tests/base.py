"""共用：把使用者資料夾換成暫存資料夾，測試不會碰到真正的設定。"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import library
import sampler
import soundbank as sg


class SandboxCase(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.dir = Path(td.name)
        for obj, name, value in (
            (library, "APP_DIR", self.dir),
            (library, "SOUND_DIR", self.dir / "sounds"),
            (library, "NAMES_PATH", self.dir / "sounds" / "names.json"),
            (library, "CONFIG_PATH", self.dir / "config.json"),
            (sampler, "PROFILE_DIR", self.dir / "profiles"),
        ):
            p = mock.patch.object(obj, name, value)
            p.start()
            self.addCleanup(p.stop)
        for d in (sg.PROFILES, sg._REGISTERED):
            p = mock.patch.dict(d, clear=True)
            p.start()
            self.addCleanup(p.stop)


def click(seconds=0.05, freq=1500, gain=0.5, seed=0):
    """一聲短促的敲擊。"""
    n = int(sg.SAMPLE_RATE * seconds)
    t = np.arange(n) / sg.SAMPLE_RATE
    noise = np.random.default_rng(seed).normal(0, 0.3, n)
    return (gain * np.exp(-t * 90) * (np.sin(2 * np.pi * freq * t) + noise)).astype(np.float32)


def typing(count=24, gap=0.15):
    """一段打字錄音：大聲（按下）與小聲（放開）交錯。"""
    x = np.random.default_rng(9).normal(0, 1e-4, int(sg.SAMPLE_RATE * (count + 2) * gap)).astype(np.float32)
    for i in range(count):
        c = click(freq=1200 + 60 * (i % 7), gain=0.5 if i % 2 == 0 else 0.15, seed=i)
        at = int(sg.SAMPLE_RATE * gap * (i + 1))
        x[at:at + len(c)] += c
    return x
