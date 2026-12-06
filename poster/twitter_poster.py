import os
import json
import time
from typing import Optional
from playwright.sync_api import sync_playwright, TimeoutError
from config.settings import (
    BASE_DIR,
    TWITTER_ACCESS_TOKEN 
    # We repurpose TWITTER_ACCESS_TOKEN in .env to hold the 'auth_token' cookie 
    # value since it is already secret and safely passed to Docker.
)
from utils.logger import get_logger

logger = get_logger()

def _x_weighted_len(s: str) -> int:
    """Approximate X/Twitter weighted length (supplementary emojis count as 2 chars)."""
    return sum(2 if ord(ch) > 0xFFFF else 1 for ch in s)

def _trim_to_x_limit(s: str, limit: int) -> str:
    """Trims string so its X weighted length does not exceed `limit`."""
    if _x_weighted_len(s) <= limit:
        return s
    out = []
    used = 0
    for ch in s:
        w = 2 if ord(ch) > 0xFFFF else 1
        if used + w > limit:
            break
        out.append(ch)
        used += w
    return "".join(out)

def check_auth_token_configured() -> bool:
    if not TWITTER_ACCESS_TOKEN or len(TWITTER_ACCESS_TOKEN) < 20:
        logger.error("TWITTER_ACCESS_TOKEN in .env must be set to your Twitter 'auth_token' cookie value for Playwright.")
        return False
    return True

def format_final_tweet(text: str, tags: str) -> str:
    """Ensure text and tags fit inside X's 280 weighted-character limit."""
    max_limit = 278  # Small safety margin for X URL/emoji counting
    status = f"{text}\n\n{tags}" if tags else text
    if _x_weighted_len(status) <= max_limit:
        return status

    if tags:
        if _x_weighted_len(tags) > 100:
            tags = _trim_to_x_limit(tags, 97) + "..."
        space_remaining = max_limit - _x_weighted_len(tags) - 5  # 5 for '...\n\n'
        if space_remaining > 5:
            return f"{_trim_to_x_limit(text, space_remaining)}...\n\n{tags}"

    return _trim_to_x_limit(text, max_limit - 3) + "..."

def post_tweet(tweet_text: str, hashtags: str = "", image_path: Optional[str] = None) -> bool:
    """
    Posts a tweet, optionally with an image, using Playwright Browser Automation.
    Bypasses API paywalls by simulating a logged-in user session.
    """
    if not check_auth_token_configured():
        return False

    final_content = format_final_tweet(tweet_text, hashtags)
    logger.info(f"Attempting to post tweet ({len(final_content)} chars) via Playwright. Image: {image_path is not None}")
    
    success = False
    
    with sync_playwright() as p:
        # Launch Chromium (Headless + Docker-safe flags for Linux containers)
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
            ],
        )
        
        # Create a new context and instantly inject the authentication cookie
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        
        # Injects the critical 'auth_token' cookie which bypasses the login screen entirely
        context.add_cookies([{
            "name": "auth_token",
            "value": TWITTER_ACCESS_TOKEN, 
            "domain": ".x.com",
            "path": "/",
            "secure": True,
            "httpOnly": True,
            "sameSite": "None"
        }])
        
        page = context.new_page()
        create_tweet_ok = False
        create_tweet_err = None

        def _on_response(resp):
            nonlocal create_tweet_ok, create_tweet_err
            if "CreateTweet" in resp.url:
                if resp.status == 200:
                    try:
                        body = resp.text()
                        if '"errors"' in body and '"create_tweet"' not in body:
                            create_tweet_err = body[:300]
                        else:
                            create_tweet_ok = True
                    except Exception:
                        create_tweet_ok = True
                else:
                    try:
                        create_tweet_err = f"HTTP {resp.status}: {resp.text()[:300]}"
                    except Exception:
                        create_tweet_err = f"HTTP {resp.status}"

        page.on("response", _on_response)

        try:
            # Navigate directly to the compose route
            logger.debug("Navigating to x.com compose page...")
            page.goto("https://x.com/compose/post", wait_until="domcontentloaded", timeout=30000)
            
            # Wait for the draft editor text box to appear securely
            logger.debug("Waiting for the compose text box...")
            editor_selector = '[data-testid="tweetTextarea_0"]'
            page.wait_for_selector(editor_selector, state="visible", timeout=15000)
            
            # Type the tweet text
            logger.debug("Typing tweet content...")
            # Use .first to resolve strict mode issue because Twitter renders multiple textareas
            page.locator(editor_selector).first.fill(final_content)
            time.sleep(1) # Humanize the execution slightly
            
            # Upload Image if provided
            if image_path and os.path.exists(image_path):
                logger.debug(f"Uploading image: {image_path}")
                file_input_selector = 'input[data-testid="fileInput"]'
                # The file input is often hidden, so we attach the file directly to the DOM node
                page.set_input_files(file_input_selector, image_path)
                
                # Wait for the image preview to successfully render to ensure it is fully uploaded
                logger.debug("Waiting for media attachment to process...")
                page.wait_for_selector('[data-testid="attachments"]', state="visible", timeout=20000)
                time.sleep(2)
                
            # Wait until Post button is genuinely enabled (media upload complete & <= 280 chars)
            post_btn = page.locator('[data-testid="tweetButton"]').first
            btn_deadline = time.time() + 15
            while time.time() < btn_deadline:
                try:
                    if post_btn.is_visible() and not post_btn.is_disabled() and post_btn.get_attribute("aria-disabled") != "true":
                        break
                except Exception:
                    pass
                time.sleep(0.5)

            aria_dis = post_btn.get_attribute("aria-disabled") if post_btn.count() else "missing"
            logger.debug(f"Submitting post (button aria-disabled={aria_dis})...")
            clicked = False
            if post_btn.is_visible() and aria_dis != "true":
                try:
                    post_btn.scroll_into_view_if_needed(timeout=3000)
                    post_btn.click(timeout=4000)
                    clicked = True
                except Exception as click_err:
                    logger.warning(f"Normal post_btn click failed ({click_err}); trying force click + Ctrl+Enter...")
                    try:
                        post_btn.click(force=True, timeout=3000)
                        clicked = True
                    except Exception:
                        pass

            if not clicked:
                page.locator(editor_selector).first.focus()
                page.keyboard.press("Control+Enter")

            # Wait briefly; if CreateTweet hasn't fired after 3s, also dispatch Ctrl+Enter fallback
            time.sleep(3)
            if not create_tweet_ok and not create_tweet_err and page.locator(editor_selector).first.is_visible():
                logger.debug("Editor still open after click; dispatching Ctrl+Enter fallback...")
                try:
                    page.locator(editor_selector).first.focus()
                    page.keyboard.press("Control+Enter")
                except Exception:
                    pass

            # Verify the post actually succeeded before marking success
            deadline = time.time() + 10
            while time.time() < deadline and not create_tweet_ok and not create_tweet_err:
                if not page.locator(editor_selector).first.is_visible():
                    break
                time.sleep(0.5)

            if create_tweet_ok or (not create_tweet_err and not page.locator(editor_selector).first.is_visible()):
                logger.info("✅ Successfully posted tweet via Browser Automation!")
                success = True
            else:
                toast_text = ""
                try:
                    toast = page.locator('[data-testid="toast"]').first
                    if toast.is_visible():
                        toast_text = toast.inner_text()
                except Exception:
                    pass
                try:
                    err_shot = os.path.join(BASE_DIR, "logs", "last_post_error.png")
                    page.screenshot(path=err_shot)
                    logger.debug(f"Saved failure screenshot to {err_shot}")
                except Exception:
                    pass
                logger.error(
                    f"Tweet submission failed/unconfirmed (URL: {page.url} | "
                    f"create_tweet_err={create_tweet_err} | toast={toast_text!r})."
                )
                success = False
            
        except TimeoutError as e:
            try:
                err_shot = os.path.join(BASE_DIR, "logs", "last_post_error.png")
                page.screenshot(path=err_shot)
            except Exception:
                pass
            logger.error(f"Playwright Timeout on {page.url}: {e}")
            success = False
        except Exception as e:
            try:
                err_shot = os.path.join(BASE_DIR, "logs", "last_post_error.png")
                page.screenshot(path=err_shot)
            except Exception:
                pass
            logger.error(f"Unexpected Playwright error during posting: {e}")
            success = False
        finally:
            browser.close()
            
            # Cleanup temporary image file
            if image_path and os.path.exists(image_path):
                try:
                    os.remove(image_path)
                    logger.debug(f"Deleted temporary image file: {image_path}")
                except Exception as e:
                    logger.error(f"Failed to delete temporary image {image_path}: {e}")
                    
    return success
