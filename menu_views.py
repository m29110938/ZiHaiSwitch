"""狀態列選單的自訂元件：音量滑桿、第一行程式名稱、8-bit 狀態圖示。"""

from __future__ import annotations

from i18n import t
import version as V
from paths import ASSETS


def volume_view(initial: int, on_change):
    """狀態列選單內嵌的 0～100% 音量滑桿。"""
    import objc
    from AppKit import NSFont, NSSlider, NSTextField, NSView
    from Foundation import NSMakeRect, NSObject

    class _VolumeTarget(NSObject):
        def changed_(self, sender):
            v = int(round(sender.doubleValue()))
            self.label.setStringValue_(f"{v}%")
            self.callback(v)

    target = _VolumeTarget.alloc().init()
    view = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, 250, 30))
    title = NSTextField.labelWithString_(t("音量"))
    title.setFrame_(NSMakeRect(28, 6, 54, 18))
    title.setFont_(NSFont.menuFontOfSize_(0))
    slider = NSSlider.sliderWithValue_minValue_maxValue_target_action_(
        initial, 0, 100, target, objc.selector(target.changed_, signature=b"v@:@"))
    slider.setFrame_(NSMakeRect(82, 4, 122, 22))
    slider.setContinuous_(True)
    pct = NSTextField.labelWithString_(f"{initial}%")
    pct.setFrame_(NSMakeRect(208, 6, 40, 18))
    pct.setFont_(NSFont.monospacedDigitSystemFontOfSize_weight_(NSFont.menuFontOfSize_(0).pointSize(), 0))
    target.label = pct
    target.callback = on_change
    for v in (title, slider, pct):
        view.addSubview_(v)
    return view, target, slider


ICON_DIR = ASSETS / "icons"


def status_icon(state: str):
    """8-bit 狀態列圖示：1x + 2x 點陣，template 模式自動適配深淺色選單列。"""
    from AppKit import NSBitmapImageRep, NSImage

    img = NSImage.alloc().initWithSize_((18, 18))
    for name in (f"status_{state}.png", f"status_{state}@2x.png"):
        rep = NSBitmapImageRep.imageRepWithContentsOfFile_(str(ICON_DIR / name))
        if rep is not None:
            rep.setSize_((18, 18))
            img.addRepresentation_(rep)
    img.setTemplate_(True)
    return img


def style_header(nsitem) -> None:
    """選單第一行：程式名稱（粗體、一般字色、不可點）。用自訂 view 避免停用項目被系統畫成灰字。"""
    from AppKit import NSFont, NSTextField, NSView
    from Foundation import NSMakeRect

    from AppKit import NSColor

    view = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, 250, 24))
    label = NSTextField.labelWithString_(nsitem.title())
    label.setFont_(NSFont.boldSystemFontOfSize_(NSFont.menuFontOfSize_(0).pointSize()))
    label.setFrame_(NSMakeRect(28, 3, 160, 18))
    ver = NSTextField.labelWithString_(f"v{V.VERSION}")
    ver.setFont_(NSFont.menuFontOfSize_(NSFont.smallSystemFontSize()))
    ver.setTextColor_(NSColor.secondaryLabelColor())
    ver.setAlignment_(2)  # right
    ver.setFrame_(NSMakeRect(170, 4, 66, 16))
    view.addSubview_(label)
    view.addSubview_(ver)
    nsitem.setView_(view)
    nsitem.setEnabled_(False)


def menu_opener(callback):
    """選單 delegate：每次打開選單前呼叫 callback。呼叫端要保留回傳的物件。"""
    from Foundation import NSObject

    class _MenuOpener(NSObject):
        def menuNeedsUpdate_(self, _menu):
            self.callback()

    d = _MenuOpener.alloc().init()
    d.callback = callback
    return d
