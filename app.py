"""狀態列 App：選單、設定存檔、權限與監聽的自動恢復、更新流程。"""

from __future__ import annotations

import queue
import shlex
import signal
import subprocess
import threading
import time

import i18n
from i18n import t
import library
import login_item
import pack_panels
import sampler
import soundbank as sg
import soundpack
import updater
import version as V
from audio_engine import BLOCKSIZE, AudioEngine, volume_to_gain
from key_tap import (INPUT_MONITORING_URL, PERMISSION_HINT, KeyTap, listen_access, request_permission,
                     reset_permission, secure_input_enabled)
from menu_views import ICON_DIR, menu_opener, status_icon, style_header, volume_view
from paths import app_bundle
from player import SwitchPlayer


def run_app() -> None:
    import rumps
    from AppKit import NSApplication, NSImage

    from import_window import open_import
    from record_window import open_record
    from settings_window import open_settings, refresh_key_window
    import welcome_window

    # 不在 Dock 顯示（只常駐狀態列）
    NSApplication.sharedApplication().setActivationPolicy_(1)  # NSApplicationActivationPolicyAccessory

    sampler.load_profiles()  # 先註冊取樣軸體與匯入音效，設定檔裡選的音效才不會被重設
    lib = library.SoundLibrary()
    cfg = library.load_config()
    engine = AudioEngine()
    engine.start()
    player = SwitchPlayer(engine, cfg, lib)
    tap = KeyTap(player.trigger)

    print(f"[ZiHaiSwitch] 音訊輸出延遲 {engine.output_latency_ms:.1f} ms，"
          f"block {BLOCKSIZE} ({BLOCKSIZE / sg.SAMPLE_RATE * 1000:.1f} ms)")
    listening = listen_access() and tap.start() and tap.active()
    if not listening:
        print(PERMISSION_HINT)
    else:
        print("[ZiHaiSwitch] 鍵盤監聽中（Ctrl+C 或選單「退出」結束）")

    icons = {state: status_icon(state) for state in ("on", "muted", "secure")}
    app_icon = NSImage.alloc().initWithContentsOfFile_(str(ICON_DIR / "AppIcon.icns"))
    if app_icon is not None:
        NSApplication.sharedApplication().setApplicationIconImage_(app_icon)

    class ZiHaiApp(rumps.App):
        def __init__(self):
            super().__init__("ZiHaiSwitch", quit_button=None)
            self.secure = False
            self._save_timer = None

            self.mute_item = rumps.MenuItem(t("音效開啟"), callback=self.toggle_mute)
            self.mute_item.state = int(not cfg["muted"])

            self.volume_item = rumps.MenuItem(t("音量"))
            view, self._vol_target, self._vol_slider = volume_view(cfg["volume"], self.set_volume)
            self.volume_item._menuitem.setView_(view)

            # 沒有「輸入監控」權限時才顯示：點了打開系統設定；取得權限後自動恢復監聽並隱藏
            self.no_access = not listening
            self._access_ticks = 0
            self._access_fails = 0
            self._asked = False        # 按過引導視窗的「打開系統設定」；還在看說明時不要自動重開
            self._tap_off = 0          # 監聽被系統停用的連續次數
            self._probation = False    # 剛重建的監聽：再確認一輪仍啟用才算恢復
            self.access_item = rumps.MenuItem(t("開啟輸入監控權限…"), callback=self.open_access)

            self.header = rumps.MenuItem(t(V.APP_NAME))
            style_header(self.header._menuitem)

            self.profile_menu = rumps.MenuItem(t("音效"))
            self.build_profile_menu()

            self.bell_item = rumps.MenuItem(t("打字機 Enter 鈴聲"), callback=self.toggle_bell)
            self.bell_item.state = int(cfg["bell"])

            self.update_item = rumps.MenuItem(t("檢查更新…"), callback=self.update_clicked)
            self.auto_update_item = rumps.MenuItem(t("自動檢查更新"), callback=self.toggle_auto_update)
            self.auto_update_item.state = int(cfg["auto_update"])
            self.export_item = rumps.MenuItem(t("匯出音效包…"), callback=self.export_pack)
            self.login_item = rumps.MenuItem(t("登入時自動啟動"), callback=self.toggle_login)
            self.login_item._menuitem.setHidden_(not login_item.available())  # 原始碼執行、macOS 12 不支援
            self._ui_queue = queue.Queue()
            self._latest = None      # 已知的新版本 Release
            self._busy = False

            self.menu = [
                self.header,
                self.access_item,
                None,
                self.mute_item,
                self.volume_item,
                None,
                self.profile_menu,
                self.bell_item,
                rumps.MenuItem(t("匯入音效…"), callback=self.open_import),
                rumps.MenuItem(t("從錄音建立音效…"), callback=self.open_record),
                rumps.MenuItem(t("自訂按鍵…"), callback=self.open_keys),
                None,
                rumps.MenuItem(t("匯入音效包…"), callback=self.import_pack),
                self.export_item,
                None,
                self.login_item,
                self.update_item,
                self.auto_update_item,
                None,
                rumps.MenuItem(t("退出"), callback=self.quit),
            ]
            self._menu_delegate = menu_opener(self.menu_opened)
            self.menu._menu.setDelegate_(self._menu_delegate)
            self.refresh_title()
            self.refresh_access()
            self.timer = rumps.Timer(self.poll_secure_input, 0.5)
            self.timer.start()

        def save(self):
            library.save_config(cfg)

        def save_later(self):
            # 拖動滑桿時合併寫檔
            if self._save_timer:
                self._save_timer.cancel()
            self._save_timer = threading.Timer(0.5, self.save)
            self._save_timer.start()

        def refresh_title(self):
            if self.secure:
                state = "secure"
            elif cfg["muted"] or cfg["volume"] == 0 or self.no_access:
                state = "muted"
            else:
                state = "on"
            self._icon_nsimage = icons[state]
            nsapp = getattr(self, "_nsapp", None)
            if nsapp is not None:
                nsapp.setStatusBarIcon()

        def toggle_mute(self, item):
            cfg["muted"] = not cfg["muted"]
            item.state = int(not cfg["muted"])
            self.refresh_title()
            self.save()

        def set_volume(self, value: int):
            cfg["volume"] = value
            engine.master = volume_to_gain(value)
            self.refresh_title()
            self.save_later()

        def build_profile_menu(self):
            """內建音效 + 匯入音效（分隔線隔開）。匯入或改名後重建。"""
            if len(self.profile_menu):
                self.profile_menu.clear()
            builtin = [(k, v) for k, v in sg.PROFILES.items() if not k.startswith("user:")]
            user = [(k, v) for k, v in sg.PROFILES.items() if k.startswith("user:")]
            used = set()
            for group_i, group in enumerate((builtin, user)):
                if group_i and group:
                    self.profile_menu.add(rumps.separator)
                for key, label in group:
                    base, n = label, 2
                    while label in used:  # rumps 以標題當 key，同名要區分
                        label, n = f"{base} {n}", n + 1
                    used.add(label)
                    item = rumps.MenuItem(label, callback=self.pick_profile)
                    item._zh_key = key
                    item.state = int(key == cfg["profile"])
                    self.profile_menu.add(item)

        def sync_profile(self):
            for it in self.profile_menu.values():
                if hasattr(it, "_zh_key"):
                    it.state = int(it._zh_key == cfg["profile"])

        def pick_profile(self, item):
            cfg["profile"] = item._zh_key
            self.sync_profile()
            self.save()
            refresh_key_window()

        def sounds_changed(self):
            self.build_profile_menu()
            refresh_key_window()

        def toggle_bell(self, item):
            cfg["bell"] = not cfg["bell"]
            item.state = int(cfg["bell"])
            self.save()

        def open_keys(self, _item):
            open_settings(cfg, lib, self.save, player.preview, on_profile=self.sync_profile)

        def open_import(self, _item):
            open_import(lib, engine.play, on_changed=self.sounds_changed, on_deleted=self.sound_deleted)

        def open_record(self, _item):
            open_record(engine.play, on_trial=self.set_trial, on_created=self.profile_created,
                        on_deleted=self.sound_deleted, on_changed=self.sounds_changed)

        def set_trial(self, bank):
            player.trial = bank

        def sound_deleted(self, sid):
            library.forget_sound(cfg, sid)  # 目前音效、每鍵自訂若用到它，改回預設
            self.save()
            self.sounds_changed()

        def profile_created(self, sid):
            cfg["profile"] = sid  # 建立後直接切換過去，馬上就能打字聽
            self.save()
            self.build_profile_menu()
            refresh_key_window()

        # ------------------------------------------------ 選單打開時同步狀態
        def menu_opened(self):
            self.login_item.state = int(login_item.enabled())  # 使用者可能在系統設定改過
            has = bool(soundpack.exportable(lib))
            self.export_item.set_callback(self.export_pack if has else None)

        def toggle_login(self, item):
            want = not login_item.enabled()
            if not login_item.set_enabled(want):
                login_item.open_settings()  # 需要在系統設定允許
            item.state = int(login_item.enabled())

        # ------------------------------------------------ 音效包
        def import_pack(self, _item):
            path = pack_panels.choose_pack()
            if path is None:
                return
            try:
                sid = soundpack.import_pack(path)
            except soundpack.PackError as e:
                self._alert(t("無法匯入"), str(e))
                return
            except OSError:
                self._alert(t("無法匯入"), t("無法儲存音效"))
                return
            sampler.load_profiles()
            lib.reload_user()
            self.profile_created(sid)  # 直接切換過去，馬上就能打字聽

        def export_pack(self, _item):
            picked = pack_panels.choose_export(soundpack.exportable(lib), cfg["profile"])
            if picked is None:
                return
            sid, label, dest = picked
            try:
                soundpack.export_pack(sid, label, dest)
            except OSError:
                self._alert(t("無法匯出"), t("無法寫入這個位置"))

        # ------------------------------------------------ 更新
        def _alert(self, title, text="", buttons=(t("好"),)):
            import ui

            NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
            a = ui.alert(title, text, buttons)
            return int(a.runModal()) - 1000  # 0 = 第一個按鈕

        def _run_bg(self, kind, fn, manual):
            def work():
                try:
                    self._ui_queue.put((kind, fn(), manual))
                except updater.UpdateError as e:
                    self._ui_queue.put(("error", str(e), manual))
                except Exception:  # noqa: BLE001
                    self._ui_queue.put(("error", t("發生未預期的錯誤"), manual))
            self._busy = True
            threading.Thread(target=work, daemon=True).start()

        def start_check(self, manual):
            if self._busy:
                return
            cfg["last_update_check"] = int(time.time())
            self.save_later()
            self._run_bg("checked", updater.latest_release, manual)

        def update_clicked(self, _item):
            if self._busy:
                return
            if self._latest is None:
                self.start_check(manual=True)
            else:
                self.offer_update(self._latest)

        def toggle_auto_update(self, item):
            cfg["auto_update"] = not cfg["auto_update"]
            item.state = int(cfg["auto_update"])
            self.save()

        def offer_update(self, rel):
            notes = i18n.notes(rel.notes)
            notes = notes[:800] + ("…" if len(notes) > 800 else "")
            bundle = app_bundle()
            if bundle is None:
                if self._alert(t("有新版本 v{ver}", ver=rel.version), notes, (t("開啟下載頁面"), t("稍後"))) == 0:
                    from AppKit import NSWorkspace
                    from Foundation import NSURL
                    NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(rel.page_url))
                return
            if self._alert(t("有新版本 v{ver}", ver=rel.version), notes, (t("更新並重新啟動"), t("稍後"))) != 0:
                return
            self.update_item.title = t("下載更新中…")
            self._run_bg("downloaded", lambda: updater.download_verified(rel), True)

        def handle_ui_queue(self):
            while not self._ui_queue.empty():
                kind, payload, manual = self._ui_queue.get()
                self._busy = False
                if kind == "error":
                    self.update_item.title = (t("更新到 v{ver}…", ver=self._latest.version) if self._latest else t("檢查更新…"))
                    if manual:
                        self._alert(t("無法更新"), payload)
                elif kind == "checked":
                    if updater.is_newer(payload.version):
                        self._latest = payload
                        self.update_item.title = t("更新到 v{ver}…", ver=payload.version)
                        if manual:
                            self.offer_update(payload)
                    elif manual:
                        self._alert(t("已是最新版本"), t("目前版本 v{ver}", ver=V.VERSION))
                elif kind == "downloaded":
                    try:
                        updater.install_and_relaunch(payload, app_bundle())
                    except updater.UpdateError as e:
                        self.update_item.title = t("更新到 v{ver}…", ver=self._latest.version)
                        self._alert(t("無法更新"), str(e))
                        continue
                    self.quit()

        # ------------------------------------------------ 輸入監控權限
        def refresh_access(self):
            self.access_item._menuitem.setHidden_(not self.no_access)
            self.refresh_title()

        def open_access(self, _item):
            welcome_window.show(not self.no_access, self.grant_access,
                                self.relaunch if app_bundle() is not None else None)

        def grant_access(self):
            """引導視窗的「打開系統設定」。"""
            self._asked = True
            self._access_fails = 0
            if app_bundle() is not None and listen_access():
                reset_permission(V.BUNDLE_ID)  # 顯示已授權、監聽卻無效：清掉舊授權再要一次
            request_permission()
            subprocess.run(["/usr/bin/open", INPUT_MONITORING_URL], check=False)

        def relaunch(self):
            subprocess.Popen(["/bin/sh", "-c", f"sleep 1; /usr/bin/open {shlex.quote(str(app_bundle()))}"],
                             start_new_session=True)
            self.quit()

        def check_tap_health(self):
            """有權限時每 2 秒確認監聽還在運作；被系統停用就先試著重新啟用，連續兩次都不行就當作沒權限。"""
            self._access_ticks += 1
            if self._access_ticks % 4 or self.secure or tap.paused or tap.tap is None:
                return
            if tap.active():
                self._tap_off = 0
                return
            import Quartz

            Quartz.CGEventTapEnable(tap.tap, True)
            self._tap_off += 1
            if self._tap_off >= 2:
                self._tap_off = 0
                self._probation = False
                self.no_access = True
                self.refresh_access()

        def check_access(self):
            """沒權限時每 2 秒查一次；拿到權限就（重新）建立監聽，連續兩輪都在運作才算恢復。
            打包版權限已開卻一直建不起來，就重新啟動自己（一小時最多一次）。"""
            self._access_ticks += 1
            if self._access_ticks % 4 or not listen_access():
                return
            if tap.active():
                if self._probation:
                    self._probation = False
                    self._access_fails = 0
                    self.no_access = False
                    if self.secure:
                        tap.set_paused(True)
                    self.refresh_access()
                    welcome_window.access_granted()
                else:
                    self._probation = True
                return
            # 監聽不在或被停用：算一次失敗，拆掉重建
            self._probation = False
            self._access_fails += 1
            tap.stop()
            if tap.start() and tap.active():
                self._probation = True
            if app_bundle() is None or self._access_fails < 3 or (welcome_window.visible() and not self._asked):
                return
            # 權限已開但這個行程拿不到（macOS 有時要重開才生效）：自動重開，一小時最多一次，避免循環
            mark = updater.CACHE_DIR.parent / "relaunch"
            try:
                if time.time() - mark.stat().st_mtime < 3600:
                    return
            except OSError:
                pass
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.touch()
            self.relaunch()

        def poll_secure_input(self, _timer):
            self.handle_ui_queue()
            engine.check()
            if self.no_access:
                self.check_access()
            else:
                self.check_tap_health()
            secure = secure_input_enabled()
            if secure != self.secure:
                self.secure = secure
                tap.set_paused(secure)  # 密碼框：整個停掉監聽
                self.refresh_title()

        def quit(self, _item=None):
            if self._save_timer:
                self._save_timer.cancel()
            self.save()
            engine.stop()
            rumps.quit_application()

    app = ZiHaiApp()
    if not listening:  # 選單列準備好之後再顯示授權引導
        rumps.Timer(lambda timer: (timer.stop(), app.open_access(None)), 0.5).start()
    updater.cleanup_cache()
    if cfg["auto_update"] and time.time() - cfg["last_update_check"] > 24 * 3600:
        threading.Timer(15, lambda: app.start_check(manual=False)).start()
    # Timer 每 0.5 秒回到 Python，Ctrl+C 才能被處理
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    app.run()
