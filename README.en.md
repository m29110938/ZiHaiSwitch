# ZiHaiSwitch

[繁體中文](README.md) ｜ English

A macOS menu bar app that plays real mechanical keyboard sounds as you type. Keep your quiet keyboard and still enjoy the click.

[![Demo: click to play with sound](docs/demo.gif)](docs/demo.mp4)

**▶ [Watch with sound](docs/demo.mp4)** (22 seconds, all five built-in sounds)

- Five sounds recorded from real keyboards: brown, blue, red and black switches, plus a typewriter
- About 5 ms of output latency through the headphone jack, with separate press and release sounds
- Import your own sounds (wav / mp3 / m4a / aiff / flac) and set each key individually
- Record yourself typing on your favorite keyboard, and the app slices the recording into a sound set
- Sound packs: export your sounds as a single file for others to import
- Can open at login (macOS 13 or later)
- About 0.3% CPU when idle, and it doesn’t keep your Mac awake
- Built-in updates with signature verification
- English and Traditional Chinese, following your system language

## Install

1. Download the latest version from [Releases](../../releases): `…-macos-arm64.zip` for Apple silicon (M1 or later), `…-macos-x86_64.zip` for Intel Macs
2. Unzip it and drag `ZiHaiSwitch.app` to your Applications folder
3. The app isn’t signed with an Apple Developer ID, so macOS blocks it the first time you open it. To allow it, either:
   - Right-click the app, choose Open, then Open again
   - Or go to System Settings → Privacy & Security and click “Open Anyway” near the bottom
4. Follow the on-screen steps to allow Input Monitoring
5. You’re ready when the 8-bit speaker icon appears in the menu bar

Requires macOS 12 or later, on Apple silicon or Intel.

## Privacy and security

- **Never records what you type.** The app only checks which kind of key was pressed (regular, Space, Enter…) to pick a sound. Keys are never turned into text, saved or logged
- **Stops in password fields.** Listening is turned off completely while macOS secure input is active, such as in password fields and `sudo`
- **Listens only.** It uses a listen-only event tap, so it can’t change or inject key presses
- **Uploads nothing.** The only network connection is the update check against GitHub Releases, at most once a day. You can turn it off in the menu
- **Verified updates.** Every version is signed with an Ed25519 key. Files that were tampered with, come from outside GitHub, or are older than your version are rejected

> macOS may ask you to allow Input Monitoring again after an update, because the app has no Apple Developer ID signature.

## Run from source

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py              # menu bar app
.venv/bin/python main.py --selftest   # plays every sound and prints latency, no permission needed
.venv/bin/python -m unittest          # automated tests, no permission, speakers or network needed
```

When you run it from a terminal, grant Input Monitoring to the app that launches Python (Terminal, iTerm, VS Code…), then quit and reopen that app.

## Contributing

Wild ideas are welcome: new sounds, features, design changes and bug fixes.

- **Bugs and requests**: open an [issue](../../issues) with your macOS version and steps to reproduce
- **Code**: fork, create a branch, run `python -m unittest` and `main.py --selftest`, then open a pull request
- **Text**: write UI text in Chinese as `t("…")` and add the English to `i18n.py`. If you only know English, open the pull request anyway and we’ll help with the Chinese
- **Built-in sounds**: recordings must be CC0 or licensed for commercial use. Slice them with `tools/slice_recording.py` and list the source and license in [SOUND_SOURCES.md](SOUND_SOURCES.md)

Every pull request must follow these rules:

1. Never read, store or output what was typed. Use key codes only to tell the kind of key
2. Listen only: never block or change key events, and always stop during secure input
3. No network connections, telemetry or uploads other than the update check
4. Never weaken update signature verification
5. Don’t noticeably increase idle CPU or app size, and explain any new runtime dependency

Code comments and [CLAUDE.md](CLAUDE.md) (architecture and development notes) are in Chinese.

## Publishing your own version

The MIT License lets you publish a modified version. To keep it separate from this app’s updates, first:

1. In `version.py`, set `UPDATE_REPO` to your GitHub repo and `BUNDLE_ID` to your own ID, such as `com.yourname.zihaiswitch`
2. Create your own signing key (the public key is written to `version.py` for you):

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python tools/release.py keygen
```

The private key is stored in `~/.zihaiswitch/`. Never commit it.

## License

The code is released under the [MIT License](LICENSE). All built-in sounds are CC0 recordings, listed in [SOUND_SOURCES.md](SOUND_SOURCES.md).
