"""全域按鍵監聽（listen-only）、輸入監控權限與安全輸入偵測。

隱私邊界：回呼只讀 keycode 判斷「類型」與查詢自訂音效，不轉字元、不儲存、不 log。
"""

from __future__ import annotations

import ctypes
import subprocess
import threading

from player import KeyKind, classify

_carbon = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/Carbon.framework/Carbon")
_carbon.IsSecureEventInputEnabled.restype = ctypes.c_bool


def secure_input_enabled() -> bool:
    """密碼框、sudo 等啟用 Secure Event Input 時為 True。"""
    return bool(_carbon.IsSecureEventInputEnabled())


class KeyTap:
    """CGEventTap（listen-only）跑在獨立執行緒的 CFRunLoop，不受選單操作阻塞。"""

    def __init__(self, on_key):
        self.on_key = on_key  # on_key(kind, up, keycode)
        self.tap = None
        self.paused = False
        self._loop = None
        self._prev_flags = 0
        self._down: set[int] = set()   # 目前按住中的 keycode（只用來配對放開，不保存歷史）
        self._thread = None

    def start(self) -> bool:
        """建立監聽；沒權限時回傳 False，之後可再呼叫重試。"""
        if self.tap is not None:
            return True
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="KeyTap", daemon=True)
        self._thread.start()
        self._ready.wait(3)
        return self.tap is not None

    def active(self) -> bool:
        """監聽存在且啟用中。沒有有效的輸入監控授權時，系統會建立監聽但把它停用。"""
        import Quartz

        return self.tap is not None and bool(Quartz.CGEventTapIsEnabled(self.tap))

    def stop(self) -> None:
        """拆掉監聽（之後可以再 start 重建）。實際釋放在監聽自己的執行緒做，避免跨執行緒崩潰。"""
        import Quartz

        tap, loop, thread = self.tap, self._loop, self._thread
        self.tap, self._loop = None, None
        if tap is not None:
            Quartz.CGEventTapEnable(tap, False)
        if loop is not None:
            Quartz.CFRunLoopStop(loop)
        if thread is not None:
            thread.join(2)
        self._down.clear()

    def set_paused(self, paused: bool) -> None:
        import Quartz

        self.paused = paused
        self._down.clear()
        if self.tap is not None:
            Quartz.CGEventTapEnable(self.tap, not paused)

    def _callback(self, proxy, etype, event, refcon):
        import Quartz

        if etype in (Quartz.kCGEventTapDisabledByTimeout, Quartz.kCGEventTapDisabledByUserInput):
            tap = self.tap
            if not self.paused and tap is not None:
                Quartz.CGEventTapEnable(tap, True)
            return event
        if self.paused or secure_input_enabled():
            return event
        try:
            keycode = Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventKeycode)
            if etype == Quartz.kCGEventKeyDown:
                # 長按自動重複不發聲（真實鍵盤長按也只有一聲）
                if Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventAutorepeat):
                    return event
                self._down.add(keycode)
                self.on_key(classify(keycode), False, keycode)
            elif etype == Quartz.kCGEventKeyUp:
                if keycode in self._down:  # 只為「有聽到按下」的鍵播回彈
                    self._down.discard(keycode)
                    self.on_key(classify(keycode), True, keycode)
            elif etype == Quartz.kCGEventFlagsChanged:
                flags = Quartz.CGEventGetFlags(event) & 0xFFFF0000
                pressed = flags & ~self._prev_flags
                released = self._prev_flags & ~flags
                self._prev_flags = flags
                if pressed:
                    self.on_key(KeyKind.MODIFIER, False, keycode)
                elif released:
                    self.on_key(KeyKind.MODIFIER, True, keycode)
        except Exception:
            pass  # 回呼內絕不拋例外、也不印出事件內容
        return event

    def _run(self) -> None:
        import Quartz

        mask = (
            Quartz.CGEventMaskBit(Quartz.kCGEventKeyDown)
            | Quartz.CGEventMaskBit(Quartz.kCGEventKeyUp)
            | Quartz.CGEventMaskBit(Quartz.kCGEventFlagsChanged)
        )
        tap = Quartz.CGEventTapCreate(
            Quartz.kCGSessionEventTap,
            Quartz.kCGHeadInsertEventTap,
            Quartz.kCGEventTapOptionListenOnly,
            mask,
            self._callback,
            None,
        )
        if tap is None:
            self._ready.set()
            return
        source = Quartz.CFMachPortCreateRunLoopSource(None, tap, 0)
        loop = Quartz.CFRunLoopGetCurrent()
        Quartz.CFRunLoopAddSource(loop, source, Quartz.kCFRunLoopCommonModes)
        Quartz.CGEventTapEnable(tap, True)
        self.tap, self._loop = tap, loop
        self._ready.set()
        Quartz.CFRunLoopRun()
        # stop() 讓 run loop 結束後，在同一條執行緒釋放
        Quartz.CFRunLoopRemoveSource(loop, source, Quartz.kCFRunLoopCommonModes)
        Quartz.CFMachPortInvalidate(tap)


def listen_access() -> bool:
    """目前是否有「輸入監控」權限（每次即時向系統查詢）。"""
    import Quartz

    return bool(Quartz.CGPreflightListenEventAccess())


INPUT_MONITORING_URL = "x-apple.systempreferences:com.apple.preference.security?Privacy_ListenEvent"


def request_permission() -> None:
    """請系統跳出「輸入監控」授權，並把 App 加進系統設定的列表。"""
    import Quartz

    Quartz.CGRequestListenEventAccess()


def reset_permission(bundle_id: str) -> None:
    """清掉這個 App 自己的舊授權。更新後簽章改變，舊授權看起來是開的卻無效，要清掉才能重新授權。"""
    subprocess.run(["/usr/bin/tccutil", "reset", "ListenEvent", bundle_id], capture_output=True, check=False)


PERMISSION_HINT = """
[ZiHaiSwitch] 無法監聽鍵盤：尚未取得權限。
  請到「系統設定 → 隱私權與安全性」：
    1. 「輸入監控」開啟你執行本程式的 App（Terminal / iTerm / VS Code …）
    2. 若仍無效，「輔助使用」也一併開啟
  開啟後需「完全結束並重開」該終端機 App，再重新執行 main.py。
"""
