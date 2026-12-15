# Faceless Clipping & Auto-Posting Pipeline

Local, low-cost Python pipeline that:
1. Downloads long-form videos (podcasts, streams, YouTube) via `yt-dlp`
2. Transcribes audio locally with word-level timestamps via `faster-whisper`
3. Picks the best 25–58s viral moments using Gemini (free tier), OpenAI-compatible APIs, or a zero-API local heuristic
4. Renders 9:16 (`1080x1920`) vertical clips with burned-in yellow-highlighted captions via `FFmpeg`
5. Auto-posts to **YouTube Shorts** (YouTube Data API v3) and **Instagram Reels** (Instagram Graph API)

---

## 1. Quick Start

```powershell
# Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# Copy the environment template and fill in your keys
Copy-Item .env.example .env

# Render 3 vertical clips locally (no posting yet)
python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --clips 3 --crop-mode blur
```

Rendered MP4s and a JSON manifest are saved in `output/`.

---

## 2. API Setup

### A. Viral Clip Selection (Optional, Recommended)
- **Gemini (Free Tier):** Get a key from [Google AI Studio](https://aistudio.google.com/apikey) and set `GEMINI_API_KEY` in `.env`.
- **OpenAI / Groq / Ollama:** Set `OPENAI_API_KEY` (and `OPENAI_BASE_URL` / `OPENAI_MODEL` if using Groq or local Ollama).
- If neither key is set, the pipeline automatically falls back to a local speech-density & hook-word heuristic.

### B. YouTube Shorts Auto-Posting
1. Open [Google Cloud Console](https://console.cloud.google.com/), create a project, and enable **YouTube Data API v3**.
2. Configure the **OAuth consent screen** (External, add your Google account as a Test User).
3. Create **OAuth 2.0 Client ID** (Application type: **Desktop app**), download the JSON, and save it as `client_secret.json` in `e:\clipping\`.
4. Run with `--post youtube` — the first run opens a browser to authorize and saves `token.json` for unattended future uploads.

> **Tip:** `YOUTUBE_PRIVACY_STATUS` defaults to `private` in `.env.example` so you can verify your first uploads before switching to `public`.

### C. Instagram Reels Auto-Posting
1. Switch your Instagram account to **Business** or **Creator** and link it to a Facebook Page.
2. Create an app in [Meta for Developers](https://developers.facebook.com/) with `instagram_basic`, `instagram_content_publish`, and `pages_show_list` permissions.
3. Put `IG_USER_ID` and a long-lived `IG_ACCESS_TOKEN` in `.env`.
4. Because Meta's Graph API fetches the MP4 from a public HTTPS URL, serve `output/` over HTTPS during posting (for example: `python -m http.server 8000 --directory output` + `cloudflared tunnel --url http://localhost:8000`, then set `PUBLIC_VIDEO_BASE_URL` to the tunnel URL).

### D. Postiz (Recommended Unified Scheduler — `github.com/gitroomhq/postiz-app`)
Postiz lets you upload once and publish or schedule to both **YouTube Shorts** and **Instagram Reels** without needing a separate public HTTPS tunnel for Instagram.
1. Use [Postiz Cloud](https://postiz.com) or self-host `github.com/gitroomhq/postiz-app` with Docker.
2. Connect your YouTube and Instagram channels in the Postiz dashboard.
3. Copy your API key and channel integration IDs into `.env`:
   - `POSTIZ_API_KEY`
   - `POSTIZ_BASE_URL` (`https://api.postiz.com` or your self-hosted URL)
   - `POSTIZ_YOUTUBE_ID`
   - `POSTIZ_INSTAGRAM_ID`
4. Run with `--post postiz` (or add `--schedule 2026-12-16T14:00:00Z` to schedule).

### E. Optional `ClipsAI` Engine (`github.com/ClipsAI/clipsai`)
By default, `main.py` uses `--engine fast` (`faster-whisper` + `FFmpeg` + Gemini/OpenAI), which runs out-of-the-box on Python 3.13.
If you want to use `ClipsAI`'s `ClipFinder` + speaker-diarization `resize()` (requires Python 3.10/3.11 + `clipsai` + `whisperx` + `HF_TOKEN`):
```powershell
python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --engine clipsai --clips 3
```

---

## 3. Useful Commands

```powershell
# Render 3 clips with center-crop and upload to YouTube (private)
python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --clips 3 --post youtube

# Render 2 clips with blurred background and post to both YouTube & Instagram
python main.py --url "https://www.youtube.com/watch?v=VIDEO_ID" --clips 2 --crop-mode blur --post youtube instagram --privacy public
```
