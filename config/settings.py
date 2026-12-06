import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent
MEDIA_DIR = BASE_DIR / "media" / "temp"

# Ensure media temp directory exists
os.makedirs(MEDIA_DIR, exist_ok=True)

# Twitter API Credentials
TWITTER_API_KEY = os.getenv("TWITTER_API_KEY")
TWITTER_API_SECRET = os.getenv("TWITTER_API_SECRET")
TWITTER_ACCESS_TOKEN = os.getenv("TWITTER_ACCESS_TOKEN")
TWITTER_ACCESS_SECRET = os.getenv("TWITTER_ACCESS_SECRET")

# NVIDIA API Credentials (set via environment variable / Coolify UI)
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")

# Unsplash API Credentials
UNSPLASH_KEY = os.getenv("UNSPLASH_KEY")

# Monitored Twitter Accounts (for scraping)
MONITORED_ACCOUNTS = [
    "IndianTechGuide",
    "ziddyyxx__03",
    "mufaddal_vohra",
    "elonmusk",
    "WIRED",
    "AndrewYNg",
    "sama",
    "lexfridman",
    "ylecun",
    "rowancheung",
    "varunmayya",
    "demishassabis",
    "OpenAI",
    "DeepMind",
    "StanfordHAI",
    "SwiftOnSecurity",
    "TheHackersNews",
    "binitamshah",
    "LiveOverflow",
    "mikko",
    "neiltyson",
    "newscientist",
    "NatureNews",
    "BBCScienceNews",
    "ReutersScience",
    "ShaanVP",
    "SahilBloom",
    "DavidPerell",
    "codie_sanchez",
    "DickieBush",
    "paulg",
    "naval",
    "garrytan",
    "balajis",
    "patrick_oshag",
    "levelsio",
    "tibo_maker",
    "theo",
    "kentcdodds",
    "dan_abramov",
    "addyosmani",
    "rauchg",
    "leeerob",
    "paulirish",
    "getify",
    "dhh",
    "wesbos",
    "syntaxfm",
    "bradtraversy",
    "fireship_dev",
    "evan_you",
    "tjholowaychuk",
    "karpathy",
    "goodside",
    "emollick",
    "linusgsebastian",
    "mkbhd",
    "casey",
    "mrbeast",
    "mrwhosetheboss",
    "unusual_whales",
    "visualcap",
    "cb_doge",
    "AltcoinDailyio",
    "DocumentingBTC",
    "CoinDesk",
    "Cointelegraph",
    "TechCrunch",
    "verge",
    "arstechnica",
    "ProductHunt",
    "ycombinator",
    "IndieHackers",
    "NoCodeDevs",
    "startupgrind",
    "a16z",
    "navalbot"
]

# Supported News RSS Feeds (must return valid RSS/Atom XML)
NEWS_SITES_RSS = {
    "India Today": "https://www.indiatoday.in/rss/home",
    "Times of India": "https://timesofindia.indiatimes.com/rssfeedstopstories.cms",
    "NDTV": "https://feeds.feedburner.com/ndtvnews-top-stories",
    "The Hindu": "https://www.thehindu.com/news/national/feeder/default.rss",
    "Indian Express": "https://indianexpress.com/feed/",
    "Hindustan Times": "https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml",
    "BBC News": "https://feeds.bbci.co.uk/news/rss.xml",
    "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
    "New York Times": "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",
    "CNBC": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
    "TechCrunch": "https://techcrunch.com/feed/",
    "The Verge": "https://www.theverge.com/rss/index.xml",
    "Wired": "https://www.wired.com/feed/rss",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "Engadget": "https://www.engadget.com/rss.xml",
    "News18": "https://www.news18.com/commonfeeds/v1/eng/rss/india.xml",
    "Firstpost": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/india.xml",
    "Nature": "https://www.nature.com/nature.rss",
    "Space.com": "https://www.space.com/feeds/all",
}

# Viral Scoring Weights
SCORING_WEIGHTS = {
    "retweets": 2.0,
    "likes": 1.0,
    "trend_match": 5.0,
    "breaking_keyword": 3.0
}

# Keywords that boost "breaking" score
BREAKING_KEYWORDS = [
    "breaking", "alert", "just in", "urgent", "update", "exclusive",
    "revealed", "announced", "launch", "new", "major"
]

# Scheduler Settings (in hours)
SCHEDULE_TWITTER_SCRAPE = 1
SCHEDULE_TRENDS_SCRAPE = 2
SCHEDULE_NEWS_SCRAPE = 3
