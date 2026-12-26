"""介面文字：每一句都有英文，格式一致，沒有漏掉 t()。"""

import ast
import re
import string
import unittest
from unittest import mock

import i18n
from tests import ROOT

CJK = re.compile("[\u3400-\u9fff]")
UI_FILES = ("app", "import_window", "library", "menu_views", "pack_panels", "record_window", "sampler",
            "settings_window", "soundpack", "updater", "welcome_window")
NOT_UI = {"使用者自己的錄音", "匯入的音效包"}  # 存檔用的來源記錄


def fields(s):
    return sorted(f for _, f, _, _ in string.Formatter().parse(s) if f)


class I18nTest(unittest.TestCase):
    def test_every_ui_string_is_translated(self):
        used = set()
        for name in UI_FILES:
            tree = ast.parse((ROOT / f"{name}.py").read_text("utf-8"))
            ok = set()
            for n in ast.walk(tree):
                if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(n):
                    ok.add(id(n.body[0].value))
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "t" and n.args \
                        and isinstance(n.args[0], ast.Constant):
                    ok.add(id(n.args[0]))
                    used.add(n.args[0].value)
                    self.assertEqual(fields(n.args[0].value), sorted(k.arg for k in n.keywords), n.args[0].value)
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "print":
                    ok |= {id(x) for x in ast.walk(n)}  # 終端機訊息
            for n in ast.walk(tree):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and CJK.search(n.value) \
                        and id(n) not in ok and n.value not in NOT_UI and not n.value.startswith("#!"):
                    if n.value not in ("可用的敲擊太少（", " 個），請換一段錄音", "無法讀取音檔："):
                        self.fail(f"{name}.py:{n.lineno} 沒有用 t()：{n.value}")
        self.assertFalse(used - set(i18n.EN), "缺少英文")

    def test_translations_are_consistent(self):
        for zh, en in i18n.EN.items():
            self.assertEqual(fields(zh), fields(en), zh)
            self.assertFalse(CJK.search(en), en)

    def test_language_and_notes(self):
        text = "中文說明\n\n---\n\nEnglish notes"
        for lang, word, note in (("zh", "取消", "中文說明"), ("en", "Cancel", "English notes")):
            with mock.patch.object(i18n, "LANG", lang):
                self.assertEqual((i18n.t("取消"), i18n.notes(text)), (word, note))
                self.assertEqual(i18n.notes("只有一種"), "只有一種")

    def test_bundled_sounds_have_english_names(self):
        import json
        for f in (ROOT / "assets" / "profiles").glob("*/profile.json"):
            self.assertIn(json.loads(f.read_text("utf-8"))["label"], i18n.EN)


if __name__ == "__main__":
    unittest.main()
