"""查詢 macOS 目前的預設輸出裝置（只讀 CoreAudio 屬性，給音訊引擎判斷要不要重開串流）。"""

from __future__ import annotations

import ctypes

_ca = ctypes.CDLL("/System/Library/Frameworks/CoreAudio.framework/CoreAudio")


class _Address(ctypes.Structure):
    _fields_ = [("selector", ctypes.c_uint32), ("scope", ctypes.c_uint32), ("element", ctypes.c_uint32)]


_SYSTEM_OBJECT = 1
_DEFAULT_OUTPUT = _Address(int.from_bytes(b"dOut", "big"), int.from_bytes(b"glob", "big"), 0)


def default_output() -> int:
    """預設輸出裝置的 ID；沒有裝置或查詢失敗回傳 0。"""
    dev, size = ctypes.c_uint32(0), ctypes.c_uint32(4)
    err = _ca.AudioObjectGetPropertyData(
        _SYSTEM_OBJECT, ctypes.byref(_DEFAULT_OUTPUT), 0, None, ctypes.byref(size), ctypes.byref(dev))
    return 0 if err else dev.value
