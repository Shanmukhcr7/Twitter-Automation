# Twitter Viral Content Automation Engine

An automated, modular Python worker that discovers trending content, scores its viral potential with AI, rewrites it into an engaging post, attaches native tweet media when available, and posts to X/Twitter automatically via headless Chromium.

## How It Works

- **Trends (`scrapers/trends_scraper.py`)**: Fetches Google Trends RSS (`geo=IN`) to avoid datacenter JSON blocks.
- **Twitter/X (`scrapers/twitter_scraper.py`)**: Health-checks Nitter RSS instances from the server's IP and scrapes recent tweets from configured accounts in `config/settings.py`.
- **News (`scrapers/news_scraper.py`)**: Concurrently parses configured RSS/Atom news feeds.
- **Viral Detector (`detector/viral_detector.py`)**: Scores candidates heuristically against engagement + trends + breaking keywords, then ranks top candidates via NVIDIA NIM (`meta/llama-3.3-70b-instruct`).
- **Content & Media (`generator/`, `media/`)**: Generates tweet copy and hashtags with rule-based fallbacks, and downloads native tweet images directly when present.
- **Poster (`poster/twitter_poster.py`)**: Uses Playwright Chromium with your X `auth_token` cookie to publish posts without X API paywalls.
- **Scheduler (`scheduler/task_scheduler.py`)**: Posts 1 tweet every 3 hours during active hours (`08:00–23:59 IST`) plus a news post at `09:00` and `21:00` IST, deduplicating via `data/posted_history.json`.

## Environment Setup

1. Copy `.env.example` to `.env` for local runs:
   ```bash
   cp .env.example .env
   ```
2. Fill in:
   - `NVIDIA_API_KEY` — Your NVIDIA NIM API key
   - `TWITTER_ACCESS_TOKEN` — Your X/Twitter `auth_token` browser cookie value (from DevTools → Application → Cookies → `https://x.com` → `auth_token`)

## Local Usage

```bash
pip install -r requirements.txt
playwright install chromium

# Single run
python main.py

# Background scheduler
python -m scheduler.task_scheduler
```

## Deploying on Hostinger KVM 4 via Coolify

1. **Push** this repository to GitHub.
2. **Create Resource** in Coolify → **Projects** → **+ New Resource** → select your GitHub repo (`main` branch).
3. **Build Pack**: Choose **Dockerfile** (recommended for a single worker container).
4. **Disable Port / Healthcheck**: This bot is a background worker with no HTTP server. Leave ports/domains empty and disable HTTP healthchecks so Coolify does not mark it unhealthy waiting for an HTTP port.
5. **Environment Variables** (Coolify **Environment Variables** tab):
   - `NVIDIA_API_KEY`
   - `TWITTER_ACCESS_TOKEN` (set to your X `auth_token` cookie)
   - `TZ=Asia/Kolkata`
6. **Persistent Storage** (Coolify **Storages** tab — prevents duplicate tweets after redeploys):
   - Mount a persistent volume to `/app/data`
   - Mount a persistent volume to `/app/logs`
7. **Deploy**: Click **Deploy** and monitor live output in Coolify's **Logs** tab.
