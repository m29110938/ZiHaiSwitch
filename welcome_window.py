"""授權引導視窗：沒有「輸入監控」權限時說明怎麼打開，拿到權限後變成試打區。"""

from __future__ import annotations

import objc
from AppKit import (
    NSApp,
    NSBackingStoreBuffered,
    NSButton,
    NSColor,
    NSFont,
    NSImageView,
    NSScrollView,
    NSTextField,
    NSTextView,
    NSWindow,
)
from Foundation import NSMakeRect, NSObject

import ui
from i18n import t

WIN_W, WIN_H = 500, 330
LEFT = 116
TEXT_W = WIN_W - LEFT - 28


class WelcomeController(NSObject):
    def initWithContext_(self, ctx):
        self = objc.super(WelcomeController, self).init()
        if self is None:
            return None
        self.ctx = ctx
        self.window = None
        return self

    @objc.python_method
    def build(self):
        win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, WIN_W, WIN_H), 1 | 2, NSBackingStoreBuffered, False)
        win.setTitle_("ZiHaiSwitch")
        win.setReleasedWhenClosed_(False)
        content = win.contentView()

        icon = NSImageView.alloc().initWithFrame_(NSMakeRect(28, WIN_H - 28 - 64, 64, 64))
        icon.setImage_(ui.app_icon())
        content.addSubview_(icon)

        def text(value, top, height, size=13, bold=False, dim=False):
            f = NSTextField.wrappingLabelWithString_(value)
            f.setFrame_(NSMakeRect(LEFT, WIN_H - top - height, TEXT_W, height))
            f.setFont_(NSFont.boldSystemFontOfSize_(size) if bold else NSFont.systemFontOfSize_(size))
            if dim:
                f.setTextColor_(NSColor.secondaryLabelColor())
            f.setSelectable_(False)
            content.addSubview_(f)
            return f

        def button(title, action, key=""):
            b = NSButton.buttonWithTitle_target_action_(title, self, action)
            b.sizeToFit()
            w = max(90, b.frame().size.width + 12)
            b.setFrame_(NSMakeRect(0, 20, w, 30))
            b.setKeyEquivalent_(key)
            content.addSubview_(b)
            return b

        self.steps = [
            text(t("還差一步就能出聲"), 28, 24, 17, bold=True),
            text(t("macOS 要你允許「輸入監控」，才能在你按鍵時播放聲音。"), 60, 36),
            text(t("1.  按「打開系統設定」"), 112, 20),
            text(t("2.  在「輸入監控」打開 ZiHaiSwitch"), 138, 20),
            text(t("3.  如果系統詢問，選「結束並重新打開」"), 164, 20),
            text(t("只判斷按了哪一類按鍵，不會記錄你打的內容。"), 204, 36, 12, dim=True),
            button(t("打開系統設定"), "openSettings:", "\r"),
            button(t("重新啟動 App"), "relaunch:"),
        ]
        x = WIN_W - 24
        for b in self.steps[-2:]:
            x -= b.frame().size.width
            b.setFrameOrigin_((x, 20))
            x -= 10

        scroll = NSScrollView.alloc().initWithFrame_(NSMakeRect(LEFT, 68, TEXT_W, 130))
        scroll.setHasVerticalScroller_(True)
        scroll.setBorderType_(2)
        self.test_view = NSTextView.alloc().initWithFrame_(scroll.contentView().bounds())
        self.test_view.setFont_(NSFont.systemFontOfSize_(16))
        self.test_view.setRichText_(False)
        self.test_view.setAutoresizingMask_(2)  # width sizable
        scroll.setDocumentView_(self.test_view)
        content.addSubview_(scroll)
        done = button(t("完成"), "finish:")
        done.setFrameOrigin_((WIN_W - 24 - done.frame().size.width, 20))
        self.ready = [
            text(t("可以開始打字了"), 28, 24, 17, bold=True),
            text(t("在下面打幾個字聽聽看。音效和音量可以從選單列的喇叭圖示調整。"), 60, 40),
            scroll,
            done,
        ]
        self.window = win
        win.center()

    @objc.python_method
    def set_ready(self, ready):
        for v in self.steps:
            v.setHidden_(ready)
        for v in self.ready:
            v.setHidden_(not ready)
        if ready:
            self.window.makeFirstResponder_(self.test_view)

    def openSettings_(self, sender):
        self.ctx["open_settings"]()

    def relaunch_(self, sender):
        self.ctx["relaunch"]()

    def finish_(self, sender):
        self.test_view.setString_("")  # 試打內容不留在視窗裡
        self.window.orderOut_(None)


_controller = None


def show(ready: bool, open_settings, relaunch):
    global _controller
    if _controller is None:
        _controller = WelcomeController.alloc().initWithContext_({"open_settings": open_settings, "relaunch": relaunch})
        _controller.build()
        if relaunch is None:  # 從原始碼執行時不能自己重開
            _controller.steps.pop().removeFromSuperview()
    _controller.set_ready(ready)
    NSApp.activateIgnoringOtherApps_(True)
    _controller.window.makeKeyAndOrderFront_(None)
    return _controller


def visible() -> bool:
    return _controller is not None and bool(_controller.window.isVisible())


def access_granted() -> None:
    """拿到權限：引導視窗開著就換成試打區。"""
    if visible():
        _controller.set_ready(True)
        NSApp.activateIgnoringOtherApps_(True)
        _controller.window.makeKeyAndOrderFront_(None)
