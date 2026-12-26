"""自動化測試：.venv/bin/python -m unittest（不需要權限、喇叭或網路）。"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import i18n  # noqa: E402

i18n.LANG = "zh"  # 測試用中文比對訊息，不受執行環境的語言影響
