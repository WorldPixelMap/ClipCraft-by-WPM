<div align="center">
  <img src="logo.png" alt="Local ClipCraft by WPM Logo" width="84" height="84" />
  <h1>Local ClipCraft by WPM <img src="https://img.shields.io/badge/Version-v1.0.3-38bdf8?style=flat-square" alt="Version v1.0.3" /></h1>
  <p>
    <strong>Turn long YouTube, Twitch, Kick, TikTok &amp; Facebook videos and live streams into viral short clips with word-by-word highlighted captions — 100% locally on your own computer!</strong>
  </p>
  <p>
    No paid APIs • No cloud AI keys • Works on minimal PCs • Universal Human-Face Cam Frame • English, Hindi &amp; Hinglish Captions
  </p>
  <p>
    <a href="https://youtu.be/Nl2jBG7xdjE?si=Z9sV5VlwKUqMNuV6" target="_blank" rel="noopener noreferrer">
      <img src="https://img.shields.io/badge/Watch_Tutorial-YouTube-red?style=for-the-badge&amp;logo=youtube&amp;logoColor=white" alt="Watch Full Tutorial on YouTube" />
    </a>
    &nbsp;
    <a href="https://www.paypal.com/cgi-bin/webscr?cmd=_xclick&amp;business=hmjsarkar%40gmail.com&amp;item_name=Support+Local+ClipCraft+by+WPM&amp;currency_code=USD&amp;no_shipping=1&amp;amount=5.00">
      <img src="https://img.shields.io/badge/Support_Developer-PayPal-0070ba?style=for-the-badge&amp;logo=paypal&amp;logoColor=white" alt="Support Developer via PayPal" />
    </a>
  </p>
</div>

---

![Local ClipCraft by WPM Main Studio](screenshots/1.png)

## ✨ What Can This Tool Do?

- **Zero-Cloud Moment Picker (No AI Needed!)**: Automatically finds the best, funniest, and most exciting parts of any long video using:
  - YouTube's **"Most Replayed"** audience heatmap
  - **Audio Energy & Speech Peaks** (loud reactions, excitement, laughter)
  - **Smart Hook Detection** (questions, exclamations, catchy lines)
  - **Clean Pause Cutting** (never cuts off mid-word!)
  - **Auto-Prepended ~3s Video Hook Teaser** (pulls a punchy highlight teaser from inside the clip to hook viewers immediately, with clean caption separation)
  - **Manual Start/End Range Multi-Clip Generation & Trim/Re-render**: Set manual start and end timestamps to generate your desired number of highlight clips (e.g. 5, 10, up to 50) strictly within that window (or from manual start to video end), plus `mm:ss` or `±1s` nudges to adjust boundaries on individual clips without re-running the whole video.
  - **Dead-Air Jump-Cut Mode**: Optionally strips long silent pauses (`> 0.65s`) automatically while keeping word captions frame-accurate
- **Word-by-Word Highlighted Captions & Inline Editor**:
  - Uses existing platform captions first (**0% AI!**), or falls back to **inbuilt offline Whisper speech models** (`Small`, `Base`, or `Tiny` via **Speech Caption Accuracy**, CPU-friendly with automatic offline fallback) with **frame-locked live A/V alignment**, packet-drop audio resampling, quiet-speech normalization, and multi-segment language detection.
  - Accurate support for **Auto**, **English**, **Hindi (`हिंदी`)** (with automatic Urdu-to-Devanagari conversion), and **Hinglish** (preserving natural English &amp; livestreaming loanwords alongside Romanized Hindi)!
  - Customize **Caption Style** (`Classic Outline`, `Boxed Pill`, `Pop 1–2 Words`, `Clean Minimal`), **Position** (`Bottom`, `Center`, `Top`), **Font Size**, **Highlight Color**, optional **4s Top Hook Banner**, and **`@Watermark`**.
  - **Inline Word Editor**: Fix typos or Hinglish/Hindi spellings directly on any generated clip card and click **Re-burn Clip**.
- **Universal Real-Human Streamer Cam Frame & 50/50 Split-Screen**:
  - Automatically finds the **real human streamer face anywhere in the source video** (top/bottom corners, top-center, bottom-center, mid-left/mid-right edges, center, or floating cams — while filtering out in-game NPCs and static posters!).
  - Supports **9:16 Shorts**, **9:16 Blur**, **16:9 Wide**, and **Split 50/50** (let you choose **Up Part / Top 50%** or **Down Part / Bottom 50%** for the streamer face, with live visual diagram preview!).
  - Smoothly tracks faces edge-to-edge with **no blurry dead bars** and hides the PiP Cam Frame during cutscenes.
- **Hardware GPU Acceleration, Music Ducking & Safe-Zone Preview**:
  - Auto-probes **NVIDIA NVENC**, **Intel Quick Sync (QSV)**, and **AMD AMF** GPU encoders for faster exports with automatic **CPU `libx264`** fallback.
  - Upload an optional **Background Music** track (`.mp3` / `.wav` / `.m4a`) with **auto-ducking** so music dips automatically when someone speaks, plus **Voice Loudness Boost**.
  - Toggle **Shorts / Reels / TikTok Safe-Zone Guides** directly over clip previews to verify captions and watermarks aren't covered by platform UI icons.
- **Live Stream & Multi-Platform Clipping (1,000+ Sites, Batch Queue & Source Caching)**:
  - Clip both **VODs/videos AND ongoing live streams** from **YouTube** (including `@handle/live`, `/channel/.../live`, `/live/<id>`, &amp; optional DVR from-start), **Twitch**, **Kick**, **TikTok Live**, **Facebook Live**, **Instagram**, **X / Twitter**, **Rumble**, **Bilibili**, **CHZZK**, **SOOP**, **DLive**, **Douyu**, **Huya**, **VK Video Live**, **Niconico**, **17LIVE**, **Trovo**, **Odysee**, direct **`.m3u8` / `.mpd` / `rtmp://` / `rtsp://` / `srt://`** feeds, or upload a **Local Video** directly from your PC.
  - Click the **Live Stream** toggle next to the link field (or **Preview** a live URL) to open the **Live Stream Settings** card below the main controls — set **Live Stream Capture Window** (`30s` up to **1 Hour**), **Live Stream Mode** (`Live Now` across all platforms or `From Stream Start` DVR with automatic live-edge fallback), and **Speech Caption Accuracy**. Keep the toggle OFF for normal VOD and local clipping.
  - **Cancel** running/queued jobs anytime, **Delete** old exports from **Recent Local Exports**, optionally **Keep Downloaded Source** inside the job folder, or **Reuse Source Cache** (with per-language subtitle caching) for instant re-clips & trims.
  - Save and switch **Creator Studio Presets** in one click.
- **Optional Local AI Boost (Ollama & LM Studio — Strictly Opt-In)**:
  - Keep **100% Zero AI** by default, or enable local **Ollama** (`127.0.0.1:11434`) or **LM Studio** (`127.0.0.1:1234`) for topic-based moment search (`"find moments about..."`) and viral hook/caption polish.
- **Pre-Edited Reel Captioner**:
  - Already edited your reel? Upload it in the **Caption Your Pre-Edited Reel** section to burn highlighted captions onto the full video without slicing it (supports offline transcription or your own pasted script / `.SRT`!).
- **Ready-to-Post Upload Copy Kit (With Creator, Tool & Developer Credit)**:
  - Generates a **Title**, **YouTube Shorts / Facebook Reels Caption** (automatically including **source creator credit**, `@handle` / channel link, original video link, and **Local ClipCraft by WPM / HMJSarkar tool & developer credit**), and **Hashtags** for every single clip with 1-click **Copy** buttons and **Download All (.ZIP)**.

---

## 📸 Screenshots

| Options, Streamer Cam Frame & 1-Click YouTube Sign-In | Pre-Edited Reel Captioner & Recent Exports |
| :---: | :---: |
| ![Options and Streamer Cam](screenshots/2.png) | ![Pre-Edited Reel Captioner](screenshots/3.png) |

| Face-Tracked 9:16 Clips with Cam Frame | Copy-Paste Titles, Captions & Hashtags |
| :---: | :---: |
| ![Generated Clips](screenshots/4.png) | ![Upload Copy Kit](screenshots/5.png) |

---

## 📺 Full Video Tutorial & Demo

Watch the complete step-by-step video tutorial to see **Local ClipCraft by WPM** in action (installation, clipping, live streams & custom captions):

<div align="center">
  <a href="https://youtu.be/Nl2jBG7xdjE?si=Z9sV5VlwKUqMNuV6" target="_blank" rel="noopener noreferrer">
    <img src="https://img.youtube.com/vi/Nl2jBG7xdjE/maxresdefault.jpg" alt="Local ClipCraft by WPM - Full Video Tutorial & Demo" width="760" style="max-width: 100%; border-radius: 8px;" />
  </a>
  <br /><br />
  <a href="https://youtu.be/Nl2jBG7xdjE?si=Z9sV5VlwKUqMNuV6" target="_blank" rel="noopener noreferrer">
    <img src="https://img.shields.io/badge/Watch_Full_Tutorial-YouTube-red?style=for-the-badge&amp;logo=youtube&amp;logoColor=white" alt="Watch Full Tutorial on YouTube" />
  </a>
</div>

---

## ⚡ Easy Step-by-Step Setup (Windows, macOS & Linux)

You do **not** need to be a programmer to run **Local ClipCraft by WPM**. The single universal [`install.bat`](install.bat) installer automatically sets up **FFmpeg**, **Node.js**, **Python (3.11–3.14)**, a local `.venv`, all Python dependencies in [`requirements.txt`](requirements.txt), and the offline face tracker across **Windows**, **macOS**, and **Linux**.

---

### 🪟 Windows 10 / 11

#### Option A: Double-Click Setup (No Typing Needed!)
1. **Download this project**:
   - Click the green **`Code`** button at the top of [WorldPixelMap/ClipCraft-by-WPM](https://github.com/WorldPixelMap/ClipCraft-by-WPM) → click **`Download ZIP`**.
   - Right-click the ZIP file → **Extract All...** anywhere (for example `C:\ClipCraft`).
2. **Double-click `start.bat`** inside the extracted folder.
   - On the first run, `start.bat` automatically runs **`install.bat`**, which checks/installs **FFmpeg**, **Node.js LTS**, and **Python 3.12** via `winget` (if missing), creates `.venv`, installs/upgrades all packages from [`requirements.txt`](requirements.txt), and caches the YuNet face tracker.
3. Once finished, your browser opens **`http://127.0.0.1:8000`** automatically!

#### Option B: Terminal Setup (PowerShell or CMD)
1. **Clone and open the folder**:
   ```powershell
   git clone https://github.com/WorldPixelMap/ClipCraft-by-WPM.git
   cd ClipCraft-by-WPM
   ```
2. **Run the installer** (also upgrades all packages anytime you re-run it):
   ```powershell
   .\install.bat
   ```
3. **Launch the app**:
   ```powershell
   .\start.bat
   ```
   Then open **`http://127.0.0.1:8000`** if your browser did not open automatically.

---

### 🍎 macOS (Apple Silicon & Intel)

1. **Open Terminal** (`Cmd + Space` → type `Terminal`) and clone (or unzip and `cd` into) the project folder:
   ```bash
   git clone https://github.com/WorldPixelMap/ClipCraft-by-WPM.git
   cd ClipCraft-by-WPM
   ```
2. **Run the universal installer**:
   ```bash
   bash install.bat
   ```
3. **If Homebrew is not installed yet**:
   - The terminal will list any missing tools (`ffmpeg`, `node`, `python@3.12`) and ask:
     `Install Homebrew first? Type Y and press Enter to install (anything else cancels):`
   - Type **`Y`** and press **Enter** (and follow any macOS password / Xcode Command Line Tools prompts).
   - Homebrew will install automatically, load into your shell, install the missing tools, create `.venv`, install/upgrade all packages from [`requirements.txt`](requirements.txt), and cache the face tracker.
4. **Start the app**:
   ```bash
   .venv/bin/python run.py
   ```
5. Open **`http://127.0.0.1:8000`** in your browser. *(Re-run `bash install.bat` anytime to update packages.)*

---

### 🐧 Linux (Ubuntu/Debian, Fedora/RHEL & Arch)

1. **Open your terminal** and clone (or unzip and `cd` into) the project folder:
   ```bash
   git clone https://github.com/WorldPixelMap/ClipCraft-by-WPM.git
   cd ClipCraft-by-WPM
   ```
2. **Run the universal installer**:
   ```bash
   bash install.bat
   ```
3. **Approve system package installation if prompted**:
   - The installer detects your package manager (`apt-get` on Ubuntu/Debian, `dnf` on Fedora/RHEL, or `pacman` on Arch) and uses `sudo` (if not root) to install missing **FFmpeg**, **Node.js**, and **Python (3.11–3.14)** + `venv`.
   - It then creates `.venv`, installs/upgrades all packages from [`requirements.txt`](requirements.txt), and caches the face tracker.
4. **Start the app**:
   ```bash
   .venv/bin/python run.py
   ```
5. Open **`http://127.0.0.1:8000`** in your browser. *(Re-run `bash install.bat` anytime to update packages.)*

---

<details>
<summary><strong>Manual `requirements.txt` Install (Optional — Click to expand)</strong></summary>

If you already have **FFmpeg**, **Node.js**, and **Python 3.11–3.14** installed:
```bash
pip install --upgrade -r requirements.txt
python run.py
```
*(Use `python3` instead of `python` on macOS/Linux if needed.)*

</details>

> **Note on First Clip:** The very first time a video or live stream has no matching captions and falls back to offline transcription, the app automatically downloads and caches the selected offline Whisper model inside `models/` (`faster-whisper-base` ~139 MB for Auto/English, `faster-whisper-small` ~460 MB for Hindi/Hinglish when online, or falls back offline to `faster-whisper-tiny` ~75 MB). After caching, everything works completely offline! *(Hugging Face Hub may log a harmless `"unauthenticated requests / HF_TOKEN"` notice during the first download — no token is required.)*

---

## 🎮 How to Use It (Step-by-Step)

### Option A: Auto-Clip Any Live Stream, YouTube, Twitch, or Stream Video
1. **Paste a Link**: Copy any video, VOD, or **live stream** link (YouTube `@handle/live`, Twitch channel, Kick channel, TikTok Live, Facebook Live, CHZZK, SOOP, Bilibili, `.m3u8`, `rtmp://`, etc.) and paste it into the link box (or click **Preview** to inspect live status, DVR support &amp; captions first).
   - *Clipping a live stream?* Click the **Live Stream** toggle button right after the link field (or click **Preview** on a live link) to reveal the **Live Stream Settings** card below the main controls — choose your **Live Stream Capture Window** (`30s`–`1 Hour`, default `2 min`), **Live Stream Mode** (`Live Now` or `From Stream Start` DVR if supported), and **Speech Caption Accuracy**. Leave the toggle OFF for normal VOD/local clipping!
   - *Don't want to paste a link?* Click **Local Video** next to Preview to pick a video already saved on your computer!
2. **Choose How Many Clips**: Enter any number (**1–50**), use the **− / +** buttons, or click quick presets (**1**, **3**, **5**, **10**, **25**, **50**) to choose how many clips you want.
3. **Choose Format & Captions**:
   - **Clip Format**: Pick `9:16 Shorts`, `9:16 Blur` (great for tutorials), `Split 50/50`, or `16:9 Wide`, plus toggle **Auto Hook Clip** (~3s teaser).
   - **Highlighted Captions**: Keep **Word Highlight ON**, pick your highlight color (Yellow, Cyan, Lime, or Coral), and pick your **Caption Language** (`Auto`, `English`, `Hindi`, or `Hinglish`).
4. **Optional — Streamer Cam Frame (PiP)**:
   - Clipping a gaming stream or reaction video? Under **Detect Real Human Face From**, pick **`Auto-Detect Real Face (Anywhere — Recommended)`** — or choose a specific area (`Top-Left`, `Top-Right`, `Bottom-Left`, `Bottom-Right`, `Top-Center`, `Bottom-Center`, `Mid-Left`, `Mid-Right`, or `Center`) — then pick which corner under **Place Cam Frame In**!
5. **Click the Big Yellow Button**: Click **Pick Best Moments & Generate Clips**. Live progress (including live capture elapsed timer) and generated clips appear directly underneath!
6. **Preview, Copy & Download**:
   - Watch your clips directly in the browser, toggle **Safe Zones**, or click **✂ Trim & Edit Captions** on any clip to fine-tune boundaries or fix wording.
   - Switch between **YouTube** and **Facebook** inside **Upload Copy Kit** and click **Copy Full Post** to copy the title, caption, and hashtags in one click.
   - Click **Download MP4**, **Download .SRT**, or use the top-right **Download All (.ZIP)** and **Open Output Folder** buttons!

---

### Option B: Add Highlighted Captions to a Pre-Edited Reel
1. Scroll down to **Caption Your Pre-Edited Reel**.
2. Drag & drop (or click to browse) your already-edited `.mp4` / `.mov` / `.mkv` / `.webm` reel.
3. Choose **Caption Language** (`Auto`, `English`, `Hindi`, or `Hinglish`), **Highlight Color**, and **Reel Size** (`Keep Original` keeps your exact edit untouched!).
4. *(Optional)* Open **Optional: Paste Custom Script / .SRT** to paste your own script for **100% Zero-AI** caption syncing, or add an `@YourHandle` watermark.
5. Click **Add Highlighted Captions to Reel** and download your finished video!

---

## 🔐 Why Might You Need to Sign in to YouTube? (And How It Works)

You do **not** always need to sign in — many videos work immediately without logging in. However, YouTube sometimes asks to verify you are a real person (*"Sign in to confirm you're not a bot"*) because:
- **Anti-Bot & IP Rate Limits:** If several videos are downloaded quickly from your Wi-Fi / ISP IP (or you're using a VPN, shared network, or school/office Wi-Fi), YouTube blocks anonymous downloads until you prove you are signed in.
- **Account-Checked Videos:** Some videos (or high-quality streams) require an active logged-in YouTube session before YouTube allows fetching the video and subtitles.
- **100% Private & Local:** When you sign in, you log in directly on Google's official sign-in page inside an isolated popup window. **Local ClipCraft by WPM never sees or saves your password** — it only saves your temporary session cookies locally on your own computer in `cookies.txt` (ignored by Git), and you can click **Sign Out** anytime to delete them.

### How to Sign In (1 Click):
1. Click the **`Sign in to YouTube`** button at the top-right of the app (or inside the error banner if YouTube asks).
2. Sign into your Google/YouTube account normally in the popup browser window.
3. As soon as sign-in finishes, the popup closes automatically, saves `cookies.txt` locally, and the top-right badge turns green (**`YouTube Signed In`**).
4. Paste your YouTube link and click **Pick Best Moments & Generate Clips**!

*(Prefer not to sign in? You can also upload/paste a Netscape `cookies.txt` file, pick Firefox inside Options, clip Twitch/Kick/Facebook links, or click **Local Video** to clip files already on your PC.)*

---

## 📁 Project Structure

```text
├── app/
│   ├── main.py             # FastAPI server, API routes, favicon, ZIP export & SSE stream
│   ├── pipeline.py         # Job manager, single-fetch orchestration & saved history
│   ├── youtube_service.py  # Multi-platform VOD & live-stream capture + subtitle parsers
│   ├── youtube_auth.py     # 1-click isolated YouTube sign-in & cookie exporter
│   ├── moment_detector.py  # 100% Zero-AI highlight ranker (heatmap + audio DSP + hooks)
│   ├── caption_engine.py   # Multi-model Whisper, EN/HI/Hinglish sync & ASS karaoke builder
│   ├── face_tracker.py     # Offline CPU YuNet real-human face tracker & box detector
│   ├── video_renderer.py   # FFmpeg reframer, edge-to-edge Cam Frame PiP & caption burner
│   ├── social_suggester.py # Zero-AI Title, Caption (with Creator Credit) & Hashtag generator
│   ├── ollama_service.py   # Strictly optional local Ollama & LM Studio client
│   └── models.py           # Pydantic request/response schemas
├── static/
│   ├── index.html          # Offline-ready dark creator studio UI
│   ├── styles.css          # Custom responsive styling (no external CDN dependencies)
│   └── app.js              # Client logic, live SSE progress & Upload Copy Kit
├── screenshots/            # UI & output previews (1.png – 5.png)
├── tests/
│   └── test_clipper.py     # Automated unit & synthetic pipeline test suite
├── install.bat             # Universal 1-command installer (Windows, macOS & Linux)
├── start.bat               # One-click Windows launcher (auto-installs on first run)
├── run.py                  # Cross-platform Python entrypoint (python run.py)
├── requirements.txt        # Python dependencies
├── pyproject.toml          # Project configuration
├── logo.png                # Project icon
├── favicon.png             # World Pixel Map icon & browser favicon
└── LICENSE                 # Proprietary Use-Only License
```

---

## 🧪 Running Tests (For Developers)

**Windows:**
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**macOS & Linux:**
```bash
.venv/bin/python -m unittest discover -s tests -v
```

---

## 📄 License

**Proprietary — Use Only (All Rights Reserved).**  
You may only use this tool as provided. Modifying, reselling, redistributing, hosting as a service, or any other use without explicit prior written permission from **World Pixel Map** is strictly prohibited. See [LICENSE](LICENSE) for full terms.

---

## 💖 Support This Project

**Local ClipCraft by WPM** is 100% free with zero API subscriptions. If this tool helps you grow your channel or saves you editing hours, you can support the developer via PayPal:

[![Support Developer via PayPal](https://img.shields.io/badge/Support_via_PayPal-hmjsarkar%40gmail.com-0070ba?style=for-the-badge&logo=paypal&logoColor=white)](https://www.paypal.com/cgi-bin/webscr?cmd=_xclick&business=hmjsarkar%40gmail.com&item_name=Support+Local+ClipCraft+by+WPM&currency_code=USD&no_shipping=1&amount=5.00)

*(PayPal Email: `hmjsarkar@gmail.com`)*

---

## 🙏 Credits & Developer

<div align="center">
  <img src="favicon.png" alt="World Pixel Map" width="48" height="48" />
  <br />
  <strong>Created by <a href="https://worldpixelmap.in/">World Pixel Map</a></strong>
  <br />
  Developer: <strong>HMJSarkar</strong>
  <br /><br />
  <a href="https://youtu.be/Nl2jBG7xdjE?si=Z9sV5VlwKUqMNuV6" target="_blank" rel="noopener noreferrer">📺 Video Tutorial</a> •
  <a href="https://www.paypal.com/cgi-bin/webscr?cmd=_xclick&amp;business=hmjsarkar%40gmail.com&amp;item_name=Support+Local+ClipCraft+by+WPM&amp;currency_code=USD&amp;no_shipping=1&amp;amount=5.00">💙 Support (PayPal)</a> •
  <a href="https://worldpixelmap.in/">🌐 Website</a> •
  <a href="https://www.facebook.com/HMJSarkar">📘 Facebook</a> •
  <a href="https://www.instagram.com/hmjsarkar">📸 Instagram</a> •
  <a href="https://github.com/WorldPixelMap">💻 GitHub</a>
</div>
