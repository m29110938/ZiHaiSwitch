"""介面語言：系統（或這個 App）的偏好語言是中文就顯示中文，其他一律英文。

程式裡直接寫中文原文 t("匯入音效")，英文對照放在 EN；tests/test_i18n.py 會檢查有沒有漏翻。
"""

from __future__ import annotations

EN = {
    # 選單
    "自嗨軸 ZiHaiSwitch": "ZiHaiSwitch",
    "開啟輸入監控權限…": "Allow Input Monitoring…",
    "音效開啟": "Sound On",
    "音量": "Volume",
    "音效": "Sound",
    "打字機 Enter 鈴聲": "Typewriter Bell on Enter",
    "匯入音效…": "Import Sounds…",
    "從錄音建立音效…": "Create Sound from Recording…",
    "自訂按鍵…": "Customize Keys…",
    "匯入音效包…": "Import Sound Pack…",
    "匯出音效包…": "Export Sound Pack…",
    "登入時自動啟動": "Open at Login",
    "檢查更新…": "Check for Updates…",
    "自動檢查更新": "Check for Updates Automatically",
    "退出": "Quit",
    # 內建音效
    "茶軸": "Brown Switch",
    "青軸": "Blue Switch",
    "紅軸": "Red Switch",
    "黑軸": "Black Switch",
    "打字機": "Typewriter",
    # 更新
    "下載更新中…": "Downloading Update…",
    "更新到 v{ver}…": "Update to v{ver}…",
    "有新版本 v{ver}": "Version {ver} is available",
    "開啟下載頁面": "Open Download Page",
    "更新並重新啟動": "Update and Relaunch",
    "稍後": "Later",
    "無法更新": "Update Failed",
    "發生未預期的錯誤": "An unexpected error occurred",
    "已是最新版本": "You’re up to date",
    "目前版本 v{ver}": "Current version: v{ver}",
    "更新來源不在允許的網域內": "The update comes from a domain that isn’t allowed",
    "無法連線到 GitHub": "Couldn’t connect to GitHub",
    "更新檔大小異常": "The update file has an unexpected size",
    "尚未設定更新來源": "No update source is configured",
    "更新資訊格式錯誤": "The update information is invalid",
    "這個版本沒有內建更新簽章公鑰，請到 GitHub 手動下載":
        "This build has no update signing key. Please download the update from GitHub",
    "不是較新的版本": "This is not a newer version",
    "新版本沒有提供 {arch} 的安裝檔": "The new version has no download for {arch}",
    "更新檔簽章驗證失敗，已停止安裝": "The update’s signature is invalid. Installation stopped",
    "更新檔解壓失敗": "Couldn’t unpack the update",
    "更新檔內容異常": "The update’s contents are invalid",
    "更新檔身分不符": "The update isn’t for this app",
    "更新檔完整性檢查失敗": "The update failed its integrity check",
    "沒有權限寫入 {dir}，請手動下載新版": "Can’t write to {dir}. Please download the new version manually",
    # 共用
    "好": "OK",
    "取消": "Cancel",
    "刪除": "Delete",
    "試聽": "Play",
    "刪除「{name}」？": "Delete “{name}”?",
    "刪除後無法復原": "This can’t be undone",
    "無法匯入": "Import Failed",
    "無法儲存音效": "Couldn’t save the sound",
    "{sec} 秒": "{sec} s",
    # 匯入音效
    "匯入音效": "Import Sounds",
    "匯入…": "Import…",
    "長度": "Length",
    "音檔沒有聲音": "The audio file is silent",
    "無法讀取這個音檔格式": "This audio format isn’t supported",
    # 從錄音建立音效
    "從錄音建立音效": "Create Sound from Recording",
    "從錄音建立音效 — {name}": "Create Sound from Recording — {name}",
    "選擇錄音…": "Choose File…",
    "新增": "New",
    "時間": "Time",
    "用途": "Use For",
    "響度": "Loudness",
    "名稱": "Name",
    "建立": "Create",
    "儲存": "Save",
    "不使用": "Not Used",
    "一般鍵・按下": "Regular Key – Press",
    "一般鍵・放開": "Regular Key – Release",
    "空白鍵": "Space",
    "修飾鍵": "Modifier Keys",
    "無法讀取這個音檔": "Couldn’t read this audio file",
    "找不到按鍵聲": "No key sounds found",
    "請換一段比較安靜、按鍵聲清楚的錄音": "Try a quieter recording with clear key sounds",
    "無法刪除": "Couldn’t Delete",
    "至少要勾選一個「一般鍵」": "Use at least one sound for “Regular Key – Press”",
    # 自訂按鍵
    "自訂按鍵": "Customize Keys",
    "全部按鍵": "All Keys",
    "按下": "Press",
    "放開": "Release",
    "重設": "Reset",
    "試打": "Try It",
    "預設": "Default",
    "無聲": "Silent",
    "套用": "Apply",
    "全部按鍵改用「{name}」": "Use “{name}” for all keys",
    "會清除 {n} 個按鍵的個別設定": "This clears the custom sounds of {n} key(s)",
    "一般鍵": "Regular Keys",
    "Enter＋鈴聲": "Enter + Bell",
    # 音效包
    "匯出音效包": "Export Sound Pack",
    "下一步": "Next",
    "音效包": "Sound Pack",
    "無法匯出": "Export Failed",
    "無法寫入這個位置": "Couldn’t write to this location",
    "音效包內容異常": "The sound pack’s contents are invalid",
    "音效包太大": "The sound pack is too large",
    "這個音效包需要較新版本的程式": "This sound pack needs a newer version of the app",
    "這不是有效的音效包": "This isn’t a valid sound pack",
    "音效包缺少必要的聲音": "The sound pack is missing required sounds",
    # 授權引導
    "還差一步就能出聲": "One More Step to Hear Your Keys",
    "macOS 要你允許「輸入監控」，才能在你按鍵時播放聲音。":
        "macOS needs you to allow Input Monitoring before sounds can play as you type.",
    "只判斷按了哪一類按鍵，不會記錄你打的內容。":
        "The app only checks which kind of key was pressed. It never records what you type.",
    "1.  按「打開系統設定」": "1.  Click “Open System Settings”",
    "2.  在「輸入監控」打開 ZiHaiSwitch": "2.  Turn on ZiHaiSwitch under Input Monitoring",
    "3.  如果系統詢問，選「結束並重新打開」": "3.  If macOS asks, choose “Quit & Reopen”",
    "打開系統設定": "Open System Settings",
    "重新啟動 App": "Relaunch App",
    "可以開始打字了": "You’re All Set",
    "在下面打幾個字聽聽看。音效和音量可以從選單列的喇叭圖示調整。":
        "Type below to try it. Change the sound and volume from the speaker icon in the menu bar.",
    "完成": "Done",
}


def _system_language() -> str:
    try:
        from Foundation import NSLocale
        langs = NSLocale.preferredLanguages()
        return "zh" if langs and str(langs[0]).lower().startswith("zh") else "en"
    except Exception:  # noqa: BLE001
        return "en"


LANG = _system_language()


def t(text: str, **values) -> str:
    """text 是中文原文；{名稱} 會換成 values 裡的值。"""
    if LANG != "zh":
        text = EN.get(text, text)
    return text.format(**values) if values else text


def notes(text: str) -> str:
    """更新說明：中文在前、英文在後，中間用一行 --- 分隔；沒有分隔就整段顯示。"""
    parts = text.replace("\r\n", "\n").split("\n---\n", 1)
    return parts[0 if LANG == "zh" else -1].strip()
