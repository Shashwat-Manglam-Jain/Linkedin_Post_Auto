"""
LinkedIn post scraper — logs into LinkedIn, searches for hiring posts,
extracts emails from post text.

Uses Camoufox (anti-detect Firefox) with Playwright async API.
"""

import os
import re
import json
import asyncio
import random
import logging
from pathlib import Path
from playwright.async_api import Page
from camoufox.async_api import AsyncCamoufox

logger = logging.getLogger(__name__)


class SessionExpiredError(Exception):
    pass

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")

SKIP_EMAIL_DOMAINS = {
    "example.com", "sentry.io", "wixpress.com", "github.com",
    "linkedin.com", "licdn.com", "facebook.com", "twitter.com",
    "instagram.com", "googlemail.com", "aol.com",
    "mailinator.com", "yopmail.com", "tempmail.com",
    "naukri.com", "indeed.com", "monster.com",
}

SKIP_EMAIL_PREFIXES = {
    "noreply", "no-reply", "support", "test", "demo", "spam",
    "unsubscribe", "newsletter", "notifications", "alert",
    "feedback", "abuse", "postmaster", "webmaster", "admin",
    "mailer-daemon", "donotreply", "bounces", "devnull",
}

# ── GLOBAL_MODE toggle ──────────────────────────────────────────────
# Set GLOBAL_MODE=true  → run only Global/Remote/Freelance queries (~50)
# Set GLOBAL_MODE=false → run only India queries (~36)
# Controlled via GitHub Actions variable vars.GLOBAL_MODE

INDIA_QUERIES = [
    # ── P1: AI / GenAI / ML / Data Science (9) ──
    "AI engineer hiring share resume India",
    "GenAI developer interested candidates India",
    "machine learning hiring share resume India",
    "LLM developer hiring forward resume India",
    "deep learning engineer hiring resume India",
    "data scientist hiring share resume India",
    "data analyst interested candidates India",
    "data science hiring send CV India",
    "data analytics hiring share resume India",
    # ── P2: Python / Django / FastAPI (3) ──
    "hiring Python developer share resume India",
    "Django developer interested candidates India",
    "FastAPI developer interested candidates India",
    # ── P3: DevOps / Cloud (3) ──
    "DevOps engineer hiring share resume India",
    "cloud engineer interested candidates India",
    "DevOps developer interested candidates India",
    # ── P4: Full Stack / Backend (6) ──
    "full stack developer hiring resume India",
    "full stack engineer interested candidates India",
    "MERN stack developer hiring India",
    "backend developer hiring share resume India",
    "Node.js developer interested candidates India",
    "backend engineer interested candidates India",
    # ── P5: Data Engineering (3) ──
    "data engineer hiring send CV India",
    "ETL developer hiring share resume India",
    "data pipeline interested candidates India",
    # ── P6: Tester / QA (3) ──
    "QA engineer hiring send resume India",
    "selenium tester interested candidates India",
    "automation tester hiring share resume India",
    # ── P7: React Native / App (2) ──
    "React Native developer hiring India",
    "app developer hiring share resume India",
    # ── P8: Frontend (3) ──
    "frontend developer hiring resume India",
    "React developer interested candidates India",
    "Angular developer hiring share resume India",
    # ── Broad catch-all (4) ──
    "hiring developer interested candidates India",
    "hiring engineer share resume email India",
    "hiring developer forward resume India",
    "Python engineer hiring forward resume India",
]

GLOBAL_QUERIES = [
    # ── AI / GenAI / ML (7) ──
    "remote AI engineer share resume email",
    "remote GenAI developer share resume",
    "remote ML engineer forward resume",
    "remote LLM developer hiring resume",
    "AI engineer work from home share resume",
    "remote deep learning engineer share resume",
    "remote NLP engineer send CV email",
    # ── Data Science (5) ──
    "remote data scientist share resume",
    "remote data analyst forward resume email",
    "data science remote hiring share resume",
    "hiring data scientist remote share resume",
    "remote data analyst share resume email",
    # ── Data Engineering (5) ──
    "remote data engineer send CV email",
    "data engineer work from home share resume",
    "remote ETL developer forward resume",
    "data pipeline remote hiring resume",
    "remote data warehouse engineer share resume",
    # ── Python (6) ──
    "remote Python developer share resume",
    "remote Django developer share resume",
    "remote FastAPI developer share resume",
    "Python developer work from home resume",
    "Python backend remote hiring share resume",
    "remote Python engineer send CV email",
    # ── Backend (4) ──
    "remote backend developer forward resume",
    "remote Node.js developer share resume",
    "backend developer work from home email",
    "remote backend engineer send CV email",
    # ── Frontend (5) ──
    "remote frontend developer share resume",
    "remote React developer send CV email",
    "frontend developer work from home resume",
    "remote Angular developer share resume",
    "remote Vue developer share resume",
    # ── Full Stack (4) ──
    "remote full stack developer share resume",
    "remote MERN developer share resume",
    "remote fullstack developer send CV email",
    "full stack work from home hiring resume",
    # ── DevOps (5) ──
    "remote DevOps engineer forward resume",
    "remote cloud engineer share resume email",
    "DevOps engineer work from home resume",
    "remote DevOps developer send CV",
    "remote AWS engineer share resume email",
    # ── Tester / QA (5) ──
    "remote tester QA hiring share resume",
    "remote QA engineer send CV email",
    "remote automation tester share resume",
    "remote selenium playwright tester resume",
    "remote test engineer share resume email",
    # ── React Native / App (4) ──
    "remote React Native developer resume",
    "React Native developer work from home",
    "remote app developer share resume email",
    "remote app developer forward resume email",
    # ── Broad catch-all (5) ──
    "remote developer share resume hiring email",
    "remote engineer hiring forward resume email",
    "work from home developer send CV email",
    "remote hiring developer send resume email",
    "WFH developer hiring share resume email",
]


def _get_active_queries() -> tuple[list[str], bool]:
    """Return (queries, is_global) based on GLOBAL_MODE env var."""
    mode = os.getenv("GLOBAL_MODE", "false").strip().lower()
    if mode == "true":
        return GLOBAL_QUERIES, True
    return INDIA_QUERIES, False

REMOTE_FREELANCE_KW = [
    "remote", "freelance", "freelancer", "contract", "contractor",
    "work from home", "wfh", "anywhere", "worldwide", "global",
    "distributed", "location independent", "hybrid remote",
]

_REMOTE_RE = re.compile(
    "|".join(re.escape(kw) for kw in REMOTE_FREELANCE_KW),
    re.IGNORECASE,
)

COOKIE_PATH = Path(__file__).parent / "data" / "linkedin_cookies.json"


_FILE_EXT_RE = re.compile(r'\.(png|jpg|gif|svg|css|js)\b', re.IGNORECASE)


def _is_valid_email(email: str) -> bool:
    lower = email.lower()
    local, _, domain = lower.partition("@")
    if domain in SKIP_EMAIL_DOMAINS:
        return False
    if local in SKIP_EMAIL_PREFIXES or any(local.startswith(p + ".") or local.startswith(p + "+") for p in SKIP_EMAIL_PREFIXES):
        return False
    if _FILE_EXT_RE.search(lower):
        return False
    if len(local) < 3 or len(domain) < 4:
        return False
    return True


def _extract_emails_from_text(text: str) -> list[str]:
    raw = EMAIL_RE.findall(text)
    seen: set[str] = set()
    valid: list[str] = []
    for e in raw:
        e_lower = e.lower().strip()
        if e_lower not in seen and _is_valid_email(e_lower):
            seen.add(e_lower)
            valid.append(e_lower)
    return valid


_EXCLUDE_RE = re.compile(
    "|".join(re.escape(kw) for kw in [
        "ios developer", "android developer",
        "seo specialist", "marketing manager", "sales executive",
        "content writer", "graphic designer",
    ])
)

_ROLE_GROUPS: list[tuple[int, str, list[str]]] = [
    (1, "ai_ml_engineer", [
        "ai engineer", "ai/ml", "genai", "gen ai", "generative ai",
        "ml engineer", "machine learning", "llm", "deep learning",
        "nlp", "computer vision", "ai developer", "prompt engineer",
        "mlops", "langchain", "pytorch", "tensorflow", "rag",
        "agentic ai", "transformer", "huggingface",
        "data scientist", "data science", "data analytics",
        "data analyst",
    ]),
    (2, "python_developer", [
        "python developer", "python engineer",
        "python backend",
        "django", "fastapi", "flask",
    ]),
    (3, "cloud_devops_engineer", [
        "cloud engineer", "devops engineer", "devops", "sre",
        "platform engineer", "infrastructure engineer",
        "site reliability", "kubernetes engineer", "docker engineer",
    ]),
    (4, "full_stack_developer", [
        "full stack", "fullstack", "full-stack",
        "node.js developer", "nodejs developer", "node developer",
        "express.js", "nestjs",
        "mern", "mean stack",
    ]),
    (4, "backend_engineer", [
        "backend developer", "backend engineer",
    ]),
    (5, "data_engineer", [
        "data engineer", "etl developer", "data pipeline",
        "data warehouse", "airflow", "spark engineer",
    ]),
    (6, "software_tester_qa", [
        "qa engineer", "qa tester", "test engineer", "sdet",
        "automation tester", "software tester", "quality assurance",
        "selenium", "playwright", "testing engineer",
    ]),
    (7, "react_native_developer", [
        "react native", "react-native",
        "app developer", "app development",
    ]),
    (8, "frontend_developer", [
        "frontend developer", "frontend engineer", "front end developer",
        "react developer", "angular developer", "vue developer",
        "ui developer", "next.js developer", "nextjs developer",
        "html developer", "css developer", "ui/ux developer",
    ]),
]

def _build_group_regex(keywords: list[str]) -> re.Pattern:
    parts = []
    for kw in keywords:
        if len(kw) <= 4:
            parts.append(r'\b' + re.escape(kw) + r'\b')
        else:
            parts.append(re.escape(kw))
    return re.compile("|".join(parts))

_ROLE_PATTERNS: list[tuple[int, str, re.Pattern]] = [
    (pri, rk, _build_group_regex(kws)) for pri, rk, kws in _ROLE_GROUPS
]

_CATCHALL_RE = re.compile(
    "|".join(re.escape(kw) for kw in [
        "software engineer", "software developer", "api developer",
    ])
)


def _classify_post(text: str) -> tuple[int, str]:
    t = text.lower()
    if _EXCLUDE_RE.search(t):
        return 0, ""
    for priority, role_key, pattern in _ROLE_PATTERNS:
        if pattern.search(t):
            return priority, role_key
    if _CATCHALL_RE.search(t):
        return 5, "software_engineer"
    return 0, ""


def _extract_poster_name(text: str) -> str:
    lines = text.strip().split("\n")
    for line in lines[:5]:
        line = line.strip()
        if 3 < len(line) < 40 and not line.startswith("http"):
            parts = [p for p in line.split() if p]
            if 2 <= len(parts) <= 4 and all(p[0].isupper() for p in parts):
                return line
    return ""


COMPANY_STOP_WORDS = {
    "least", "this", "that", "the", "once", "our", "your", "their",
    "here", "there", "where", "some", "any", "all", "both", "each",
    "first", "last", "same", "other", "most", "than", "best", "which",
}


def _extract_company_from_text(text: str) -> str:
    text_lower = text.lower()
    markers = [" at ", " @ ", "company:", "organization:"]
    for marker in markers:
        idx = text_lower.find(marker)
        if idx != -1:
            after = text[idx + len(marker):idx + len(marker) + 50].strip()
            company = after.split("\n")[0].split(",")[0].split("|")[0].strip()
            first_word = company.split()[0].lower() if company.split() else ""
            if first_word in COMPANY_STOP_WORDS:
                continue
            if 2 < len(company) < 50 and company[0].isupper():
                return company
    return ""


async def _save_cookies(page: Page):
    COOKIE_PATH.parent.mkdir(parents=True, exist_ok=True)
    cookies = await page.context.cookies()
    COOKIE_PATH.write_text(json.dumps(cookies, indent=2))
    logger.info("Saved LinkedIn cookies")


async def _login_with_cookies(page: Page, cookies_json: str) -> bool:
    """Load cookies and check if they give access to feed.

    Accepts either full Playwright JSON cookie array or just the li_at token value.
    """
    if not cookies_json:
        return False
    try:
        await page.context.clear_cookies()
        raw = cookies_json.strip()
        if raw.startswith("["):
            cookies = json.loads(raw)
        else:
            cookies = [
                {"name": "li_at", "value": raw, "domain": ".linkedin.com", "path": "/"},
                {"name": "JSESSIONID", "value": "ajax:0", "domain": ".linkedin.com", "path": "/"},
            ]
        await page.context.add_cookies(cookies)
    except Exception:
        return False

    try:
        await page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=60000)
    except Exception:
        return False

    for i in range(10):
        await asyncio.sleep(1)
        url = page.url
        if "/login" in url or "/checkpoint" in url or "/authwall" in url:
            return False
        if "/feed" in url and i >= 2:
            await _save_cookies(page)
            return True
    return False


async def _login_with_credentials(page: Page, email: str, password: str) -> bool:
    """Login with email/password via the login form."""
    logger.info("Logging into LinkedIn as %s...", email)

    try:
        await page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded", timeout=60000)
    except Exception as e:
        logger.error("Failed to load login page: %s", str(e)[:80])
        return False

    login_sel = 'input[type="email"]:visible, #username:visible, input[name="session_key"]:visible'

    for _ in range(20):
        await asyncio.sleep(1)
        if "/feed" in page.url or "/search" in page.url:
            logger.info("Already logged in (redirected to feed)")
            await _save_cookies(page)
            return True
        if await page.locator(login_sel).count() > 0:
            break

    if "/feed" in page.url or "/search" in page.url:
        logger.info("Already logged in (redirected to feed)")
        await _save_cookies(page)
        return True

    if await page.locator(login_sel).count() == 0:
        screenshot_path = Path(__file__).parent / "data" / "login_debug.png"
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=str(screenshot_path))
        page_title = await page.title()
        logger.error(
            "Login form not found for %s | URL: %s | Title: %s",
            email, page.url[:60], page_title[:40],
        )
        return False

    email_input = page.locator(login_sel).first
    await email_input.click()
    await asyncio.sleep(random.uniform(0.3, 0.6))
    await email_input.type(email, delay=random.uniform(50, 120))
    await asyncio.sleep(random.uniform(0.8, 1.5))
    password_input = page.locator('input[type="password"]:visible')
    await password_input.click()
    await asyncio.sleep(random.uniform(0.2, 0.5))
    await password_input.type(password, delay=random.uniform(40, 100))
    await asyncio.sleep(random.uniform(0.5, 1.2))
    await page.get_by_role("button", name="Sign in", exact=True).click()

    try:
        await page.wait_for_url("**/feed/**", timeout=30000)
        logger.info("Login successful")
        await _save_cookies(page)
        return True
    except Exception:
        pass

    await asyncio.sleep(5)

    if "/feed" in page.url or "/search" in page.url or "linkedin.com/in/" in page.url:
        logger.info("Login successful")
        await _save_cookies(page)
        return True

    # Capture screenshot on any login failure for debugging
    screenshot_path = Path(__file__).parent / "data" / "login_debug.png"
    screenshot_path.parent.mkdir(parents=True, exist_ok=True)
    await page.screenshot(path=str(screenshot_path))

    if "checkpoint" in page.url or "challenge" in page.url:
        logger.warning("CAPTCHA/challenge for %s — skipping", email)
        return False

    page_title = await page.title()
    logger.warning("Login failed for %s — URL: %s | Title: %s", email, page.url[:60], page_title[:40])
    return False


async def _ensure_logged_in(page: Page) -> bool:
    """Try cookies first, then credentials to log in."""
    email = os.getenv("LINKEDIN_EMAIL", "")
    password = os.getenv("LINKEDIN_PASSWORD", "")
    if not email or not password:
        logger.error("LINKEDIN_EMAIL or LINKEDIN_PASSWORD not set")
        return False

    # Single login attempt: env cookie → file cookie → credentials (once each, no retry)
    cookies_env = os.getenv("LINKEDIN_COOKIES", "")
    if cookies_env:
        logger.info("Trying cookie for %s...", email[:25])
        if await _login_with_cookies(page, cookies_env):
            logger.info("Logged in via cookie")
            return True
        logger.info("Cookie expired — will try saved file or credentials once")

    if COOKIE_PATH.exists():
        try:
            if await _login_with_cookies(page, COOKIE_PATH.read_text()):
                logger.info("Logged in via saved cookie file")
                return True
        except Exception:
            pass

    await page.context.clear_cookies()
    return await _login_with_credentials(page, email, password)


def _split_posts(main_text: str) -> list[str]:
    """Split main page text into individual post segments."""
    segments = main_text.split("Feed post")
    posts = []
    for seg in segments[1:]:
        seg = seg.strip()
        if len(seg) > 50:
            posts.append(seg)
    return posts


def _is_remote_or_freelance(text: str) -> bool:
    return bool(_REMOTE_RE.search(text))


async def _search_posts(page: Page, query: str, global_query: bool = False) -> list[dict]:
    """Search LinkedIn for posts matching query and extract emails."""
    results: list[dict] = []
    encoded = query.replace(" ", "%20")
    url = f"https://www.linkedin.com/search/results/content/?keywords={encoded}&origin=GLOBAL_SEARCH_HEADER&sortBy=date_posted&datePosted=%22past-24h%22"

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
    except Exception as e:
        err = str(e)
        if "TOO_MANY_REDIRECTS" in err or "ERR_TOO_MANY" in err:
            logger.warning("Session expired (redirect loop). Stopping scrape — no re-login to avoid account block.")
            raise SessionExpiredError("Session expired (redirect loop)")
        logger.warning("Failed to load search for %r: %s", query, err[:60])
        return results

    await asyncio.sleep(random.uniform(5, 8))

    if "login" in page.url or "authwall" in page.url:
        logger.warning("Session expired (redirected to login). Stopping scrape — no re-login to avoid account block.")
        raise SessionExpiredError("Session expired (redirected to login)")

    prev_height = 0
    no_growth = 0
    for scroll_i in range(15):
        try:
            scroll_px = random.randint(600, 1200)
            await page.evaluate(f"window.scrollBy(0, {scroll_px})")
            await asyncio.sleep(random.uniform(2.0, 4.0))
            cur_height = await page.evaluate("document.body.scrollHeight")
            if cur_height > prev_height:
                no_growth = 0
                prev_height = cur_height
            else:
                no_growth += 1
                await asyncio.sleep(random.uniform(2.0, 3.5))
                cur_height = await page.evaluate("document.body.scrollHeight")
                if cur_height > prev_height:
                    no_growth = 0
                    prev_height = cur_height
            if no_growth >= 3:
                break
            if scroll_i > 0 and random.random() < 0.15:
                await page.evaluate(f"window.scrollBy(0, -{random.randint(100, 300)})")
                await asyncio.sleep(random.uniform(0.5, 1.5))
        except Exception:
            break

    try:
        main_text = await page.inner_text("main")
    except Exception:
        return results

    posts = _split_posts(main_text)

    for post_text in posts:
        emails = _extract_emails_from_text(post_text)
        if not emails:
            continue
        if global_query and not _is_remote_or_freelance(post_text):
            continue
        priority, role_key = _classify_post(post_text)
        if global_query and priority > 0:
            priority = 1
        poster = _extract_poster_name(post_text)
        company = _extract_company_from_text(post_text)

        for email in emails:
            results.append({
                "email": email,
                "poster_name": poster,
                "company": company,
                "post_url": page.url.split("?")[0],
                "priority": priority,
                "role_key": role_key,
                "source": "linkedin_search",
                "snippet": post_text[:200],
            })

    return results


async def scrape_linkedin_posts() -> tuple[list[dict], bool]:
    """
    Main entry point. Logs into LinkedIn, searches for hiring posts,
    extracts emails, classifies by priority, deduplicates.

    Uses GLOBAL_MODE env var to pick query set:
      GLOBAL_MODE=true  → Global/Remote/Freelance queries (~55)
      GLOBAL_MODE=false → India queries (~36)

    Returns (results, session_ok). session_ok=False means cookie expired
    mid-scrape — caller should send partial results but mark pipeline as failed.
    """
    queries, is_global = _get_active_queries()
    queries = list(queries)
    random.shuffle(queries)
    label = "GLOBAL" if is_global else "INDIA"
    logger.info("Search mode: %s (%d queries, shuffled)", label, len(queries))

    all_results: list[dict] = []
    session_ok = True

    async with AsyncCamoufox(
        headless=True,
        humanize=True,
        os=["windows", "macos"],
        locale="en-US",
        geoip=True,
        block_webrtc=True,
        window=(1280, 800),
        i_know_what_im_doing=True,
    ) as browser:
        try:
            page = await browser.new_page()

            if not await _ensure_logged_in(page):
                logger.error("Could not log into LinkedIn. Aborting scrape.")
                return [], False

            # Warm up — browse naturally before searching
            logger.info("Warming up session (browsing feed)...")
            await asyncio.sleep(random.uniform(3, 6))
            for _ in range(random.randint(2, 4)):
                await page.evaluate(f"window.scrollBy(0, {random.randint(300, 700)})")
                await asyncio.sleep(random.uniform(1.5, 3.5))
            warmup_pages = ["https://www.linkedin.com/notifications/", "https://www.linkedin.com/mynetwork/"]
            warmup_url = random.choice(warmup_pages)
            try:
                await page.goto(warmup_url, wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(random.uniform(2, 5))
                await page.evaluate(f"window.scrollBy(0, {random.randint(200, 500)})")
                await asyncio.sleep(random.uniform(1, 3))
            except Exception:
                pass
            await asyncio.sleep(random.uniform(2, 4))

            consecutive_failures = 0
            for i, query in enumerate(queries):
                logger.info("[%d/%d] [%s] Searching: %s", i + 1, len(queries), label, query[:50])
                try:
                    results = await _search_posts(page, query, global_query=is_global)
                except SessionExpiredError as e:
                    logger.error("Session expired: %s. Stopping scrape with partial results.", e)
                    session_ok = False
                    break
                all_results.extend(results)
                if results:
                    logger.info("  Found %d emails in this search", len(results))
                    consecutive_failures = 0
                else:
                    consecutive_failures += 1
                    if consecutive_failures >= 10:
                        logger.warning("10 consecutive empty searches — session likely dead. Stopping scrape.")
                        session_ok = False
                        break
                delay = random.uniform(12, 25)
                if i > 0 and i % random.randint(5, 8) == 0:
                    delay = random.uniform(30, 60)
                    logger.info("  Taking a natural pause (%.0fs)...", delay)
                await asyncio.sleep(delay)

            await _save_cookies(page)
        finally:
            await browser.close()

    # Dedup by email, keeping highest priority version
    best: dict[str, dict] = {}
    for r in all_results:
        email = r["email"].lower().strip()
        priority = r.get("priority", 0)
        if priority == 0:
            continue
        existing = best.get(email)
        if existing is None or priority < existing.get("priority", 99):
            best[email] = r

    deduped = sorted(best.values(), key=lambda x: x.get("priority", 3))

    logger.info("Post scraper: %d unique emails after dedup (from %d raw)",
                len(deduped), len(all_results))
    return deduped, session_ok
