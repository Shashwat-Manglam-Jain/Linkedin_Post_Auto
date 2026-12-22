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

SEARCH_QUERIES = [
    # ── AI / ML / GenAI (9) ──
    "remote AI engineer drop resume email",
    "remote GenAI developer share resume",
    "remote ML engineer send CV email",
    "remote LLM engineer hiring email",
    "AI developer remote contract resume",
    "machine learning remote hiring email",
    "GenAI remote freelance resume",
    "deep learning remote engineer email",
    "NLP engineer remote hiring email",
    # ── Data Scientist (6) ──
    "remote data scientist drop resume",
    "data scientist work from home email",
    "remote data scientist send CV",
    "data scientist freelance email resume",
    "remote data analyst hiring email",
    "data science remote share resume",
    # ── Data Engineer (6) ──
    "remote data engineer drop resume",
    "data engineer work from home email",
    "remote data engineer send CV",
    "data engineer freelance email resume",
    "remote ETL developer hiring email",
    "data pipeline remote engineer email",
    # ── Python / Django / FastAPI (8) ──
    "remote Python developer drop resume",
    "remote Django developer share resume",
    "remote FastAPI developer send CV",
    "Python developer freelance remote email",
    "remote Python backend hiring email",
    "Django developer work from home email",
    "FastAPI remote hiring email resume",
    "Python developer interested candidates email",
    # ── Backend / Node.js (7) ──
    "remote backend developer drop resume",
    "remote Node.js developer share resume",
    "NodeJS developer remote hiring email",
    "backend developer work from home email",
    "Node.js freelance contract resume email",
    "remote backend engineer send CV",
    "Express.js remote developer email",
    # ── Frontend (7) ──
    "remote frontend developer drop resume",
    "remote React developer share resume",
    "frontend developer work from home email",
    "remote Angular developer send CV",
    "frontend freelance contract resume email",
    "remote UI developer hiring email",
    "Vue developer remote hiring email",
    # ── Tester / QA (6) ──
    "remote QA engineer drop resume email",
    "remote tester hiring share resume",
    "QA engineer work from home email",
    "remote software tester send CV",
    "QA tester freelance contract email",
    "automation tester remote hiring email",
    # ── DevOps / Cloud (6) ──
    "remote DevOps engineer drop resume",
    "remote cloud engineer share resume email",
    "DevOps work from home email resume",
    "remote SRE engineer send CV email",
    "DevOps freelance contract resume email",
    "Kubernetes remote engineer hiring",
    # ── Full Stack / Software (6) ──
    "remote software engineer drop resume",
    "remote full stack developer resume email",
    "software developer work from home email",
    "remote fullstack developer send CV",
    "software engineer freelance contract email",
    "remote developer hiring mail resume",
    # ── Broad catch-all (4) ──
    "remote developer drop your resume email",
    "remote engineer hiring share resume",
    "worldwide remote developer resume email",
    "contract remote developer kindly share",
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
    t = text.lower()

    exclude_kw = [
        "ios developer", "android developer", "mobile developer",
        "seo specialist", "marketing manager", "sales executive",
        "content writer", "graphic designer",
    ]
    ai_kw = [
        "ai engineer", "ai/ml", "genai", "gen ai", "generative ai",
        "ml engineer", "machine learning", "llm", "deep learning",
        "nlp", "computer vision", "ai developer", "prompt engineer",
        "mlops", "langchain", "pytorch", "tensorflow", "rag",
        "agentic ai", "transformer", "huggingface",
    ]
    data_sci_kw = [
        "data scientist", "data science", "data analytics",
        "data analyst",
    ]
    data_eng_kw = [
        "data engineer", "etl developer", "data pipeline",
        "data warehouse", "airflow", "spark engineer",
    ]
    py_kw = [
        "python developer", "python engineer",
        "django", "fastapi", "flask", "python backend",
    ]
    backend_kw = [
        "backend developer", "backend engineer", "api developer",
        "node.js developer", "nodejs developer", "node developer",
        "express.js", "nestjs",
    ]
    frontend_kw = [
        "frontend developer", "frontend engineer", "front end developer",
        "react developer", "angular developer", "vue developer",
        "ui developer", "next.js developer", "nextjs developer",
    ]
    tester_kw = [
        "qa engineer", "qa tester", "test engineer", "sdet",
        "automation tester", "software tester", "quality assurance",
        "selenium", "testing engineer",
    ]
    cloud_kw = [
        "cloud engineer", "devops engineer", "devops", "sre",
        "platform engineer", "infrastructure engineer",
        "site reliability", "kubernetes engineer", "docker engineer",
    ]
    fullstack_kw = [
        "full stack", "fullstack", "full-stack",
    ]
    sw_kw = [
        "software engineer", "software developer",
    ]

    for kw in exclude_kw:
        if kw in t:
            return 0, ""
    for kw in ai_kw:
        if kw in t:
            return 1, "ai_ml_engineer"
    for kw in data_sci_kw:
        if kw in t:
            return 1, "ai_ml_engineer"
    for kw in data_eng_kw:
        if kw in t:
            return 1, "python_developer"
    for kw in py_kw:
        if kw in t:
            return 1, "python_developer"
    for kw in backend_kw:
        if kw in t:
            return 1, "software_engineer"
    for kw in frontend_kw:
        if kw in t:
            return 1, "software_engineer"
    for kw in tester_kw:
        if kw in t:
            return 1, "software_engineer"
    for kw in cloud_kw:
        if kw in t:
            return 1, "cloud_devops_engineer"
    for kw in fullstack_kw:
        if kw in t:
            return 1, "software_engineer"
    for kw in sw_kw:
        if kw in t:
            return 1, "software_engineer"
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


async def _load_cookies(context) -> bool:
    # Try env var first (for GitHub Actions), then local file
    cookie_env = os.getenv("LINKEDIN_COOKIES", "")
    if cookie_env:
        try:
            cookies = json.loads(cookie_env)
            await context.add_cookies(cookies)
            logger.info("Loaded LinkedIn cookies from LINKEDIN_COOKIES env var")
            return True
        except Exception:
            logger.warning("Failed to parse LINKEDIN_COOKIES env var")
    if not COOKIE_PATH.exists():
        return False
    try:
        cookies = json.loads(COOKIE_PATH.read_text())
        await context.add_cookies(cookies)
        logger.info("Loaded saved LinkedIn cookies from file")
        return True
    except Exception:
        return False


async def _login(page: Page) -> bool:
    email = os.getenv("LINKEDIN_EMAIL", "")
    password = os.getenv("LINKEDIN_PASSWORD", "")
    if not email or not password:
        logger.error("LINKEDIN_EMAIL or LINKEDIN_PASSWORD not set in .env")
        return False

    logger.info("Logging into LinkedIn as %s...", email)
    await page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded", timeout=60000)
    await asyncio.sleep(random.uniform(2, 4))

    email_input = page.locator('input[type="email"]:visible')
    await email_input.fill(email)
    await asyncio.sleep(random.uniform(0.5, 1))
    password_input = page.locator('input[type="password"]:visible')
    await password_input.fill(password)
    await asyncio.sleep(random.uniform(0.5, 1))
    await page.get_by_role("button", name="Sign in", exact=True).click()

    try:
        await page.wait_for_url("**/feed/**", timeout=30000)
        logger.info("Login successful — redirected to feed")
        await _save_cookies(page)
        return True
    except Exception:
        pass

    await asyncio.sleep(5)

    if "/feed" in page.url or "/search" in page.url or "linkedin.com/in/" in page.url:
        logger.info("Login successful")
        await _save_cookies(page)
        return True

    if "checkpoint" in page.url or "challenge" in page.url:
        logger.warning("LinkedIn security checkpoint — may need manual verification")
        return False

    logger.warning("Login may have failed — URL: %s", page.url[:60])
    return False


async def _ensure_logged_in(page: Page) -> bool:
    has_cookies = await _load_cookies(page.context)

    if has_cookies:
        await page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(random.uniform(2, 3))
        if "/feed" in page.url:
            logger.info("Already logged in via saved cookies")
            return True

    return await _login(page)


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


async def _search_posts(page: Page, query: str, global_query: bool = False) -> list[dict]:
    """Search LinkedIn for posts matching query and extract emails."""
    results: list[dict] = []
    encoded = query.replace(" ", "%20")
    url = f"https://www.linkedin.com/search/results/content/?keywords={encoded}&origin=GLOBAL_SEARCH_HEADER&sortBy=date_posted&datePosted=%22past-24h%22"

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
    except Exception as e:
        logger.warning("Failed to load search for %r: %s", query, str(e)[:60])
        return results

    await asyncio.sleep(random.uniform(3, 5))

    if "login" in page.url or "authwall" in page.url:
        logger.warning("Session expired during search")
        return results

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

            for i, query in enumerate(SEARCH_QUERIES):
                logger.info("[%d/%d] Searching: %s", i + 1, len(SEARCH_QUERIES), query[:50])
                results = await _search_posts(page, query, global_query=True)
                all_results.extend(results)
                if results:
                    logger.info("  Found %d emails in this search", len(results))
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
