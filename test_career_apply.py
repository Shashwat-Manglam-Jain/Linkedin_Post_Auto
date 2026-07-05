"""
Test Playwright career page auto-apply on real ATS systems.
Strategy: Start from company board pages → click into a job → find Apply → fill form.
Does NOT submit. Takes screenshots at each step.
"""

import asyncio
import os
import json
import time
from pathlib import Path
from playwright.async_api import async_playwright, TimeoutError as PWTimeout

SCREENSHOTS_DIR = Path("/mnt/mydata/auto-job-applier/test_screenshots")
SCREENSHOTS_DIR.mkdir(exist_ok=True)

PROFILE = {
    "first_name": "Shashwat",
    "last_name": "Jain",
    "full_name": "Shashwat Jain",
    "email": "shashwat100k@gmail.com",
    "phone": "+919424422001",
    "linkedin": "https://linkedin.com/in/shashwatjain",
    "github": "https://github.com/shashwatjain",
    "portfolio": "https://shashwatjain.dev",
    "location": "Indore, India",
}

RESUME_PATH = None
for d in ["/mnt/mydata/email-resume/backend/generated_resumes",
          "/mnt/mydata/auto-job-applier/generated_resumes"]:
    if os.path.isdir(d):
        for f in os.listdir(d):
            if f.endswith(".pdf"):
                RESUME_PATH = os.path.join(d, f)
                break
    if RESUME_PATH:
        break

print(f"Resume PDF: {RESUME_PATH or 'NOT FOUND'}")

# Board-level pages (always live — companies always have their board up)
TEST_BOARDS = [
    {"name": "Greenhouse - Honeycomb", "ats": "greenhouse",
     "url": "https://boards.greenhouse.io/honeycomb"},
    {"name": "Greenhouse - Discord", "ats": "greenhouse",
     "url": "https://boards.greenhouse.io/discord"},
    {"name": "Ashby - Notion", "ats": "ashby",
     "url": "https://jobs.ashbyhq.com/notion"},
    {"name": "Ashby - Linear", "ats": "ashby",
     "url": "https://jobs.ashbyhq.com/linear"},
    {"name": "Lever - Navan", "ats": "lever",
     "url": "https://jobs.lever.co/navan"},
    {"name": "SmartRecruiters - Visa", "ats": "smartrecruiters",
     "url": "https://jobs.smartrecruiters.com/Visa"},
    {"name": "Workable - Toggl", "ats": "workable",
     "url": "https://apply.workable.com/toggl/"},
]


def _log(msg):
    print(f"    {msg}")


async def _screenshot(page, name):
    try:
        path = SCREENSHOTS_DIR / f"{name}.png"
        await page.screenshot(path=str(path), full_page=False)
        return str(path)
    except Exception:
        return None


async def _fill_field(page, selector, value, field_name, results):
    """Try to fill a field. Returns True if successful."""
    try:
        el = await page.query_selector(selector)
        if el and await el.is_visible():
            results["fields_found"].append(field_name)
            await el.fill(value)
            results["fields_filled"].append(field_name)
            return True
    except Exception as e:
        results["errors"].append(f"{field_name}: {str(e)[:60]}")
    return False


async def _fill_by_label_scan(page, results):
    """Generic: scan all visible inputs, match by name/placeholder/label/aria."""
    inputs = await page.query_selector_all(
        "input[type='text'], input[type='email'], input[type='tel'], "
        "input[type='url'], input:not([type])"
    )
    for inp in inputs:
        try:
            if not await inp.is_visible():
                continue
            name = (await inp.get_attribute("name") or "").lower()
            ph = (await inp.get_attribute("placeholder") or "").lower()
            aria = (await inp.get_attribute("aria-label") or "").lower()
            inp_id = (await inp.get_attribute("id") or "").lower()

            # Try to get label text
            label_text = ""
            if inp_id:
                label = await page.query_selector(f"label[for='{inp_id}']")
                if label:
                    label_text = (await label.inner_text()).lower()

            ident = f"{name} {ph} {aria} {inp_id} {label_text}"

            filled = False
            if any(k in ident for k in ["first_name", "first name", "given", "fname", "first"]) and "last" not in ident:
                filled = True
                results["fields_found"].append("first_name")
                await inp.fill(PROFILE["first_name"])
                results["fields_filled"].append("first_name")
            elif any(k in ident for k in ["last_name", "last name", "family", "lname", "surname", "last"]):
                filled = True
                results["fields_found"].append("last_name")
                await inp.fill(PROFILE["last_name"])
                results["fields_filled"].append("last_name")
            elif any(k in ident for k in ["full name", "your name", "candidate name"]) or (ident.strip().startswith("name") and "first" not in ident and "last" not in ident):
                filled = True
                results["fields_found"].append("full_name")
                await inp.fill(PROFILE["full_name"])
                results["fields_filled"].append("full_name")
            elif "email" in ident and "notify" not in ident:
                filled = True
                results["fields_found"].append("email")
                await inp.fill(PROFILE["email"])
                results["fields_filled"].append("email")
            elif any(k in ident for k in ["phone", "tel", "mobile", "number"]) and "job" not in ident:
                filled = True
                results["fields_found"].append("phone")
                await inp.fill(PROFILE["phone"])
                results["fields_filled"].append("phone")
            elif "linkedin" in ident:
                filled = True
                results["fields_found"].append("linkedin")
                await inp.fill(PROFILE["linkedin"])
                results["fields_filled"].append("linkedin")
            elif any(k in ident for k in ["github", "portfolio", "website", "personal"]):
                filled = True
                results["fields_found"].append("url_field")
                await inp.fill(PROFILE["github"])
                results["fields_filled"].append("url_field")
            elif not filled:
                results["fields_found"].append(f"unknown:{name or ph or inp_id or '?'}")
        except Exception:
            pass


async def _check_captcha(page):
    captcha = await page.query_selector(
        "iframe[src*='recaptcha'], iframe[src*='hcaptcha'], "
        ".g-recaptcha, .h-captcha, [data-sitekey]"
    )
    return captcha is not None


async def _check_file_upload(page, results):
    """Find and optionally test file upload."""
    file_input = await page.query_selector("input[type='file']")
    if file_input:
        results["fields_found"].append("file_upload")
        if RESUME_PATH:
            try:
                await file_input.set_input_files(RESUME_PATH)
                results["fields_filled"].append("file_upload")
                _log("Resume uploaded successfully")
            except Exception as e:
                results["errors"].append(f"file_upload: {str(e)[:60]}")
        return True
    return False


async def _find_submit_button(page, results):
    for sel in [
        "button[type='submit']", "input[type='submit']",
        "button:has-text('Submit Application')", "button:has-text('Submit')",
        "button:has-text('Apply')", "button:has-text('Send Application')",
    ]:
        btn = await page.query_selector(sel)
        if btn and await btn.is_visible():
            results["fields_found"].append("submit_button")
            return True
    return False


# ── ATS-specific navigation ──────────────────────────────────────

async def navigate_greenhouse(page, board_url):
    """Greenhouse: board → click job → find embed apply form."""
    _log("Loading Greenhouse board...")
    await page.goto(board_url, wait_until="networkidle", timeout=25000)
    await page.wait_for_timeout(2000)

    # Find first job link
    job_link = await page.query_selector("a[href*='/jobs/']")
    if not job_link:
        # Try alternative selector
        job_link = await page.query_selector(".opening a, .job-post a, a[data-mapped='true']")
    if not job_link:
        _log("No job links found on board")
        return None

    href = await job_link.get_attribute("href")
    job_title = (await job_link.inner_text()).strip()[:50]
    _log(f"Found job: {job_title}")

    full_url = href if href.startswith("http") else f"https://boards.greenhouse.io{href}"
    await page.goto(full_url, wait_until="networkidle", timeout=25000)
    await page.wait_for_timeout(2000)

    # On job detail page — Greenhouse embeds the application form directly
    # OR has an "Apply for this job" link that goes to the embed form
    # Check for embedded form first
    form = await page.query_selector("#application, form[action*='applications'], #app_submit")
    if form:
        _log("Found embedded application form")
        return "form_found"

    # Look for Apply link/button
    for sel in ["a#apply_button", "a:has-text('Apply for this job')",
                "a:has-text('Apply Now')", "a:has-text('Apply')",
                "button:has-text('Apply')"]:
        btn = await page.query_selector(sel)
        if btn:
            href = await btn.get_attribute("href")
            if href and "job_app" in href:
                embed_url = href if href.startswith("http") else f"https://boards.greenhouse.io{href}"
                _log(f"Navigating to application form: {embed_url[:60]}...")
                await page.goto(embed_url, wait_until="networkidle", timeout=25000)
                await page.wait_for_timeout(2000)
                return "form_found"
            else:
                await btn.click()
                await page.wait_for_timeout(3000)
                return "form_found"

    _log("No apply button found")
    return None


async def navigate_ashby(page, board_url):
    """Ashby: board → click job → click Apply."""
    _log("Loading Ashby board...")
    await page.goto(board_url, wait_until="networkidle", timeout=25000)
    await page.wait_for_timeout(2000)

    # Ashby boards are React — jobs are links
    job_link = await page.query_selector("a[href*='/jobs/']")
    if not job_link:
        job_link = await page.query_selector("a[href*='ashbyhq.com']")
    if not job_link:
        _log("No job links found")
        return None

    job_title = (await job_link.inner_text()).strip()[:50]
    _log(f"Found job: {job_title}")
    await job_link.click()
    await page.wait_for_timeout(3000)

    # Look for Apply button
    for sel in ["button:has-text('Apply')", "a:has-text('Apply')",
                "button:has-text('Apply for this job')"]:
        btn = await page.query_selector(sel)
        if btn and await btn.is_visible():
            _log("Clicking Apply button...")
            await btn.click()
            await page.wait_for_timeout(3000)
            return "form_found"

    # Some Ashby pages show form directly
    form = await page.query_selector("form")
    if form:
        return "form_found"

    _log("No apply button found")
    return None


async def navigate_lever(page, board_url):
    """Lever: board → click job → click Apply."""
    _log("Loading Lever board...")
    await page.goto(board_url, wait_until="networkidle", timeout=25000)
    await page.wait_for_timeout(2000)

    # Lever lists jobs as .posting elements
    job_link = await page.query_selector(".posting-title a, a.posting-btn-submit, a[href*='/jobs/']")
    if not job_link:
        job_link = await page.query_selector("a[href*='lever.co/']")
    if not job_link:
        _log("No job links found")
        return None

    href = await job_link.get_attribute("href")
    job_title = (await job_link.inner_text()).strip()[:50]
    _log(f"Found job: {job_title}")

    full_url = href if href.startswith("http") else f"https://jobs.lever.co{href}"
    await page.goto(full_url, wait_until="networkidle", timeout=25000)
    await page.wait_for_timeout(2000)

    # Apply button
    for sel in ["a.postings-btn-submit", "a:has-text('Apply for this job')",
                "a:has-text('Apply')", "button:has-text('Apply')"]:
        btn = await page.query_selector(sel)
        if btn and await btn.is_visible():
            href = await btn.get_attribute("href")
            if href and "/apply" in href:
                full_url = href if href.startswith("http") else f"https://jobs.lever.co{href}"
                _log(f"Navigating to apply page...")
                await page.goto(full_url, wait_until="networkidle", timeout=25000)
            else:
                _log("Clicking Apply...")
                await btn.click()
            await page.wait_for_timeout(3000)
            return "form_found"

    _log("No apply button found")
    return None


async def navigate_workable(page, board_url):
    """Workable: board → click job → click Apply."""
    _log("Loading Workable board...")
    await page.goto(board_url, wait_until="networkidle", timeout=25000)
    await page.wait_for_timeout(3000)

    # Workable uses React — find job links
    job_link = await page.query_selector("a[href*='/j/'], li[data-ui='job'] a, a[data-ui]")
    if not job_link:
        # Try any link that looks like a job
        links = await page.query_selector_all("a[href]")
        for link in links:
            href = await link.get_attribute("href") or ""
            text = await link.inner_text()
            if "/j/" in href or (len(text.strip()) > 5 and text.strip()[0].isupper()):
                job_link = link
                break

    if not job_link:
        _log("No job links found")
        return None

    job_title = (await job_link.inner_text()).strip()[:50]
    _log(f"Found job: {job_title}")
    await job_link.click()
    await page.wait_for_timeout(3000)

    # Apply button
    for sel in ["button:has-text('Apply')", "a:has-text('Apply')",
                "button[data-ui='apply-button']"]:
        btn = await page.query_selector(sel)
        if btn and await btn.is_visible():
            _log("Clicking Apply...")
            await btn.click()
            await page.wait_for_timeout(3000)
            return "form_found"

    _log("No apply button found")
    return None


async def navigate_smartrecruiters(page, board_url):
    """SmartRecruiters: board → click job → Apply."""
    _log("Loading SmartRecruiters board...")
    await page.goto(board_url, wait_until="networkidle", timeout=25000)
    await page.wait_for_timeout(3000)

    job_link = await page.query_selector("a[href*='/detail/'], a.link--block, a.job-link")
    if not job_link:
        links = await page.query_selector_all("a[href]")
        for link in links:
            href = await link.get_attribute("href") or ""
            if "/detail/" in href or "/job/" in href:
                job_link = link
                break

    if not job_link:
        _log("No job links found")
        return None

    href = await job_link.get_attribute("href")
    job_title = (await job_link.inner_text()).strip()[:50]
    _log(f"Found job: {job_title}")

    full_url = href if href.startswith("http") else f"https://jobs.smartrecruiters.com{href}"
    await page.goto(full_url, wait_until="networkidle", timeout=25000)
    await page.wait_for_timeout(2000)

    # Apply button — SmartRecruiters often redirects to external apply page
    for sel in ["a:has-text('Apply')", "button:has-text('Apply')",
                "a.apply-btn", "a[data-test='apply-button']"]:
        btn = await page.query_selector(sel)
        if btn and await btn.is_visible():
            href = await btn.get_attribute("href")
            if href and href.startswith("http"):
                _log(f"Apply redirects to: {href[:60]}...")
                await page.goto(href, wait_until="networkidle", timeout=25000)
            else:
                _log("Clicking Apply...")
                await btn.click()
            await page.wait_for_timeout(3000)
            return "form_found"

    _log("No apply button found")
    return None


NAVIGATORS = {
    "greenhouse": navigate_greenhouse,
    "ashby": navigate_ashby,
    "lever": navigate_lever,
    "workable": navigate_workable,
    "smartrecruiters": navigate_smartrecruiters,
}


async def test_ats(page, board):
    """Full test: navigate to form → fill fields → check captcha → report."""
    name = board["name"]
    ats = board["ats"]
    url = board["url"]
    results = {
        "fields_found": [], "fields_filled": [], "errors": [],
        "has_apply_form": False, "has_captcha": False,
        "navigation": "pending",
    }

    # Step 1: Navigate to application form
    navigator = NAVIGATORS.get(ats)
    if not navigator:
        results["errors"].append(f"No navigator for ATS: {ats}")
        return results

    nav_result = await navigator(page, url)
    await _screenshot(page, f"{ats}_01_after_nav_{name.replace(' ', '_')}")

    if not nav_result:
        results["navigation"] = "failed"
        _log("Navigation failed — could not reach application form")
        return results

    results["navigation"] = "success"

    # Step 2: Check if we have a form
    form = await page.query_selector("form")
    if form:
        results["has_apply_form"] = True
        _log("Application form detected")

    # Step 3: Try ATS-specific selectors first (Greenhouse)
    if ats == "greenhouse":
        for sel, val, fname in [
            ("#first_name", PROFILE["first_name"], "first_name"),
            ("#last_name", PROFILE["last_name"], "last_name"),
            ("#email", PROFILE["email"], "email"),
            ("#phone", PROFILE["phone"], "phone"),
            ("input[name='job_application[first_name]']", PROFILE["first_name"], "first_name"),
            ("input[name='job_application[last_name]']", PROFILE["last_name"], "last_name"),
            ("input[name='job_application[email]']", PROFILE["email"], "email"),
            ("input[name='job_application[phone]']", PROFILE["phone"], "phone"),
        ]:
            if fname not in results["fields_filled"]:
                await _fill_field(page, sel, val, fname, results)

    # Step 4: Generic label-based scan (works for all ATS)
    await _fill_by_label_scan(page, results)

    # Step 5: File upload
    await _check_file_upload(page, results)

    # Step 6: Check CAPTCHA
    results["has_captcha"] = await _check_captcha(page)
    if results["has_captcha"]:
        results["errors"].append("CAPTCHA_DETECTED")
        _log("CAPTCHA detected — would block submission")

    # Step 7: Check for submit button
    await _find_submit_button(page, results)

    # Step 8: Screenshot of filled form
    await _screenshot(page, f"{ats}_02_filled_{name.replace(' ', '_')}")

    # Page HTML analysis — what did we actually get?
    page_html = await page.content()
    results["page_has_form"] = "<form" in page_html.lower()
    results["page_has_input"] = 'type="text"' in page_html.lower() or 'type="email"' in page_html.lower()
    results["page_has_file"] = 'type="file"' in page_html.lower()

    return results


async def run_tests():
    print("=" * 70)
    print("  CAREER PAGE AUTO-APPLY TEST v2 — Full Navigation")
    print("=" * 70)

    all_results = {}

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"],
        )
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            locale="en-US",
            java_script_enabled=True,
        )

        for board in TEST_BOARDS:
            name = board["name"]
            ats = board["ats"]
            url = board["url"]

            print(f"\n{'─' * 60}")
            print(f"  Testing: {name}")
            print(f"  ATS: {ats} | URL: {url}")
            print(f"{'─' * 60}")

            page = await context.new_page()
            start = time.time()

            try:
                results = await test_ats(page, board)
            except Exception as e:
                results = {
                    "fields_found": [], "fields_filled": [], "errors": [str(e)[:120]],
                    "has_apply_form": False, "has_captcha": False, "navigation": "exception",
                }
            finally:
                elapsed = time.time() - start
                results["elapsed_sec"] = round(elapsed, 1)
                results["final_url"] = page.url
                await _screenshot(page, f"{ats}_final_{name.replace(' ', '_')}")
                await page.close()

            all_results[name] = results

            # Print results
            print(f"  Time: {elapsed:.1f}s")
            print(f"  Navigation: {results['navigation']}")
            print(f"  Final URL: {results['final_url']}")
            print(f"  Has form: {results.get('has_apply_form', False)}")
            print(f"  Has CAPTCHA: {results.get('has_captcha', False)}")
            print(f"  Fields found ({len(results['fields_found'])}): {results['fields_found']}")
            print(f"  Fields filled ({len(results['fields_filled'])}): {results['fields_filled']}")
            if results["errors"]:
                print(f"  Errors: {results['errors']}")

            # HTML analysis
            if results.get("page_has_form"):
                print(f"  Page HTML: has <form>, inputs={results.get('page_has_input')}, file={results.get('page_has_file')}")

            # Status assessment
            filled = len(results["fields_filled"])
            has_captcha = results.get("has_captcha", False)
            nav_ok = results["navigation"] == "success"

            if filled >= 3 and not has_captcha:
                status = "SUCCESS — Can auto-apply"
            elif filled >= 3 and has_captcha:
                status = "PARTIAL — Form filled but CAPTCHA blocks submit"
            elif filled >= 1:
                status = "PARTIAL — Some fields filled"
            elif nav_ok and results.get("has_apply_form"):
                status = "FORM FOUND — Fields not matched"
            elif nav_ok:
                status = "NAV OK — No standard form detected"
            else:
                status = "FAILED — Could not navigate to form"

            print(f"  >>> STATUS: {status}")
            results["status"] = status

        await browser.close()

    # Summary
    print(f"\n\n{'=' * 70}")
    print("  SUMMARY — Career Auto-Apply Test Results")
    print(f"{'=' * 70}\n")

    success = partial = failed = 0
    for name, r in all_results.items():
        s = r.get("status", "?")
        filled = len(r.get("fields_filled", []))
        found = len(r.get("fields_found", []))
        if "SUCCESS" in s:
            success += 1; icon = "OK"
        elif "PARTIAL" in s:
            partial += 1; icon = "~~"
        else:
            failed += 1; icon = "XX"
        print(f"  [{icon}] {name:<35} | Filled: {filled}/{found} | {s}")

    total = len(all_results)
    print(f"\n  Total: {total} | Success: {success} | Partial: {partial} | Failed: {failed}")
    if total:
        print(f"  Auto-apply rate: {success/total*100:.0f}% | Usable rate: {(success+partial)/total*100:.0f}%")
    print(f"{'=' * 70}")

    # Save
    out = SCREENSHOTS_DIR / "test_results_v2.json"
    with open(out, "w") as f:
        json.dump(all_results, f, indent=2, default=str)
    print(f"\n  Results: {out}")
    print(f"  Screenshots: {SCREENSHOTS_DIR}/")


if __name__ == "__main__":
    asyncio.run(run_tests())
