FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY rss_to_bluesky.py .

# Create data directory for state persistence
RUN mkdir -p /data

# Run as non-root user
RUN useradd -m -u 1000 botuser && chown -R botuser:botuser /app /data
USER botuser

# Environment variables (override these when running)
ENV BLUESKY_HANDLE=""
ENV BLUESKY_PASSWORD=""
ENV RSS_FEED_URL="https://www.madshrimps.be/news/feed/"
ENV CHECK_INTERVAL="300"
ENV MAX_POSTS_PER_RUN="3"
ENV STATE_FILE="/data/posted_articles.json"

CMD ["python", "-u", "rss_to_bluesky.py"]
