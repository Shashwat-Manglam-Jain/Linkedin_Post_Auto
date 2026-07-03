"""
Career page auto-apply orchestrator.

Detects ATS type from URL, dispatches to the right handler,
tracks results in Neon DB, prevents duplicate applications.
"""

import asyncio
import logging
import os
import tempfile

logger = logging.getLogger(__name__)

ATS_PATTERNS = {
    "greenhouse": ["boards.greenhouse.io", "boards.eu.greenhouse.io"],
    "lever": ["jobs.lever.co"],
    "workable": ["apply.workable.com", "jobs.workable.com"],
    "ashby": ["jobs.ashbyhq.com"],
    "smartrecruiters": ["jobs.smartrecruiters.com"],
}


def detect_ats(url: str) -> str:
    """Detect ATS type from URL. Returns ATS name or 'generic'."""
    url_lower = url.lower()
    for ats, patterns in ATS_PATTERNS.items():
        if any(p in url_lower for p in patterns):
            return ats
    return "generic"


async def apply_to_job(job: dict, profile: dict, resume_pdf_bytes: bytes | None = None) -> dict:
    """
    Auto-apply to a job via its career page.

    Args:
        job: Job dict with at least 'url', 'company_name', 'title'
        profile: User profile dict with name, email, phone, linkedin, etc.
        resume_pdf_bytes: PDF resume as bytes (will be saved to temp file for upload)

    Returns:
        dict with: status, method, fields_filled, error, url
    """
    url = job.get("url", "")
    company = job.get("company_name", "unknown")

    if not url:
        return {"status": "no_url", "method": "none", "fields_filled": 0,
                "error": "No URL for this job", "url": ""}

    ats = detect_ats(url)
    logger.info("  Career apply: %s (%s) via %s", company, url[:50], ats)

    # Prepare profile with split name
    full_name = profile.get("name", profile.get("full_name", ""))
    parts = full_name.split() if full_name else []
    apply_profile = {
        "first_name": parts[0] if parts else "",
        "last_name": parts[-1] if len(parts) > 1 else "",
        "full_name": full_name,
        "email": profile.get("email", ""),
        "phone": profile.get("phone", ""),
        "linkedin": profile.get("linkedin", ""),
        "github": profile.get("github", ""),
        "portfolio": profile.get("portfolio", ""),
        "location": profile.get("location", ""),
        "current_company": profile.get("company_1_name", ""),
        "cover_letter": "",
    }

    # Save resume to temp file for Playwright upload
    resume_path = None
    if resume_pdf_bytes:
        try:
            name_slug = full_name.replace(" ", "_") if full_name else "Resume"
            fd, resume_path = tempfile.mkstemp(suffix=".pdf", prefix=f"{name_slug}_")
            with os.fdopen(fd, "wb") as f:
                f.write(resume_pdf_bytes)
        except Exception as e:
            logger.debug("Failed to save temp resume: %s", e)
            resume_path = None

    # Get a fresh page
    try:
        from contacts.playwright_scraper import get_page_for_career_apply
        page = await get_page_for_career_apply()
        if not page:
            return {"status": "browser_failed", "method": ats, "fields_filled": 0,
                    "error": "Playwright browser not available", "url": url}
    except Exception as e:
        return {"status": "browser_failed", "method": ats, "fields_filled": 0,
                "error": str(e)[:100], "url": url}

    # Dispatch to ATS handler
    try:
        if ats == "greenhouse":
            from career.greenhouse import apply_greenhouse
            result = await apply_greenhouse(page, url, apply_profile, resume_path)
        elif ats == "lever":
            from career.lever import apply_lever
            result = await apply_lever(page, url, apply_profile, resume_path)
        elif ats == "workable":
            from career.workable import apply_workable
            result = await apply_workable(page, url, apply_profile, resume_path)
        elif ats == "ashby":
            from career.ashby import apply_ashby
            result = await apply_ashby(page, url, apply_profile, resume_path)
        elif ats == "smartrecruiters":
            from career.smartrecruiters import apply_smartrecruiters
            result = await apply_smartrecruiters(page, url, apply_profile, resume_path)
        else:
            from career.generic import apply_generic
            result = await apply_generic(page, url, apply_profile, resume_path)

        result["url"] = url
        return result

    except Exception as e:
        logger.warning("  Career apply exception for %s: %s", company, e)
        return {"status": "failed", "method": ats, "fields_filled": 0,
                "error": str(e)[:150], "url": url}
    finally:
        try:
            await page.context.close()
        except Exception:
            pass
        if resume_path:
            try:
                os.unlink(resume_path)
            except Exception:
                pass


async def batch_career_apply(jobs: list[dict], profile: dict,
                              resume_generator=None,
                              max_applies: int = 50,
                              already_applied: set = None) -> list[dict]:
    """
    Apply to a batch of jobs via career pages.

    Args:
        jobs: List of job dicts with url, company_name, title, role_key
        profile: User profile
        resume_generator: Callable(role_key, job) -> bytes (PDF)
        max_applies: Maximum number of apply attempts
        already_applied: Set of company names already applied to (for dedup)

    Returns:
        List of result dicts
    """
    if already_applied is None:
        already_applied = set()

    results = []
    applied_count = 0

    for job in jobs:
        if applied_count >= max_applies:
            break

        company = job.get("company_name", "").lower().strip()
        if company in already_applied:
            logger.debug("  Skipping %s — already applied", company)
            continue

        url = job.get("url", "")
        if not url or not url.startswith("http"):
            continue

        # Generate resume for this job's role
        resume_bytes = None
        if resume_generator:
            try:
                resume_bytes = resume_generator(
                    job.get("role_key", "software_engineer"),
                    job,
                )
            except Exception as e:
                logger.debug("Resume generation failed for %s: %s", company, e)

        result = await apply_to_job(job, profile, resume_bytes)
        result["company_name"] = job.get("company_name", "")
        result["job_title"] = job.get("title", "")
        result["role_key"] = job.get("role_key", "")
        results.append(result)

        if result["status"] in ("applied", "submitted_unconfirmed"):
            applied_count += 1
            already_applied.add(company)
            logger.info("  [%d/%d] Career applied: %s (%s)",
                       applied_count, max_applies, company, result["method"])
        else:
            logger.info("  Career apply failed for %s: %s — %s",
                       company, result["status"], result.get("error", ""))

        # Small delay between applications
        await asyncio.sleep(2)

    logger.info("Career apply batch done: %d/%d successful",
               applied_count, len(results))
    return results
