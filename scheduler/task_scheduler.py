import signal
import time
import schedule
import pytz
from datetime import datetime
from main import job_scrape_and_detect, post_single_item
from utils.logger import get_logger

logger = get_logger()

# India Standard Timezone
IST = pytz.timezone('Asia/Kolkata')

# Active hours: 08:00 – 23:59 IST
ACTIVE_START_HOUR = 8   # 08:00 IST
ACTIVE_END_HOUR   = 23  # up to 23:59 IST (midnight stops posting)

_running = True


def _handle_shutdown(signum, frame):
    global _running
    logger.info(f"Received signal {signum}. Shutting down scheduler gracefully...")
    _running = False


def is_active_hours() -> bool:
    """Returns True if current IST time is within the active posting window."""
    current_hour = datetime.now(IST).hour
    return ACTIVE_START_HOUR <= current_hour <= ACTIVE_END_HOUR


def run_cycle():
    """
    One full scrape-detect-post cycle.
    Scrapes the latest tweets (last 3 hours), picks the top-scoring fresh one, posts it.
    Also scrapes news at 9 AM / 9 PM IST.
    """
    try:
        now_ist = datetime.now(IST)
        current_hour = now_ist.hour
        logger.info(f"=== 3-Hour Cycle Starting | IST: {now_ist.strftime('%Y-%m-%d %H:%M:%S')} ===")

        # Guard: do nothing during quiet hours
        if not is_active_hours():
            logger.info(f"😴 Quiet hours ({now_ist.strftime('%H:%M')} IST). Skipping cycle. Resumes at 08:00 IST.")
            return

        # 1. Post 1 tweet from the Twitter accounts (primary job, every cycle)
        logger.info("Picking best fresh tweet to post...")
        tweet_candidates = job_scrape_and_detect(content_type="tweets", top_n=1)
        if tweet_candidates:
            post_single_item(tweet_candidates[0])
        else:
            logger.warning("No fresh unposted tweets available this cycle. Falling back to top fresh news.")
            fallback_news = job_scrape_and_detect(content_type="news", top_n=1)
            if fallback_news:
                post_single_item(fallback_news[0])
            else:
                logger.warning("No fresh unposted news available either.")

        # 2. Also post 1 news item at 9 AM / 9 PM IST (bi-daily)
        if current_hour in [9, 21]:
            logger.info("9 AM / 9 PM IST — also posting one news item.")
            news_candidates = job_scrape_and_detect(content_type="news", top_n=1)
            if news_candidates:
                post_single_item(news_candidates[0])
            else:
                logger.warning("No fresh unposted news available for this news slot.")

        logger.info("=== Cycle complete. Next run in 3 hours. ===")
    except Exception:
        logger.exception("Unhandled error inside run_cycle(); continuing scheduler loop.")


def start_scheduler():
    signal.signal(signal.SIGTERM, _handle_shutdown)
    signal.signal(signal.SIGINT, _handle_shutdown)

    logger.info("Initializing scheduler — 1 tweet every 3 hours (08:00–23:59 IST).")

    # Schedule a cycle every 3 hours
    schedule.every(3).hours.do(run_cycle)

    # Run immediately on startup (first post right away)
    logger.info("Running initial cycle on startup...")
    run_cycle()

    logger.info("Scheduler running. Waiting for next scheduled cycle...")
    while _running:
        try:
            schedule.run_pending()
        except Exception:
            logger.exception("Scheduler loop error; retrying after sleep.")
        time.sleep(30)

    logger.info("Scheduler stopped cleanly.")


if __name__ == "__main__":
    start_scheduler()
