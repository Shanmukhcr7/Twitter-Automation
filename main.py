import sys
import time
from utils.logger import get_logger
from scrapers.trends_scraper import scrape_trends
from scrapers.news_scraper import scrape_news
from scrapers.twitter_scraper import scrape_twitter
from detector.viral_detector import detect_viral_content
from generator.tweet_generator import generate_tweet
from generator.hashtag_generator import generate_hashtags
from media.image_fetcher import fetch_image, download_direct_image
from poster.twitter_poster import post_tweet
from utils.text_cleaner import clean_text
from utils.state_manager import filter_unposted, mark_as_posted

logger = get_logger()

# In-memory storage for scraped data with TTL so 24/7 runs stay fresh
cache = {
    "trends": [],
    "news": [],
    "tweets": []
}
cache_updated_at = {
    "trends": 0.0,
    "news": 0.0,
    "tweets": 0.0
}
CACHE_TTL_SECONDS = {
    "trends": 2 * 3600,   # Refresh trends every 2 hours
    "news": 60 * 60,      # Refresh news every 1 hour
    "tweets": 30 * 60,    # Refresh tweets every 30 minutes (every 3h cycle scrapes fresh)
}

def _is_cache_stale(key: str) -> bool:
    return (not cache[key]) or ((time.time() - cache_updated_at[key]) >= CACHE_TTL_SECONDS[key])

def job_scrape_trends():
    logger.info("Running scheduled job: Scrape Trends")
    cache["trends"] = scrape_trends()
    cache_updated_at["trends"] = time.time()

def job_scrape_news():
    logger.info("Running scheduled job: Scrape News")
    cache["news"] = scrape_news()
    cache_updated_at["news"] = time.time()

def job_scrape_twitter():
    logger.info("Running scheduled job: Scrape Twitter")
    cache["tweets"] = scrape_twitter(max_tweets=10, max_age_hours=3)  # 3h window matches posting interval
    cache_updated_at["tweets"] = time.time()

def job_scrape_and_detect(content_type: str = None, top_n: int = 4, force_refresh: bool = False):
    """
    Scrapes the requested targets (refreshing stale cache automatically), evaluates their
    virality against current trends, and returns a list of the top `top_n` candidates.
    """
    logger.info(f"Running scheduled job: Scrape & Detect (Targeting: {content_type or 'all'}, Top N: {top_n})")
    
    # Refresh trends if missing or stale
    if force_refresh or _is_cache_stale("trends"):
        job_scrape_trends()

    # Fetch requested data dynamically, refreshing stale buckets
    if content_type == "news":
        if force_refresh or _is_cache_stale("news"):
            job_scrape_news()
        all_data = cache["news"]
    elif content_type == "tweets":
        if force_refresh or _is_cache_stale("tweets"):
            job_scrape_twitter()
        all_data = cache["tweets"]
    else:
        if force_refresh or _is_cache_stale("news"):
            job_scrape_news()
        if force_refresh or _is_cache_stale("tweets"):
            job_scrape_twitter()
        all_data = cache["news"] + cache["tweets"]
        
    if not all_data:
        logger.warning(f"No {content_type or 'scraped'} data available to evaluate.")
        return []
    
    # ✅ Filter out already-posted items BEFORE viral detection
    # This ensures the detector only picks from fresh, unposted content
    fresh_data = filter_unposted(all_data)
    if not fresh_data:
        logger.warning(f"All scraped {content_type or 'content'} has already been posted. Nothing new to evaluate.")
        return []
    
    logger.info(f"Fresh unposted pool: {len(fresh_data)} items (from {len(all_data)} scraped)")
    return detect_viral_content(fresh_data, cache["trends"], content_type, top_n=top_n)

def post_single_item(viral_item: dict) -> bool:
    """
    Executes the generative AI pipeline and Playwright workflow for a single item.
    """
    if not viral_item:
        logger.warning("Empty item provided to poster. Skipping.")
        return False

    preview = (viral_item.get("title") or viral_item.get("text") or "item")[:40]
    logger.info(f"Starting generation pipeline for item: {preview}")
    
    # Generate content with AI rules
    tweet_text = generate_tweet(viral_item)
    if not tweet_text:
        logger.error("Generated tweet text is empty. Skipping post.")
        return False
    hashtags = generate_hashtags(viral_item, tweet_text=tweet_text)
    
    # Image: use native tweet image only — no Unsplash fallback
    # A tweet without an image is far better than one with an unrelated stock photo
    native_url = viral_item.get("native_image_url")
    if native_url:
        image_path = download_direct_image(native_url)
        if image_path:
            logger.info("Using native tweet image.")
        else:
            logger.info("Native image download failed. Posting as text-only.")
            image_path = None
    else:
        logger.info("No native image available. Posting as text-only.")
        image_path = None

    # Post
    success = post_tweet(tweet_text, hashtags, image_path)
    if success:
        logger.info("✅ Successfully posted queued item.")
        mark_as_posted(viral_item)  # Persist to JSON so it's never posted again
        return True
    else:
        logger.error("❌ Failed to post queued item.")
        return False

if __name__ == "__main__":
    logger.info("Bot started manually, running one full sequence.")
    items = job_scrape_and_detect(top_n=1)
    if items:
        post_single_item(items[0])
