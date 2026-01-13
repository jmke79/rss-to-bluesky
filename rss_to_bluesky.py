#!/usr/bin/env python3
"""
RSS to Bluesky Bot
Fetches RSS feed entries and posts them to Bluesky
"""

import os
import json
import time
import hashlib
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import feedparser
from atproto import Client, models

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration from environment variables
BLUESKY_HANDLE = os.getenv('BLUESKY_HANDLE', '')
BLUESKY_PASSWORD = os.getenv('BLUESKY_PASSWORD', '')  # App password recommended
RSS_FEED_URL = os.getenv('RSS_FEED_URL', 'https://www.madshrimps.be/news/feed/')
CHECK_INTERVAL = int(os.getenv('CHECK_INTERVAL', '300'))  # seconds (default 5 min)
MAX_POSTS_PER_RUN = int(os.getenv('MAX_POSTS_PER_RUN', '3'))  # Avoid spam
STATE_FILE = Path(os.getenv('STATE_FILE', '/data/posted_articles.json'))


def load_posted_articles() -> set:
    """Load the set of already posted article IDs."""
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, 'r') as f:
                data = json.load(f)
                return set(data.get('posted', []))
        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"Could not load state file: {e}")
    return set()


def save_posted_articles(posted: set) -> None:
    """Save the set of posted article IDs."""
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE_FILE, 'w') as f:
        json.dump({
            'posted': list(posted),
            'last_updated': datetime.now(timezone.utc).isoformat()
        }, f, indent=2)


def get_article_id(entry) -> str:
    """Generate a unique ID for an article."""
    # Use link as primary identifier, fall back to title hash
    identifier = entry.get('link') or entry.get('id') or entry.get('title', '')
    return hashlib.sha256(identifier.encode()).hexdigest()[:16]


def clean_html(text: str) -> str:
    """Remove HTML tags and clean up text."""
    # Remove HTML tags
    clean = re.sub(r'<[^>]+>', '', text)
    # Decode common HTML entities
    clean = clean.replace('&nbsp;', ' ')
    clean = clean.replace('&amp;', '&')
    clean = clean.replace('&lt;', '<')
    clean = clean.replace('&gt;', '>')
    clean = clean.replace('&quot;', '"')
    clean = clean.replace('&#39;', "'")
    clean = clean.replace('&hellip;', '...')
    # Remove extra whitespace
    clean = re.sub(r'\s+', ' ', clean).strip()
    return clean


def truncate_text(text: str, max_length: int) -> str:
    """Truncate text to max_length, ending at word boundary."""
    if len(text) <= max_length:
        return text
    truncated = text[:max_length - 3]
    # Find last space to avoid cutting words
    last_space = truncated.rfind(' ')
    if last_space > max_length // 2:
        truncated = truncated[:last_space]
    return truncated + '...'


def create_post_text(entry) -> tuple[str, str]:
    """
    Create the post text from an RSS entry.
    Returns (text, url) tuple.
    """
    title = clean_html(entry.get('title', 'New Article'))
    link = entry.get('link', '')
    
    # Get description/summary
    description = ''
    if 'summary' in entry:
        description = clean_html(entry.summary)
    elif 'description' in entry:
        description = clean_html(entry.description)
    
    # Bluesky has a 300 character limit for posts
    # Reserve space for: title + newlines + description + newline + link indicator
    # The link will be embedded as a facet, not counted in full
    
    max_total = 300
    link_text = f"\n\n🔗 {link}"
    
    # Calculate available space
    available = max_total - len(link_text) - 2  # -2 for newlines after title
    
    # Title gets priority
    title = truncate_text(title, min(100, available // 2))
    remaining = available - len(title) - 2
    
    # Truncate description to fit
    if description and remaining > 20:
        description = truncate_text(description, remaining)
        post_text = f"{title}\n\n{description}{link_text}"
    else:
        post_text = f"{title}{link_text}"
    
    return post_text, link


def create_link_facet(text: str, url: str) -> Optional[list]:
    """Create a facet for the URL in the post."""
    # Find the URL in the text
    url_start = text.find(url)
    if url_start == -1:
        return None
    
    url_end = url_start + len(url)
    
    # Convert to byte positions (Bluesky uses byte indices)
    text_bytes = text.encode('utf-8')
    byte_start = len(text[:url_start].encode('utf-8'))
    byte_end = len(text[:url_end].encode('utf-8'))
    
    return [
        models.AppBskyRichtextFacet.Main(
            index=models.AppBskyRichtextFacet.ByteSlice(
                byte_start=byte_start,
                byte_end=byte_end
            ),
            features=[
                models.AppBskyRichtextFacet.Link(uri=url)
            ]
        )
    ]


def post_to_bluesky(client: Client, entry) -> bool:
    """Post an RSS entry to Bluesky."""
    try:
        post_text, url = create_post_text(entry)
        facets = create_link_facet(post_text, url)
        
        # Create the post
        client.send_post(
            text=post_text,
            facets=facets
        )
        
        logger.info(f"Posted: {entry.get('title', 'Unknown')[:50]}...")
        return True
        
    except Exception as e:
        logger.error(f"Failed to post: {e}")
        return False


def fetch_feed(url: str) -> list:
    """Fetch and parse RSS feed."""
    try:
        feed = feedparser.parse(url)
        if feed.bozo:
            logger.warning(f"Feed parsing warning: {feed.bozo_exception}")
        return feed.entries
    except Exception as e:
        logger.error(f"Failed to fetch feed: {e}")
        return []


def run_once():
    """Run a single check and post cycle."""
    if not BLUESKY_HANDLE or not BLUESKY_PASSWORD:
        logger.error("BLUESKY_HANDLE and BLUESKY_PASSWORD must be set")
        return False
    
    # Load state
    posted = load_posted_articles()
    logger.info(f"Loaded {len(posted)} previously posted articles")
    
    # Fetch feed
    logger.info(f"Fetching RSS feed: {RSS_FEED_URL}")
    entries = fetch_feed(RSS_FEED_URL)
    logger.info(f"Found {len(entries)} entries in feed")
    
    if not entries:
        return True
    
    # Find new articles
    new_entries = []
    for entry in entries:
        article_id = get_article_id(entry)
        if article_id not in posted:
            new_entries.append((article_id, entry))
    
    logger.info(f"Found {len(new_entries)} new articles to post")
    
    if not new_entries:
        return True
    
    # Login to Bluesky
    try:
        client = Client()
        client.login(BLUESKY_HANDLE, BLUESKY_PASSWORD)
        logger.info(f"Logged in as {BLUESKY_HANDLE}")
    except Exception as e:
        logger.error(f"Failed to login to Bluesky: {e}")
        return False
    
    # Post new articles (oldest first, limited by MAX_POSTS_PER_RUN)
    new_entries.reverse()  # Post oldest first
    posted_count = 0
    
    for article_id, entry in new_entries[:MAX_POSTS_PER_RUN]:
        if post_to_bluesky(client, entry):
            posted.add(article_id)
            posted_count += 1
            # Small delay between posts to avoid rate limiting
            time.sleep(2)
    
    # Save state
    save_posted_articles(posted)
    logger.info(f"Posted {posted_count} articles")
    
    return True


def main():
    """Main loop."""
    logger.info("RSS to Bluesky bot starting...")
    logger.info(f"Feed URL: {RSS_FEED_URL}")
    logger.info(f"Check interval: {CHECK_INTERVAL} seconds")
    logger.info(f"Max posts per run: {MAX_POSTS_PER_RUN}")
    
    while True:
        try:
            run_once()
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
        
        logger.info(f"Sleeping for {CHECK_INTERVAL} seconds...")
        time.sleep(CHECK_INTERVAL)


if __name__ == '__main__':
    main()
