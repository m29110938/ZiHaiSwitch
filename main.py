"""自嗨軸 ZiHaiSwitch — macOS 無聲機械鍵盤音效模擬器。

執行：
    .venv/bin/python main.py             # 狀態列 App
    .venv/bin/python main.py --selftest  # 不需權限：自動播放全部音效並回報延遲參數

隱私邊界：按鍵回呼只讀 keycode 判斷「類型」與查詢自訂音效，不轉字元、不儲存、不 log。
"""

from __future__ import annotations

import argparse


def main() -> None:
    ap = argparse.ArgumentParser(description="自嗨軸 ZiHaiSwitch")
    ap.add_argument("--selftest", action="store_true", help="不監聽鍵盤，直接播放全部音效並回報延遲參數")
    if ap.parse_args().selftest:
        from selftest import run_selftest
        run_selftest()
    else:
        from app import run_app
        run_app()


if __name__ == "__main__":
    main()
