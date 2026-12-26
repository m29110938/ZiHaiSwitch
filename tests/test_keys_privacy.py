"""按鍵處理與隱私鐵則。"""

import ast
import contextlib
import io
import unittest
from unittest import mock

import Quartz

import key_tap
from key_tap import KeyTap
from player import KeyKind, classify
from tests import ROOT


def key(code, down=True, repeat=False):
    e = Quartz.CGEventCreateKeyboardEvent(None, code, down)
    if repeat:
        Quartz.CGEventSetIntegerValueField(e, Quartz.kCGKeyboardEventAutorepeat, 1)
    return e


class KeyTapTest(unittest.TestCase):
    """直接把事件物件交給回呼，不建立監聽，也不送出任何按鍵。"""

    def setUp(self):
        self.got = []
        self.tap = KeyTap(lambda kind, up, code: self.got.append((kind, up)))
        p = mock.patch.object(key_tap, "secure_input_enabled", lambda: False)
        p.start()
        self.addCleanup(p.stop)

    def send(self, event, etype):
        self.assertIs(self.tap._callback(None, etype, event, None), event, "事件必須原樣放行")

    def test_classify(self):
        self.assertEqual([classify(c) for c in (0, 49, 36, 76, 51, 56)],
                         [KeyKind.NORMAL, KeyKind.SPACE, KeyKind.ENTER, KeyKind.ENTER,
                          KeyKind.BACKSPACE, KeyKind.MODIFIER])

    def test_down_and_up(self):
        self.send(key(49), Quartz.kCGEventKeyDown)
        self.send(key(49, False), Quartz.kCGEventKeyUp)
        self.assertEqual(self.got, [(KeyKind.SPACE, False), (KeyKind.SPACE, True)])
        self.assertFalse(self.tap._down)

    def test_repeat_and_unmatched_up_are_silent(self):
        self.send(key(0, repeat=True), Quartz.kCGEventKeyDown)
        self.send(key(1, False), Quartz.kCGEventKeyUp)
        self.assertEqual(self.got, [])

    def test_secure_input_and_pause_are_silent(self):
        with mock.patch.object(key_tap, "secure_input_enabled", lambda: True):
            self.send(key(0), Quartz.kCGEventKeyDown)
        self.tap.set_paused(True)
        self.send(key(0), Quartz.kCGEventKeyDown)
        self.assertEqual((self.got, self.tap._down), ([], set()))

    def test_errors_are_swallowed_without_output(self):
        def boom(*_):
            raise RuntimeError("x")
        self.tap.on_key = boom
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.send(key(0), Quartz.kCGEventKeyDown)
        self.assertEqual(out.getvalue(), "")


class SourceRulesTest(unittest.TestCase):
    """直接檢查程式碼，防止之後的修改違反隱私規則。"""

    def setUp(self):
        self.src = {f.name: f.read_text("utf-8") for f in ROOT.glob("*.py")}

    def names(self, name):
        for n in ast.walk(ast.parse(self.src[name])):
            if isinstance(n, ast.Attribute):
                yield n.attr
            elif isinstance(n, ast.Name):
                yield n.id
            elif isinstance(n, ast.alias):
                yield n.name

    def test_never_reads_characters_or_injects_events(self):
        banned = {"CGEventKeyboardGetUnicodeString", "UCKeyTranslate", "charactersIgnoringModifiers",
                  "CGEventPost", "CGEventPostToPid", "kCGEventTapOptionDefault"}
        for f in self.src:
            self.assertFalse(banned & set(self.names(f)), f)

    def test_tap_is_listen_only_and_never_prints(self):
        used = set(self.names("key_tap.py"))
        self.assertIn("kCGEventTapOptionListenOnly", used)
        self.assertFalse({"print", "open", "logging", "write_text"} & used)

    def test_only_updater_uses_network(self):
        net = {"urllib", "http", "socket", "ssl", "requests", "ftplib", "smtplib", "asyncio"}
        for f, text in self.src.items():
            mods = set()
            for n in ast.walk(ast.parse(text)):
                if isinstance(n, ast.Import):
                    mods |= {a.name.split(".")[0] for a in n.names}
                elif isinstance(n, ast.ImportFrom) and n.module:
                    mods.add(n.module.split(".")[0])
            if f != "updater.py":
                self.assertFalse(net & mods, f)


if __name__ == "__main__":
    unittest.main()
