"""
LinkedIn post scraper — logs into LinkedIn, searches for hiring posts,
extracts emails from post text.

Uses Playwright async API (headless Chromium) with credentials from .env.
"""

import os
import re
import json
import asyncio
import random
import logging
from pathlib import Path
from playwright.async_api import async_playwright, Page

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

INDIA_QUERIES = [
    # ── P1: AI / GenAI / ML / Data Science (7) ──
    "AI engineer hiring share resume India",
    "GenAI developer interested candidates India",
    "machine learning hiring share resume India",
    "LLM developer hiring forward resume India",
    "deep learning engineer hiring resume India",
    "data scientist hiring share resume India",
    "data analyst interested candidates India",
    # ── P2: Python / Django / FastAPI (3) ──
    "hiring Python developer share resume India",
    "Django developer interested candidates India",
    "FastAPI developer interested candidates India",
    # ── P3: DevOps / Cloud (2) ──
    "DevOps engineer hiring share resume India",
    "cloud engineer interested candidates India",
    # ── P4: Full Stack (3) ──
    "full stack developer hiring resume India",
    "full stack engineer interested candidates India",
    "MERN stack developer hiring India",
    # ── Broad catch-all (2) ──
    "hiring developer interested candidates India",
    "hiring engineer share resume email India",
]

GLOBAL_QUERIES = [
    # ── AI / GenAI / ML (4) ──
    "remote AI engineer share resume email",
    "remote GenAI developer share resume",
    "remote ML engineer forward resume",
    "remote LLM developer hiring resume",
    # ── Data Science (3) ──
    "remote data scientist share resume",
    "remote data analyst forward resume email",
    "data science remote hiring share resume",
    # ── Python (3) ──
    "remote Python developer share resume",
    "remote Django developer share resume",
    "remote FastAPI developer share resume",
    # ── Backend (2) ──
    "remote backend developer forward resume",
    "remote Node.js developer share resume",
    # ── Frontend (2) ──
    "remote frontend developer share resume",
    "remote React developer send CV email",
    # ── Full Stack (2) ──
    "remote full stack developer share resume",
    "remote MERN developer share resume",
    # ── DevOps (2) ──
    "remote DevOps engineer forward resume",
    "remote cloud engineer share resume email",
    # ── Broad catch-all (2) ──
    "remote developer share resume hiring email",
    "remote engineer hiring forward resume email",
]

SEARCH_QUERIES = INDIA_QUERIES + GLOBAL_QUERIES

# ── Saved queries (not active, add back when needed) ──
_EXTRA_INDIA_QUERIES = [
    # P1 Data Science extra
    "data science hiring send CV India",
    "data analytics hiring share resume India",
    # P3 DevOps extra
    "DevOps developer interested candidates India",
    # P4 Backend
    "backend developer hiring share resume India",
    "Node.js developer interested candidates India",
    "backend engineer interested candidates India",
    # P5 Data Engineering
    "data engineer hiring send CV India",
    "ETL developer hiring share resume India",
    "data pipeline interested candidates India",
    # P6 Tester / QA
    "QA engineer hiring send resume India",
    "selenium tester interested candidates India",
    "automation tester hiring share resume India",
    # P7 React Native / App
    "React Native developer hiring India",
    "app developer hiring share resume India",
    # P8 Frontend
    "frontend developer hiring resume India",
    "React developer interested candidates India",
    "Angular developer hiring share resume India",
    # Broad
    "hiring developer forward resume India",
    "Python engineer hiring forward resume India",
]

_EXTRA_GLOBAL_QUERIES = [
    # AI extra
    "AI engineer work from home share resume",
    "remote deep learning engineer share resume",
    "remote NLP engineer send CV email",
    # Data Science extra
    "hiring data scientist remote share resume",
    "remote data analyst share resume email",
    # Data Engineering
    "remote data engineer send CV email",
    "data engineer work from home share resume",
    "remote ETL developer forward resume",
    "data pipeline remote hiring resume",
    "remote data warehouse engineer share resume",
    # Python extra
    "Python developer work from home resume",
    "Python backend remote hiring share resume",
    "remote Python engineer send CV email",
    # Backend extra
    "backend developer work from home email",
    "remote backend engineer send CV email",
    # Frontend extra
    "frontend developer work from home resume",
    "remote Angular developer share resume",
    "remote Vue developer share resume",
    # Full Stack extra
    "remote fullstack developer send CV email",
    "full stack work from home hiring resume",
    # DevOps extra
    "DevOps engineer work from home resume",
    "remote DevOps developer send CV",
    "remote AWS engineer share resume email",
    # Tester / QA
    "remote tester QA hiring share resume",
    "remote QA engineer send CV email",
    "remote automation tester share resume",
    "remote selenium playwright tester resume",
    "remote test engineer share resume email",
    # React Native / App
    "remote React Native developer resume",
    "React Native developer work from home",
    "remote app developer share resume email",
    "remote app developer forward resume email",
    # Broad extra
    "work from home developer send CV email",
    "remote hiring developer send resume email",
    "WFH developer hiring share resume email",
]

REMOTE_FREELANCE_KW = [
    "remote", "freelance", "freelancer", "contract", "contractor",
    "work from home", "wfh", "anywhere", "worldwide", "global",
    "distributed", "location independent", "hybrid remote",
]

COOKIE_PATH = Path(__file__).parent / "data" / "linkedin_cookies.json"


def _is_valid_email(email: str) -> bool:
    lower = email.lower()
    local = lower.split("@")[0]
    domain = lower.split("@")[-1]
    if domain in SKIP_EMAIL_DOMAINS:
        return False
    if any(local.startswith(p) for p in SKIP_EMAIL_PREFIXES):
        return False
    if any(ext in lower for ext in [".png", ".jpg", ".gif", ".svg", ".css", ".js"]):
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


def _classify_post(text: str) -> tuple[int, str]:
    """Classify post by role. Returns (priority, role_key).
    Priority 1-9 for India (1=highest). Global queries override to 1."""
    t = text.lower()

    exclude_kw = [
        "ios developer", "android developer",
        "seo specialist", "marketing manager", "sales executive",
        "content writer", "graphic designer",
    ]

    # Priority order checked top-to-bottom (P1 first → P4 last)
    role_groups = [
        # P1: AI/GenAI/ML + Data Science/Analytics
        (1, "ai_ml_engineer", [
            "ai engineer", "ai/ml", "genai", "gen ai", "generative ai",
            "ml engineer", "machine learning", "llm", "deep learning",
            "nlp", "computer vision", "ai developer", "prompt engineer",
            "mlops", "langchain", "pytorch", "tensorflow", "rag",
            "agentic ai", "transformer", "huggingface",
            "data scientist", "data science", "data analytics",
            "data analyst",
        ]),
        # P2: Python / Django / FastAPI
        (2, "python_developer", [
            "python developer", "python engineer",
            "python backend",
            "django", "fastapi", "flask",
        ]),
        # P3: DevOps / Cloud / SRE
        (3, "cloud_devops_engineer", [
            "cloud engineer", "devops engineer", "devops", "sre",
            "platform engineer", "infrastructure engineer",
            "site reliability", "kubernetes engineer", "docker engineer",
        ]),
        # P4: Full Stack (React/Node.js + Python/Django/FastAPI)
        (4, "full_stack_developer", [
            "full stack", "fullstack", "full-stack",
            "node.js developer", "nodejs developer", "node developer",
            "express.js", "nestjs",
            "mern", "mean stack",
        ]),
        # P4b: Backend Developer
        (4, "backend_engineer", [
            "backend developer", "backend engineer",
        ]),
        # P5: Data Engineering / ETL
        (5, "data_engineer", [
            "data engineer", "etl developer", "data pipeline",
            "data warehouse", "airflow", "spark engineer",
        ]),
        # P6: Tester / QA
        (6, "software_tester_qa", [
            "qa engineer", "qa tester", "test engineer", "sdet",
            "automation tester", "software tester", "quality assurance",
            "selenium", "playwright", "testing engineer",
        ]),
        # P7: App Dev (React Native)
        (7, "react_native_developer", [
            "react native", "react-native",
            "app developer", "app development",
        ]),
        # P8: Frontend
        (8, "frontend_developer", [
            "frontend developer", "frontend engineer", "front end developer",
            "react developer", "angular developer", "vue developer",
            "ui developer", "next.js developer", "nextjs developer",
            "html developer", "css developer", "ui/ux developer",
        ]),
    ]

    for kw in exclude_kw:
        if kw in t:
            return 0, ""

    for priority, role_key, keywords in role_groups:
        for kw in keywords:
            if len(kw) <= 4:
                if re.search(r'\b' + re.escape(kw) + r'\b', t):
                    return priority, role_key
            elif kw in t:
                return priority, role_key

    # Catch-all for generic software roles
    for kw in ["software engineer", "software developer", "api developer"]:
        if kw in t:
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
    await email_input.fill(email)
    await asyncio.sleep(random.uniform(0.5, 1))
    password_input = page.locator('input[type="password"]:visible')
    await password_input.fill(password)
    await asyncio.sleep(random.uniform(0.5, 1))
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

    # Try cookies: env var → local file
    cookies_env = os.getenv("LINKEDIN_COOKIES", "")
    if cookies_env:
        logger.info("Trying cookies for %s...", email[:25])
        if await _login_with_cookies(page, cookies_env):
            logger.info("Logged in via cookies")
            return True
        logger.info("Cookies expired")

    if COOKIE_PATH.exists():
        try:
            if await _login_with_cookies(page, COOKIE_PATH.read_text()):
                logger.info("Logged in via saved cookie file")
                return True
        except Exception:
            pass

    # Fall back to credentials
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
    t = text.lower()
    return any(kw in t for kw in REMOTE_FREELANCE_KW)


async def _relogin(page: Page) -> bool:
    """Re-login when session expires mid-scrape."""
    logger.info("Session expired — attempting re-login...")
    try:
        await page.context.clear_cookies()
        return await _ensure_logged_in(page)
    except Exception as e:
        logger.error("Re-login failed: %s", str(e)[:60])
        return False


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
            logger.warning("Redirect loop detected — session likely expired, re-logging in...")
            if not await _relogin(page):
                raise SessionExpiredError("Re-login failed after redirect loop")
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            except Exception:
                return results
        else:
            logger.warning("Failed to load search for %r: %s", query, err[:60])
            return results

    await asyncio.sleep(random.uniform(3, 5))

    if "login" in page.url or "authwall" in page.url:
        if not await _relogin(page):
            raise SessionExpiredError("Re-login failed after redirect to login page")
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        except Exception:
            return results
        await asyncio.sleep(random.uniform(3, 5))

    for _ in range(4):
        await page.evaluate("window.scrollBy(0, 800)")
        await asyncio.sleep(random.uniform(1.5, 3))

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


async def scrape_linkedin_posts() -> list[dict]:
    """
    Main entry point. Logs into LinkedIn, searches for hiring posts,
    extracts emails, classifies by priority, deduplicates.
    """
    all_results: list[dict] = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        try:
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                viewport={"width": 1280, "height": 800},
                locale="en-US",
            )
            page = await context.new_page()

            if not await _ensure_logged_in(page):
                logger.error("Could not log into LinkedIn. Aborting scrape.")
                return []

            global_start = len(INDIA_QUERIES)
            consecutive_failures = 0
            for i, query in enumerate(SEARCH_QUERIES):
                is_global = i >= global_start
                label = "GLOBAL" if is_global else "INDIA"
                logger.info("[%d/%d] [%s] Searching: %s", i + 1, len(SEARCH_QUERIES), label, query[:50])
                try:
                    results = await _search_posts(page, query, global_query=is_global)
                except SessionExpiredError as e:
                    logger.error("Session lost and re-login failed: %s. Stopping scrape.", e)
                    break
                all_results.extend(results)
                if results:
                    logger.info("  Found %d emails in this search", len(results))
                    consecutive_failures = 0
                else:
                    consecutive_failures += 1
                    if consecutive_failures >= 10:
                        logger.warning("10 consecutive empty searches — session may be dead, attempting re-login...")
                        if not await _relogin(page):
                            logger.error("Re-login failed after 10 consecutive failures. Stopping.")
                            break
                        consecutive_failures = 0
                await asyncio.sleep(random.uniform(5, 10))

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
    return deduped
