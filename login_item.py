"""登入時自動啟動：用 macOS 13 以上的 SMAppService 註冊程式本身（狀態由系統保存，不寫設定檔）。"""

from __future__ import annotations

import objc

from paths import app_bundle

ENABLED, REQUIRES_APPROVAL = 1, 2


def _service():
    """目前 App 的登入項目；從原始碼執行或 macOS 12 時回傳 None。"""
    if app_bundle() is None:
        return None
    try:
        ns: dict = {}
        objc.loadBundle("ServiceManagement", ns,
                        bundle_path="/System/Library/Frameworks/ServiceManagement.framework")
        for sel in (b"registerAndReturnError:", b"unregisterAndReturnError:"):
            objc.registerMetaDataForSelector(b"SMAppService", sel, {
                "retval": {"type": b"Z"},
                "arguments": {2: {"type": b"o^@", "null_accepted": True}},
            })
        return objc.lookUpClass("SMAppService").mainAppService()
    except (ImportError, objc.error, AttributeError):
        return None


def available() -> bool:
    return _service() is not None


def status() -> int:
    s = _service()
    return int(s.status()) if s is not None else 0


def enabled() -> bool:
    return status() == ENABLED


def set_enabled(on: bool) -> bool:
    """開關登入時自動啟動，回傳是否成功。使用者曾在系統設定關掉時，需要到系統設定允許。"""
    s = _service()
    if s is None:
        return False
    ok, _err = s.registerAndReturnError_(None) if on else s.unregisterAndReturnError_(None)
    return bool(ok) and (int(s.status()) == ENABLED) == on


def open_settings() -> None:
    if _service() is not None:
        objc.lookUpClass("SMAppService").openSystemSettingsLoginItems()
