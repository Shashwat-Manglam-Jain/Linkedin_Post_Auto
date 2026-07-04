"""
Shared Playwright browser engine for email finding and career auto-apply.

Singleton pattern — one browser per pipeline run. Lazy init.
Stealth settings to bypass bot detection on search engines and ATS sites.
"""

import asyncio
import logging
import random
import re
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

_browser = None
_playwright_ctx = None
_browser_lock = asyncio.Lock()
_page_semaphore = asyncio.Semaphore(6)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0",
]

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")

NAME_PATTERN = re.compile(r"\b([A-Z][a-z]{2,15} [A-Z][a-z]{2,15})\b")

TITLE_PATTERNS = re.compile(
    r"\b(CTO|CEO|CFO|COO|CPO|CMO|VP\s+(?:of\s+)?Engineering|"
    r"Head\s+of\s+(?:Engineering|Talent|People|HR|Recruiting)|"
    r"HR\s+(?:Manager|Director|Lead)|Hiring\s+Manager|"
    r"Talent\s+(?:Acquisition|Manager|Lead)|"
    r"(?:Co-?)?Founder|Director\s+of\s+(?:Engineering|HR|People|Talent)|"
    r"Chief\s+(?:Technology|Executive|People)\s+Officer|"
    r"Recruiter|People\s+Operations)\b",
    re.IGNORECASE,
)


async def get_browser():
    """Lazily launch a headless Chromium browser with stealth settings."""
    global _browser, _playwright_ctx
    if _browser and _browser.is_connected():
        return _browser
    async with _browser_lock:
        if _browser and _browser.is_connected():
            return _browser
        try:
            from playwright.async_api import async_playwright
            _playwright_ctx = await async_playwright().__aenter__()
            _browser = await _playwright_ctx.chromium.launch(
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ],
            )
            logger.info("Playwright browser launched")
            return _browser
        except Exception as e:
            logger.warning("Playwright browser launch failed: %s", e)
            return None


async def _new_page():
    """Create a new page with stealth context settings."""
    browser = await get_browser()
    if not browser:
        return None
    context = await browser.new_context(
        viewport={"width": 1920, "height": 1080},
        user_agent=random.choice(USER_AGENTS),
        locale="en-US",
        java_script_enabled=True,
    )
    page = await context.new_page()
    return page


async def fetch_page_html(url: str, wait_for: str = "networkidle",
                          timeout: int = 20000) -> str:
    """Fetch a page with full JS rendering. Returns HTML string."""
    async with _page_semaphore:
        page = await _new_page()
        if not page:
            return ""
        try:
            await page.goto(url, wait_until=wait_for, timeout=timeout)
            await page.wait_for_timeout(1500)
            html = await page.content()
            return html
        except Exception as e:
            logger.debug("Playwright fetch failed for %s: %s", url[:60], e)
            return ""
        finally:
            try:
                await page.context.close()
            except Exception:
                pass


async def search_with_playwright(query: str, engine: str = "duckduckgo") -> str:
    """Run a search query with a real browser. Returns raw HTML of results page."""
    async with _page_semaphore:
        page = await _new_page()
        if not page:
            return ""

        urls = {
            "duckduckgo": f"https://html.duckduckgo.com/html/?q={query}",
            "bing": f"https://www.bing.com/search?q={query}",
            "google": f"https://www.google.com/search?q={query}",
        }
        url = urls.get(engine, urls["duckduckgo"])

        try:
            await page.goto(url, wait_until="networkidle", timeout=20000)
            await page.wait_for_timeout(2000)
            html = await page.content()
            return html
        except Exception as e:
            logger.debug("Playwright search failed (%s): %s", engine, e)
            return ""
        finally:
            try:
                await page.context.close()
            except Exception:
                pass


async def scrape_linkedin_public(company_name: str) -> list[dict]:
    """
    Search Google for LinkedIn profiles of people at a company.
    Returns list of {"name": str, "title": str, "source": "linkedin_public"}.
    Does NOT log into LinkedIn — only uses Google-indexed public profiles.
    """
    contacts = []
    query = f'site:linkedin.com/in "{company_name}" CTO OR CEO OR founder OR "head of engineering" OR recruiter OR HR'

    html = await search_with_playwright(query, engine="google")
    if not html:
        html = await search_with_playwright(query, engine="duckduckgo")
    if not html:
        return contacts

    soup = BeautifulSoup(html, "html.parser")
    for result in soup.select(".g, .result, .result__snippet, .b_algo"):
        text = result.get_text(separator=" ", strip=True)
        names = NAME_PATTERN.findall(text)
        titles = TITLE_PATTERNS.findall(text)

        for name in names:
            parts = name.lower().split()
            skip_words = {"linkedin", "profile", "company", "about", "people",
                          "united", "states", "remote", "senior", "junior"}
            if any(p in skip_words for p in parts):
                continue
            title = titles[0] if titles else ""
            contacts.append({
                "name": name,
                "title": title,
                "email": "",
                "source": "linkedin_public",
            })

    seen = set()
    deduped = []
    for c in contacts:
        if c["name"] not in seen:
            seen.add(c["name"])
            deduped.append(c)

    if deduped:
        logger.info("  LinkedIn public: found %d names for %s", len(deduped), company_name)
    return deduped[:8]


async def get_page_for_career_apply():
    """Get a fresh page for career form filling. Caller manages its lifecycle."""
    return await _new_page()


async def close_browser():
    """Shut down the singleton browser. Call at pipeline end."""
    global _browser, _playwright_ctx
    if _browser:
        try:
            await _browser.close()
        except Exception:
            pass
        _browser = None
    if _playwright_ctx:
        try:
            await _playwright_ctx.__aexit__(None, None, None)
        except Exception:
            pass
        _playwright_ctx = None
    logger.info("Playwright browser closed")
