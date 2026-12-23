"""
LinkedIn Post Pipeline — Scrape posts with emails → Send via API

Finds LinkedIn posts where people share hiring needs and include their email.
Extracts emails directly from posts. No job board scraping or contact guessing.

India queries: 9-level priority (P1 AI/ML → P9 Frontend).
Global/Remote queries: all equal priority (P1).
Runs at 5 AM IST, scrapes previous day's posts.
Tue-Sat = new emails. Sun/Mon = follow-ups for current week's emails.

Usage:
  python run.py                  # auto: weekday = scrape+send, weekend = follow-up
  python run.py --scrape-only    # scrape and display (no emails)
  python run.py --followup       # force follow-up mode
  python run.py --dry-run        # full pipeline but don't send
  python run.py --send           # force send mode (even on weekends)
"""

import asyncio
import os
import random
import logging
import sys
import httpx
from datetime import datetime, timezone, timedelta

from dotenv import load_dotenv
load_dotenv()

from config import (
    EMAIL_API_URL, MODE,
    SEND_DELAY_MIN, SEND_DELAY_MAX,
)
from post_scraper import scrape_linkedin_posts
from sent_db import (
    record_sent_batch, get_week_sent,
    record_followup, get_sent_emails,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("pipeline")

IST = timezone(timedelta(hours=5, minutes=30))

# ── Template round-robin ──────────────────────────────────────────────

TEMPLATES = ["highlights", "professional", "key_highlights", "linkedin_inquiry", "direct"]

ROLE_TITLES = {
    "ai_ml_engineer": "AI/ML Engineer",
    "python_developer": "Python Developer",
    "software_engineer": "Software Engineer",
    "cloud_devops_engineer": "Cloud/DevOps Engineer",
    "data_scientist": "Data Scientist",
    "data_engineer": "Data Engineer",
    "software_tester_qa": "QA Engineer",
    "frontend_developer": "Frontend Developer",
    "backend_engineer": "Backend Developer",
    "full_stack_developer": "Full-Stack Developer",
    "react_native_developer": "React Native Developer",
}

FOLLOWUP_MESSAGES = [
    {
        "subject": "Following up – {role} Application | Shashwat Manglam Jain",
        "body": (
            "Hi {hr_name},\n\n"
            "I had shared my resume earlier this week for the {role} opportunity"
            "{at_company}. I wanted to follow up and check if you had a chance to review it.\n\n"
            "I am available for a discussion at your convenience. "
            "Please let me know if any additional details are needed.\n\n"
            "Looking forward to hearing from you.\n\n"
            "Best regards,\n"
            "Shashwat Manglam Jain\n"
            "+91 9424422001 | shashwat100k@gmail.com"
        ),
    },
    {
        "subject": "Quick follow-up – {role} Position",
        "body": (
            "Hi {hr_name},\n\n"
            "Just following up on my application for the {role} role"
            "{at_company} from earlier this week.\n\n"
            "I believe my experience in Python backend development and AI/ML engineering "
            "could be a good fit. Happy to connect at your convenience.\n\n"
            "Regards,\n"
            "Shashwat Manglam Jain\n"
            "shashwat100k@gmail.com | +91 9424422001"
        ),
    },
    {
        "subject": "Re: {role} Application – Any update?",
        "body": (
            "Hi {hr_name},\n\n"
            "I hope you are doing well. I am writing to follow up on my earlier email "
            "regarding the {role} opportunity{at_company}.\n\n"
            "I remain very interested in the position and would appreciate any update "
            "on the application status.\n\n"
            "Thank you for your time.\n\n"
            "Best regards,\n"
            "Shashwat Manglam Jain"
        ),
    },
]

_template_counter = 0
_followup_counter = 0


def _next_template() -> str:
    global _template_counter
    idx = _template_counter % len(TEMPLATES)
    _template_counter += 1
    return TEMPLATES[idx]


def _next_followup_message(role_key: str, hr_name: str, company: str) -> dict:
    global _followup_counter
    idx = _followup_counter % len(FOLLOWUP_MESSAGES)
    _followup_counter = idx + 1
    tpl = FOLLOWUP_MESSAGES[idx]
    role = ROLE_TITLES.get(role_key, "Software Engineer")
    name = hr_name if hr_name else "Team"
    at_company = f" at {company}" if company else ""
    return {
        "subject": tpl["subject"].format(role=role, hr_name=name, at_company=at_company),
        "body": tpl["body"].format(role=role, hr_name=name, at_company=at_company),
    }


def _is_followup_day() -> bool:
    """Sun/Mon = follow-up days (we scrape previous day, so Sat/Sun posts)."""
    return datetime.now(IST).weekday() in (6, 0)


async def verify_email(client: httpx.AsyncClient, email: str) -> tuple[bool, int, str]:
    """Verify email via API. Returns (is_valid, score, reason)."""
    try:
        resp = await client.post(
            f"{EMAIL_API_URL}/validate-email",
            json={"email": email, "skip_smtp": True},
            timeout=15.0,
        )
        data = resp.json()
        score = data.get("score", 0)
        valid = data.get("valid", False)
        reason = data.get("reason", "unknown")
        return valid and score >= 50, score, reason
    except Exception as e:
        logger.warning("Email verification failed for %s: %s — sending anyway", email, e)
        return True, -1, "verification unavailable"


async def verify_emails(client: httpx.AsyncClient, posts: list[dict]) -> list[dict]:
    """Verify all emails and return only valid ones (score >= 50)."""
    verified = []
    rejected = 0
    for post in posts:
        ok, score, reason = await verify_email(client, post["email"])
        if ok:
            verified.append(post)
            label = f"score={score}" if score >= 0 else "skipped"
            logger.info("  ✓ %s (%s)", post["email"], label)
        else:
            rejected += 1
            logger.info("  ✗ %s rejected (score=%d, %s)", post["email"], score, reason)
    logger.info("Email verification: %d valid, %d rejected", len(verified), rejected)
    return verified


async def send_via_api(client: httpx.AsyncClient, to_email: str,
                       hr_name: str = "", company_name: str = "",
                       role_key: str = "ai_ml_engineer",
                       template_style: str = "highlights",
                       custom_subject: str = "",
                       custom_body: str = "",
                       attach_resume: bool = True) -> dict:
    try:
        payload = {
            "to_email": to_email,
            "hr_name": hr_name or "",
            "company_name": company_name or "",
            "experience_years": "1",
        }
        if custom_subject and custom_body:
            payload["custom_subject"] = custom_subject
            payload["custom_body"] = custom_body
            if attach_resume:
                payload["role_key"] = role_key
        else:
            payload["role_key"] = role_key
            payload["template_style"] = template_style
        resp = await client.post(f"{EMAIL_API_URL}/send-direct", data=payload)
        result = resp.json()
        label = custom_subject[:40] if custom_subject else f"{role_key}/{template_style}"
        logger.info("API [%s] %s → %s: %s",
                    label, to_email, company_name or "?",
                    result.get("status", "unknown"))
        return result
    except Exception as e:
        logger.error("API send failed for %s: %s", to_email, e)
        return {"status": "failed", "error": str(e)}


async def run_followup(dry_run: bool = False):
    logger.info("=" * 60)
    logger.info("FOLLOW-UP MODE — %s", datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"))
    logger.info("=" * 60)

    pending = get_week_sent(days=6)
    if not pending:
        logger.info("No emails from this week (Tue-Sat) need follow-up.")
        return

    logger.info("Found %d emails from this week needing follow-up", len(pending))
    sent_count = 0

    async with httpx.AsyncClient(timeout=30.0) as client:
        for entry in pending:
            email = entry["email"]
            company = entry.get("company", "")
            hr_name = entry.get("hr_name", "")
            role_key = entry.get("role_key", "ai_ml_engineer")
            msg = _next_followup_message(role_key, hr_name, company)

            logger.info("  Follow-up → %s (%s) | %s", email, company or "?", msg["subject"][:50])
            if dry_run:
                logger.info("    [DRY RUN] Would send follow-up")
                sent_count += 1
                continue

            result = await send_via_api(
                client, to_email=email, hr_name=hr_name, company_name=company,
                role_key=role_key,
                custom_subject=msg["subject"], custom_body=msg["body"],
                attach_resume=False,
            )

            if result.get("status") in ("queued", "sent"):
                record_followup(email)
                sent_count += 1
            else:
                logger.warning("    Follow-up failed: %s", result.get("error", "unknown"))

            await asyncio.sleep(random.uniform(SEND_DELAY_MIN, SEND_DELAY_MAX))

    logger.info("\nFollow-up complete: %d/%d sent", sent_count, len(pending))


async def run_pipeline(dry_run: bool = False, scrape_only: bool = False):
    logger.info("=" * 60)
    logger.info("LinkedIn Post Pipeline — %s",
                datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"))
    global_mode = os.getenv("GLOBAL_MODE", "false").strip().lower() == "true"
    region = "GLOBAL/Remote" if global_mode else "INDIA"
    logger.info("Mode: %s | Region: %s | Dry run: %s", MODE.upper(), region, dry_run)
    logger.info("=" * 60)

    # Step 1: Scrape LinkedIn posts for emails
    logger.info("\n[Step 1/3] Scraping LinkedIn posts for emails...")
    posts, session_ok = await scrape_linkedin_posts()

    if not posts:
        if not session_ok:
            logger.error("Cookie expired — no emails scraped. Update LINKEDIN_COOKIES secret.")
            sys.exit(1)
        logger.warning("No posts with emails found. Exiting.")
        return

    # Step 2: Filter against already-sent emails
    already_sent = get_sent_emails()
    new_posts = [p for p in posts if p["email"] not in already_sent]

    logger.info("Found: %d emails | Already sent: %d | New: %d",
                len(posts), len(posts) - len(new_posts), len(new_posts))

    by_role: dict[str, int] = {}
    for p in new_posts:
        rk = p.get("role_key", "unknown")
        by_role[rk] = by_role.get(rk, 0) + 1
    logger.info("  By role: %s", " | ".join(f"{k}: {v}" for k, v in by_role.items()))

    new_posts.sort(key=lambda x: x.get("priority", 9))

    logger.info("\n  %-3s  %-2s  %-30s  %-25s  %-18s",
                "#", "P", "Email", "Company", "Role")
    logger.info("  %s", "-" * 85)
    for i, p in enumerate(new_posts[:50], 1):
        logger.info("  %-3d  P%d  %-30s  %-25s  %-18s",
                    i, p.get("priority", 9),
                    p["email"][:29],
                    (p.get("company") or "?")[:24],
                    p.get("role_key", "")[:17])

    if scrape_only:
        logger.info("\n[Scrape-only] Done. %d new emails found.", len(new_posts))
        return

    if not new_posts:
        logger.info("No new emails to send.")
        if not session_ok:
            logger.error("Cookie expired mid-scrape. Update LINKEDIN_COOKIES secret.")
            sys.exit(1)
        return

    # Step 2.5: Verify emails before sending
    logger.info("\n[Step 2/3] Verifying emails...")
    async with httpx.AsyncClient(timeout=30.0) as verify_client:
        new_posts = await verify_emails(verify_client, new_posts)

    if not new_posts:
        logger.info("No valid emails after verification.")
        return

    # Step 3: Send emails via API with template round-robin
    logger.info("\n[Step 3/3] Sending emails...")
    sent_count = 0
    failed_count = 0
    pending_records: list[dict] = []

    async with httpx.AsyncClient(timeout=30.0) as client:
        for post in new_posts:
            email = post["email"]
            company = post.get("company", "")
            hr_name = post.get("poster_name", "")
            role_key = post.get("role_key", "software_engineer")
            priority = post.get("priority", 9)
            template = _next_template()

            logger.info("  P%d [%s/%s] → %s (%s)",
                        priority, role_key, template, email, company or "?")

            if dry_run:
                logger.info("    [DRY RUN] Would send")
                pending_records.append(dict(
                    email=email, company=company, hr_name=hr_name,
                    role_key=role_key, job_title=ROLE_TITLES.get(role_key, "Software Engineer"),
                    job_url=post.get("post_url", ""), status="dry_run",
                ))
                sent_count += 1
                continue

            result = await send_via_api(
                client, to_email=email, hr_name=hr_name, company_name=company,
                role_key=role_key, template_style=template,
            )

            status = "sent" if result.get("status") in ("queued", "sent") else "failed"
            pending_records.append(dict(
                email=email, company=company, hr_name=hr_name,
                role_key=role_key, job_title=ROLE_TITLES.get(role_key, "Software Engineer"),
                job_url=post.get("post_url", ""), status=status,
            ))
            if status == "sent":
                sent_count += 1
            else:
                failed_count += 1
                logger.warning("    Failed: %s", result.get("error", "unknown"))

            # Save every 5 emails to prevent loss on timeout
            if len(pending_records) >= 5:
                record_sent_batch(pending_records)
                pending_records = []

            await asyncio.sleep(random.uniform(SEND_DELAY_MIN, SEND_DELAY_MAX))

    if pending_records:
        record_sent_batch(pending_records)

    # Summary
    logger.info("\n" + "=" * 60)
    if not session_ok:
        logger.error("Pipeline PARTIAL — cookie expired mid-scrape. Sent what was fetched. Update LINKEDIN_COOKIES secret.")
        logger.info("  Posts found: %d | New emails: %d | Sent: %d | Failed: %d",
                    len(posts), len(new_posts), sent_count, failed_count)
        logger.info("=" * 60)
        sys.exit(1)
    logger.info("Pipeline Complete!")
    logger.info("  Posts found: %d | New emails: %d | Sent: %d | Failed: %d",
                len(posts), len(new_posts), sent_count, failed_count)
    logger.info("=" * 60)


async def main():
    dry_run = "--dry-run" in sys.argv
    scrape_only = "--scrape-only" in sys.argv
    force_followup = "--followup" in sys.argv
    force_send = "--send" in sys.argv

    if force_followup:
        await run_followup(dry_run=dry_run)
    elif scrape_only:
        await run_pipeline(dry_run=False, scrape_only=True)
    elif _is_followup_day() and not dry_run and not force_send:
        logger.info("Follow-up day (Sun/Mon) — previous day was weekend")
        await run_followup(dry_run=dry_run)
    else:
        await run_pipeline(dry_run=dry_run)


if __name__ == "__main__":
    asyncio.run(main())
