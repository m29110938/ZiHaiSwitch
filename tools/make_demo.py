"""產生 README 的示範影片：8-bit 鍵盤打字，聲音是 App 內建的真實錄音。

    .venv/bin/python tools/make_demo.py    # 需要 ffmpeg

輸出：docs/demo.mp4（有聲）、docs/demo.gif（無聲預覽圖）。固定亂數種子，每次產生的內容相同。
"""

from __future__ import annotations

import random
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import keymap  # noqa: E402
import sampler  # noqa: E402
import soundbank as sg  # noqa: E402
import wavio  # noqa: E402
from player import classify  # noqa: E402

W, H, SCALE, FPS = 320, 180, 4, 30
SR = sg.SAMPLE_RATE

# PICO-8 色盤
NAVY, DARK, WHITE, GREY, SHADE = (29, 43, 83), (18, 26, 52), (255, 241, 232), (194, 195, 199), (95, 87, 79)
RED, YELLOW, BLUE, ORANGE, GREEN = (255, 0, 77), (255, 236, 39), (41, 173, 255), (255, 163, 0), (0, 228, 54)

SCENES = [  # (音效, 標題, 顏色, 打的字)
    ("rec:blue", "BLUE SWITCH", BLUE, "SILENT KEYBOARD?\nNOT ANYMORE."),
    ("rec:brown", "BROWN SWITCH", ORANGE, "SOFT AND TACTILE."),
    ("rec:red", "RED SWITCH", RED, "SMOOTH AND FAST."),
    ("rec:black", "BLACK SWITCH", GREY, "DEEP AND HEAVY."),
    ("rec:typewriter", "TYPEWRITER", YELLOW, "DING!\nTHE END.\n"),
]

# 5×7 點陣字
FONT = {c: rows.split() for c, rows in {
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01111 10000 10000 10000 10000 10000 01111", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01111 10000 10000 10011 10001 10001 01111", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "11111 00100 00100 00100 00100 00100 11111", "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110", "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 11011 10001", "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100", "Z": "11111 00001 00010 00100 01000 10000 11111",
    ".": "00000 00000 00000 00000 00000 01100 01100", "?": "01110 10001 00001 00110 00100 00000 00100",
    "!": "00100 00100 00100 00100 00100 00000 00100",
}.items()}
KEYCODES = {name: kc for row in keymap.ROWS for kc, name, _ in row if kc is not None and len(name) == 1}
KEYCODES |= {" ": 49, "\n": 36, "?": 44, "!": 18}


# ---------------------------------------------------------------- 畫面
def rect(img, x, y, w, h, color):
    img[y:y + h, x:x + w] = color


def text(img, s, x, y, color, scale=1):
    for ch in s:
        for r, row in enumerate(FONT.get(ch, ())):
            for c, bit in enumerate(row):
                if bit == "1":
                    rect(img, x + c * scale, y + r * scale, scale, scale, color)
        x += 6 * scale


def key_rects():
    out, unit, x0, y0 = {}, 18, 25, 77
    for r, row in enumerate(keymap.ROWS[1:]):  # 不畫 F 鍵列
        x = 0.0
        for kc, _, units in row:
            if kc is not None:
                out[kc] = (x0 + round(x * unit), y0 + r * 18, round((x + units) * unit) - round(x * unit) - 2)
            x += units
    return out


KEYS = key_rects()


def draw(title, color, typed, down, cursor):
    img = np.empty((H, W, 3), np.uint8)
    img[:] = NAVY
    text(img, title, 25, 10, color)
    rect(img, 25, 21, 270, 1, color)
    lines = typed.split("\n")[-2:]
    for i, line in enumerate(lines):
        text(img, line, 25, 28 + i * 20, WHITE, 2)
    if cursor:
        rect(img, 25 + len(lines[-1]) * 12, 28 + (len(lines) - 1) * 20, 10, 14, color)
    rect(img, 20, 72, 280, 100, DARK)
    for kc, (x, y, w) in KEYS.items():
        if kc in down:
            rect(img, x, y + 2, w, 13, color)
            rect(img, x, y + 14, w, 1, SHADE)
        else:
            rect(img, x, y, w, 15, SHADE)
            rect(img, x, y, w, 13, GREY)
            rect(img, x + 1, y, w - 2, 11, WHITE)
        name = keymap.NAMES[kc]
        if name in FONT:
            text(img, name, x + (w - 5) // 2, y + (4 if kc in down else 2), NAVY if kc in down else SHADE)
    return img


# ---------------------------------------------------------------- 打字節奏與聲音
def timeline(rng):
    """回傳 [(按下, 放開, keycode, 字元, 場景)] 與每個場景的（開始、結束）。"""
    events, spans, now = [], [], 0.0
    for i, (_, _, _, words) in enumerate(SCENES):
        start = now
        now += 0.6
        for ch in words:
            events.append((now, now + rng.uniform(0.06, 0.09), KEYCODES[ch], ch, i))
            now += rng.uniform(0.09, 0.15) + (0.12 if ch in " .?!\n" else 0)
        now += 1.0 if i < len(SCENES) - 1 else 1.8
        spans.append((start, now))
    return events, spans


def soundtrack(events, total, rng):
    mix = np.zeros(int(total * SR) + SR, np.float32)
    for down, up, kc, _, scene in events:
        bank = sg.get_bank(SCENES[scene][0])
        kind = classify(kc).value
        if kind == "enter" and "enter_bell" in bank:
            kind = "enter_bell"
        for at, name in ((down, kind), (up, f"{kind}_up")):  # 與 App 相同的隨機音高、音量
            s = rng.choice(bank[name])
            pitch = rng.uniform(0.97, 1.03)
            n = int(len(s) / pitch)
            s = np.interp(np.arange(n) * pitch, np.arange(len(s)), s) * rng.uniform(0.85, 1.0)
            i = int(at * SR)
            mix[i:i + n] += s[:len(mix) - i].astype(np.float32)
    return np.tanh(mix[:int(total * SR)])


def main() -> None:
    rng = random.Random(7)
    sampler.PROFILE_DIR = ROOT / "nonexistent"  # 只用內建音效
    sampler.load_profiles()
    events, spans = timeline(rng)
    total = spans[-1][1]
    mp4, gif = ROOT / "docs" / "demo.mp4", ROOT / "docs" / "demo.gif"
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "a.wav"
        wavio.write_wav(wav, SR, soundtrack(events, total, rng), pcm16=True)
        ff = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", "-i", str(wav), "-vf", f"scale={W * SCALE}:{H * SCALE}:flags=neighbor",
             "-c:v", "libx264", "-crf", "20", "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", "-map_metadata", "-1", "-shortest", str(mp4)], stdin=subprocess.PIPE)
        for f in range(int(total * FPS)):
            now = f / FPS
            i = next(i for i, (a, b) in enumerate(spans) if a <= now < b)
            mine = [e for e in events if e[4] == i and e[0] <= now]
            down = {e[2] for e in mine if now < e[1] + 0.02}
            ff.stdin.write(draw(SCENES[i][1], SCENES[i][2], "".join(e[3] for e in mine), down,
                                int(now * 3) % 2 == 0).tobytes())
        ff.stdin.close()
        if ff.wait():
            sys.exit("ffmpeg 失敗")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vf",
                    "fps=15,scale=640:360:flags=neighbor,split[a][b];[a]palettegen=max_colors=16[p];"
                    "[b][p]paletteuse=dither=none", str(gif)], check=True)
    for f in (mp4, gif):
        print(f"{f.relative_to(ROOT)}  {f.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
