"""音效包的選檔與存檔面板。"""

from __future__ import annotations

import re

from AppKit import NSApp, NSOpenPanel, NSPopUpButton, NSSavePanel
from Foundation import NSMakeRect

from i18n import t
import soundpack

_MODAL_OK = 1


def choose_pack() -> str | None:
    NSApp.activateIgnoringOtherApps_(True)
    panel = NSOpenPanel.openPanel()
    panel.setAllowsMultipleSelection_(False)
    panel.setCanChooseDirectories_(False)
    panel.setAllowedFileTypes_([soundpack.EXT])
    return panel.URLs()[0].path() if panel.runModal() == _MODAL_OK else None


def file_name(label: str) -> str:
    return re.sub(r"[/:\\\\\0]", "-", label).lstrip(".") or t("音效包")


def choose_export(options: list[tuple[str, str]], current: str) -> tuple[str, str, str] | None:
    """選要匯出的音效與存檔位置，回傳（音效 ID、名稱、路徑）。"""
    if not options:
        return None
    ids = [sid for sid, _ in options]
    i = ids.index(current) if current in ids else 0
    if len(options) > 1:
        import ui

        popup = NSPopUpButton.alloc().initWithFrame_pullsDown_(NSMakeRect(0, 0, 230, 26), False)
        menu = popup.menu()
        for _, label in options:  # 直接加到 menu，同名項目才不會互相覆蓋
            menu.addItemWithTitle_action_keyEquivalent_(label, None, "")
        popup.selectItemAtIndex_(i)
        a = ui.alert(t("匯出音效包"), "", (t("下一步"), t("取消")))
        a.setAccessoryView_(popup)
        NSApp.activateIgnoringOtherApps_(True)
        if int(a.runModal()) != 1000:
            return None
        i = int(popup.indexOfSelectedItem())
    sid, label = options[i]
    NSApp.activateIgnoringOtherApps_(True)
    panel = NSSavePanel.savePanel()
    panel.setAllowedFileTypes_([soundpack.EXT])
    panel.setNameFieldStringValue_(f"{file_name(label)}.{soundpack.EXT}")
    if panel.runModal() != _MODAL_OK:
        return None
    return sid, label, panel.URL().path()
