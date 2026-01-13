# RSS to Bluesky Bot

A lightweight, self-hosted bot that monitors an RSS feed and automatically posts new articles to a Bluesky profile.

## Features

- 📰 Monitors any RSS feed for new articles
- 🦋 Posts to Bluesky with title, description snippet, and clickable link
- 💾 Persistent state tracking (won't repost articles after restarts)
- 🐳 Runs on Synology NAS via Portainer
- ⚡ Minimal setup — no image building required

---

## Prerequisites

- Synology NAS with Docker package installed
- Portainer running (or Docker Compose access)
- A Bluesky account

---

## Setup Guide

### Step 1: Create Folder Structure on Synology

Using **File Station**, create these folders:

```
/volume1/docker/rss-to-bluesky/
/volume1/docker/rss-to-bluesky/data/
```

> 💡 Your volume might be different (e.g., `/volume2/`). Check in File Station.

---

### Step 2: Upload the Python Script

Upload `rss_to_bluesky.py` to:

```
/volume1/docker/rss-to-bluesky/rss_to_bluesky.py
```

---

### Step 3: Create a Bluesky App Password

1. Go to [bsky.app](https://bsky.app) and log in
2. Navigate to **Settings** → **App Passwords**
3. Click **Add App Password**
4. Name it (e.g., "RSS Bot") and click **Create**
5. **Copy the password** — format: `xxxx-xxxx-xxxx-xxxx`

> ⚠️ **Important:** Use an App Password, NOT your main account password!

---

### Step 4: Deploy via Portainer Stack

1. Open **Portainer** (usually `http://your-synology-ip:9000`)
2. Go to **Stacks** → **Add Stack**
3. Enter a name: `rss-to-bluesky`
4. Paste the following YAML in the **Web editor**:

```yaml
services:
  rss-to-bluesky:
    image: python:3.12-slim
    container_name: rss-to-bluesky
    restart: unless-stopped
    working_dir: /app
    command: >
      sh -c "pip install --no-cache-dir feedparser atproto &&
             python -u /app/rss_to_bluesky.py"
    environment:
      - BLUESKY_HANDLE=madshrimps.be
      - BLUESKY_PASSWORD=xxxx-xxxx-xxxx-xxxx
      - RSS_FEED_URL=https://www.madshrimps.be/news/feed/
      - CHECK_INTERVAL=300
      - MAX_POSTS_PER_RUN=3
      - STATE_FILE=/data/posted_articles.json
    volumes:
      - /volume1/docker/rss-to-bluesky/rss_to_bluesky.py:/app/rss_to_bluesky.py:ro
      - /volume1/docker/rss-to-bluesky/data:/data
```

5. **Edit the configuration:**
   - Replace `BLUESKY_HANDLE` with your Bluesky handle
   - Replace `BLUESKY_PASSWORD` with your App Password
   - Adjust `RSS_FEED_URL` if using a different feed
   - Update volume paths if your volume isn't `/volume1/`

6. Click **Deploy the stack**

---

## Configuration Options

| Variable | Default | Description |
|----------|---------|-------------|
| `BLUESKY_HANDLE` | *(required)* | Your Bluesky handle (e.g., `madshrimps.be` or `user.bsky.social`) |
| `BLUESKY_PASSWORD` | *(required)* | Bluesky App Password |
| `RSS_FEED_URL` | `https://www.madshrimps.be/news/feed/` | RSS feed URL to monitor |
| `CHECK_INTERVAL` | `300` | Seconds between feed checks (300 = 5 minutes) |
| `MAX_POSTS_PER_RUN` | `3` | Maximum posts per check cycle (prevents spam) |
| `STATE_FILE` | `/data/posted_articles.json` | Path to state file (inside container) |

---

## Post Format

Each Bluesky post includes:
- **Title** — Article headline
- **Description** — Short snippet (auto-truncated to fit 300 char limit)
- **Link** — Clickable URL with 🔗 emoji

Example:
```
New Gaming GPU Review: RTX 5090 Benchmarks

First look at NVIDIA's latest flagship with comprehensive 
benchmarks across 20 games at 4K...

🔗 https://www.madshrimps.be/news/article/12345/
```

---

## Verifying It Works

1. In Portainer, go to **Containers**
2. Click on `rss-to-bluesky`
3. Click **Logs**
4. You should see:
   ```
   RSS to Bluesky bot starting...
   Feed URL: https://www.madshrimps.be/news/feed/
   Check interval: 300 seconds
   Fetching RSS feed...
   Found X entries in feed
   Found Y new articles to post
   ```

---

## File Structure

```
/volume1/docker/rss-to-bluesky/
├── rss_to_bluesky.py          # Main bot script
└── data/
    └── posted_articles.json   # Tracks posted articles (auto-created)
```

---

## Maintenance

### View Logs
In Portainer: **Containers** → `rss-to-bluesky` → **Logs**

### Restart the Bot
In Portainer: **Containers** → `rss-to-bluesky` → **Restart**

### Stop the Bot
In Portainer: **Containers** → `rss-to-bluesky` → **Stop**

### Reset Posted Articles
To repost all articles from scratch:
1. Stop the container
2. Delete `/volume1/docker/rss-to-bluesky/data/posted_articles.json`
3. Start the container

### Update the Script
1. Upload the new `rss_to_bluesky.py` to the same location
2. In Portainer: **Containers** → `rss-to-bluesky` → **Restart**

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Container won't start | Check logs for error messages |
| "Login failed" error | Verify handle and App Password are correct |
| No posts appearing | Check logs — first check runs after startup, then every CHECK_INTERVAL seconds |
| Posts appear on wrong account | Double-check the BLUESKY_HANDLE value |
| "Feed parsing warning" | The RSS feed might have minor issues — usually still works |
| Path not found | Verify volume paths match your Synology setup |

### Common Log Messages

| Message | Meaning |
|---------|---------|
| `Found 0 new articles to post` | All articles already posted — working correctly |
| `Posted: Article Title...` | Successfully posted an article |
| `Sleeping for 300 seconds...` | Waiting for next check cycle |

---

## License

MIT License — free to use and modify.

---

## Files Reference

### rss_to_bluesky.py

The main Python script that:
1. Fetches the RSS feed using `feedparser`
2. Compares entries against previously posted articles
3. Posts new articles to Bluesky using `atproto`
4. Saves state to JSON file for persistence

### Stack YAML

The Docker Compose configuration that:
- Uses official Python 3.12 slim image
- Installs dependencies at startup
- Mounts the script and data directory
- Sets environment variables for configuration
- Configures automatic restart
