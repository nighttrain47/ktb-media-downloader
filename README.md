[English](README.md) · [Tiếng Việt](README.vi.md)

# KTB Media Downloader v3.0

A lightweight, **local-only** web UI media downloader powered by `yt-dlp` and `FFmpeg`.  
Zero extra backend or frontend frameworks — built with Python standard library (`ThreadingHTTPServer` + SSE) and vanilla HTML/CSS/JS using ported **Lucian UX/UI Prompt** components.

## Features

- **Video, Audio, Subtitles (SRT) & Thumbnail** downloads from YouTube, playlists, X (Twitter), TikTok, Instagram, and 1000+ sites supported by `yt-dlp`.
- **Batch Import & Playlist Picker**: paste multiple URLs at once or selectively enqueue videos from a playlist.
- **Advanced Cookies (Members-only / Age-restricted)**:
  - `None` (anonymous)
  - `Browser + Profile` (auto-detects Windows profiles for Firefox, Chrome, Edge, and Brave)
  - `cookies.txt` drag-and-drop upload (Netscape format validated, ≤ 5 MB, stored locally in `cookies/`)
- **Bilingual UI (EN / VI)** + **Light / Dark theme**: choose **English** or **Tiếng Việt** on first launch and switch anytime via `EN / VI` in the header, with circular-reveal theme transition, responsive down to 375px mobile width, keyboard navigation, and `prefers-reduced-motion` support.
- **Live Queue & Logs**: concurrent downloads (`MAX_CONCURRENT = 2`), real-time SSE progress, **Stop all** (halt all active and pending items in one click), cancel/retry/clear controls, and environment health indicator (`yt-dlp`, `yt-dlp-ejs`, `FFmpeg`, JS runtime).
- **Local `bin/` Support**: optionally place `ffmpeg.exe` and `deno.exe`/`node.exe` inside a local `bin/` folder instead of editing system `PATH`.
- **YouTube EJS Ready**: enables `deno`, `node`, `bun`, and `quickjs` automatically to solve player challenges.

## Quick Start (Windows)

1. Install **Python 3.10+** from [python.org](https://www.python.org/downloads/) (check *"Add Python to PATH"*).
2. Double-click **`setup.bat`** once to create `.venv`, install `yt-dlp[default]`, and check `FFmpeg` / JS runtime.
   - Optional recommended installs via PowerShell/CMD:
     ```powershell
     winget install Gyan.FFmpeg
     winget install DenoLand.Deno
     ```
3. Double-click **`run.bat`** — your default browser opens automatically at `http://127.0.0.1:8765`.

### Manual / Cross-Platform Run

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install --upgrade -r requirements.txt
python server.py
```

Flags: `python server.py --port 8765 --no-browser`

## Downloading Members-Only / Age-Restricted Videos

1. Open the **Cookies** card on the right side.
2. Select **Browser** → choose **`Firefox`** (recommended on Windows) and your signed-in profile, **or** select **`cookies.txt`** and drop an exported Netscape-format cookie file.
   - *Note*: Chrome, Edge, and Brave on Windows lock their cookie database while running and use App-Bound Encryption, which often blocks automated reads. Use **Firefox** or export `cookies.txt` if Chromium cookies fail.

## Updating `yt-dlp`

YouTube changes player scripts frequently. Whenever extraction fails with errors like *"The page needs to be reloaded."*, run **`update.bat`** (or `pip install -U "yt-dlp[default]"`).

## Running Tests

```bash
python -m unittest discover -s tests -v
```

Includes offline unit tests (`tests/test_downloader.py`) and local HTTP/SSE/security integration tests (`tests/test_server.py`).

## Security & Privacy Notes

- The server binds **strictly to `127.0.0.1`** — it is not exposed to your LAN or the internet.
- Your cookies and settings stay strictly on your local disk.
- Do not host this app publicly (it reads local browser cookies and opens local folders).

## Credits & License

- **License**: [MIT](LICENSE)
- **UI Components**: ported from [Lucian UX/UI Prompt](https://lucianlabs.dev/uxui-prompt/) (MIT License © 2026 Seokwoooo) — elements `#219`, `#416`, `#025`, `#031`, `#432`, `#004`, `#083`, `#070`, `#072`, `#440`, `#436`, `#238`.
- **Media Engine**: [yt-dlp](https://github.com/yt-dlp/yt-dlp) and [FFmpeg](https://ffmpeg.org/).
