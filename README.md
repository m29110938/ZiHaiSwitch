# 自嗨軸 ZiHaiSwitch

繁體中文 ｜ [English](README.en.md)

macOS 狀態列小工具：打字時在耳機裡播放機械鍵盤音效。無聲鍵盤也能有青軸的爽感。

[![示範影片：點一下播放有聲版](docs/demo.gif)](docs/demo.mp4)

**▶ [播放有聲版](docs/demo.mp4)**（22 秒，5 種內建音效）

- 5 種真實錄音音效：茶軸、青軸、紅軸、黑軸、打字機
- 按下到出聲約 5ms，按下、放開各有一聲
- 可匯入自己的音效（wav / mp3 / m4a / aiff / flac），每個按鍵都能個別設定
- 用手機錄一段自己實體鍵盤的打字聲，自動切片成一組音效，帶進無聲鍵盤
- 音效包：把自己的音效匯出成一個檔案分享，別人匯入就能用
- 可設定登入時自動啟動（macOS 13 以上）
- 閒置 CPU 約 0.3%，不影響電腦自動睡眠；安裝檔約 23～27MB
- 內建檢查更新，新版本經簽章驗證後一鍵安裝
- 介面有繁體中文和英文，跟隨系統語言

## 下載安裝

1. 到 [Releases](../../releases) 下載最新版：M1 以後的 Mac 選 `…-macos-arm64.zip`，Intel Mac 選 `…-macos-x86_64.zip`
2. 解壓縮，把 `ZiHaiSwitch.app` 拖到「應用程式」資料夾
3. 第一次開啟：因為沒有 Apple 開發者簽章，macOS 會擋下來
   - 在 App 上按右鍵 → 打開 → 打開
   - 或到「系統設定 → 隱私權與安全性」，在下方按「強制打開」
4. 照畫面上的步驟允許「輸入監控」
5. 狀態列出現 8-bit 喇叭圖示就完成了

需求：macOS 12 以上（Apple 晶片或 Intel）。

## 隱私與安全

- **不記錄任何按鍵內容**：只判斷按鍵類型（一般鍵、空白鍵、Enter…）來決定播哪個聲音，不轉成文字、不存檔、不輸出
- **密碼框自動停止**：系統進入「安全輸入」（輸入密碼、sudo）時，整個停止監聽
- **只監聽、不攔截**：使用 listen-only 事件監聽，不會修改或注入任何按鍵
- **不上傳任何資料**：唯一的網路連線是檢查更新（GitHub Releases），每天最多一次，可在選單關閉「自動檢查更新」
- **更新檔簽章驗證**：每個版本都以發版者的 Ed25519 私鑰簽章，App 內建公鑰驗證；檔案被竄改、來源不是 GitHub、或版本比目前舊，一律拒絕安裝

> 每次更新後，macOS 可能會要求重新開啟「輸入監控」權限（因為沒有 Apple 開發者簽章）。

## 從原始碼執行

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py              # 狀態列 App
.venv/bin/python main.py --selftest   # 不需權限：播放全部音效、印出延遲
.venv/bin/python -m unittest          # 自動化測試（不需權限、喇叭或網路）
```

從終端機執行時，「輸入監控」權限要授予啟動 Python 的那個 App（Terminal、iTerm、VS Code…），授權後完全結束再重開。

程式架構、低延遲規範、隱私規則等開發細節寫在 [CLAUDE.md](CLAUDE.md)。

## 參與貢獻

歡迎任何腦洞：新音效、新功能、改介面、修 bug 都可以。

- **回報問題／許願**：開 [Issue](../../issues)，附上 macOS 版本與重現步驟
- **改程式**：fork → 開分支 → 改完跑 `python -m unittest` 和 `main.py --selftest` → 發 Pull Request
- **介面文字**：程式裡用 `t("中文")`，英文加在 `i18n.py`
- **新增內建音效**：只收 CC0 或可商用授權的錄音，用 `tools/slice_recording.py` 切片，並把來源與授權記錄到 [SOUND_SOURCES.md](SOUND_SOURCES.md)

不能違反的規則（PR 一律檢查）：

1. 不讀取、不儲存、不輸出任何按鍵內容（只能用 keycode 判斷按鍵類型）
2. 只監聽、不攔截或修改按鍵事件；安全輸入（密碼框）時必須停止監聽
3. 除了檢查更新，不加入任何網路連線、遙測或資料上傳
4. 不放寬更新的簽章驗證
5. 不明顯增加閒置 CPU 與 App 體積；新增執行時依賴要說明理由

## 發佈自己的改版

MIT 授權允許你改完後自己發佈。為了不和原版的自動更新混在一起，發佈前請先：

1. `version.py`：`UPDATE_REPO` 改成你的 GitHub repo，`BUNDLE_ID` 改成你自己的（例如 `com.yourname.zihaiswitch`）
2. 產生你自己的簽章金鑰（公鑰會自動寫入 `version.py`）：

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python tools/release.py keygen
```

私鑰存在你電腦的 `~/.zihaiswitch/`，不要放進 git。

## 發版

1. 改 `version.py` 的 `VERSION`，並在 `CHANGELOG.md` 加上該版本的段落（中文在前、英文在後，中間用一行 `---` 分隔），commit 並 push
2. 第一次先建立打包環境（下載 Apple 晶片與 Intel 兩套 Python 到 `.build-env/`）：`.venv/bin/python tools/build_env.py`
3. 打包兩種架構、簽章並發佈成 GitHub Release（需要先安裝 [GitHub CLI](https://cli.github.com/) 並 `gh auth login`）：

```bash
.venv/bin/python tools/release.py ship
```

只想打包不發佈用 `build`；已經打包好要發佈用 `publish`。沒有 gh 的話，也可以手動到 GitHub 新增 Release（tag `v版本號`），上傳 `dist/` 裡兩種架構的 `.zip` 與 `.zip.sig`（檔名不要改），說明貼 `dist/release-notes.md`。

使用到的技術整理在 [docs/TECH.md](docs/TECH.md)。若有用 Obsidian，可執行 `tools/obsidian_sync.py --dir <vault 資料夾>`，之後每次發佈會自動把功能、技術與版本紀錄同步成一篇筆記。

## 授權

程式碼以 [MIT License](LICENSE) 釋出，可自由使用、修改、商用與再發佈，請保留版權聲明。

內建音效全部是 CC0 授權的錄音，來源見 [SOUND_SOURCES.md](SOUND_SOURCES.md)。
