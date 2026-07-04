"""Greenhouse ATS form handler."""

import logging

logger = logging.getLogger(__name__)


async def apply_greenhouse(page, url: str, profile: dict, resume_path: str | None) -> dict:
    """
    Fill Greenhouse application form.
    Greenhouse boards use: boards.greenhouse.io/{company}/jobs/{id}
    Embed forms use: boards.greenhouse.io/embed/job_app?for={company}&token={id}
    """
    result = {"status": "failed", "method": "greenhouse", "fields_filled": 0, "error": ""}

    try:
        await page.goto(url, wait_until="networkidle", timeout=25000)
        await page.wait_for_timeout(2000)

        # If on a job listing page, find the apply button/link
        form = await page.query_selector(
            "#application_form, form#application, #s2-application, "
            "form[action*='applications'], form[action*='candidates']"
        )

        if not form:
            # Look for apply link that leads to embed form
            for sel in [
                "a#apply_button", "a:has-text('Apply for this job')",
                "a:has-text('Apply Now')", "a:has-text('Apply')",
                "button:has-text('Apply')",
            ]:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    href = await btn.get_attribute("href")
                    if href and ("job_app" in href or "application" in href):
                        embed_url = href if href.startswith("http") else f"https://boards.greenhouse.io{href}"
                        await page.goto(embed_url, wait_until="networkidle", timeout=25000)
                        await page.wait_for_timeout(2000)
                    else:
                        await btn.click()
                        await page.wait_for_timeout(3000)
                    break

        # Fill form fields — Greenhouse uses consistent IDs
        filled = 0
        field_selectors = [
            ("#first_name", profile.get("first_name", "")),
            ("input[name='job_application[first_name]']", profile.get("first_name", "")),
            ("#last_name", profile.get("last_name", "")),
            ("input[name='job_application[last_name]']", profile.get("last_name", "")),
            ("#email", profile.get("email", "")),
            ("input[name='job_application[email]']", profile.get("email", "")),
            ("#phone", profile.get("phone", "")),
            ("input[name='job_application[phone]']", profile.get("phone", "")),
        ]

        for selector, value in field_selectors:
            if not value:
                continue
            try:
                el = await page.query_selector(selector)
                if el and await el.is_visible():
                    await el.fill(value)
                    filled += 1
            except Exception as e:
                logger.debug("  Greenhouse field %s fill error: %s", selector, e)

        # LinkedIn / GitHub / Portfolio URL fields
        for selector, value in [
            ("input[name*='linkedin'], input[id*='linkedin']", profile.get("linkedin", "")),
            ("input[name*='github'], input[id*='github']", profile.get("github", "")),
            ("input[name*='website'], input[name*='portfolio']", profile.get("portfolio", "")),
        ]:
            if not value:
                continue
            try:
                el = await page.query_selector(selector)
                if el and await el.is_visible():
                    await el.fill(value)
                    filled += 1
            except Exception as e:
                logger.debug("  Greenhouse link field %s fill error: %s", selector, e)

        # Resume upload
        if resume_path:
            try:
                file_input = await page.query_selector("input[type='file']")
                if file_input:
                    await file_input.set_input_files(resume_path)
                    filled += 1
                    logger.debug("  Greenhouse: resume uploaded")
            except Exception as e:
                logger.debug("  Greenhouse file upload failed: %s", e)

        result["fields_filled"] = filled

        # Check for CAPTCHA
        captcha = await page.query_selector(
            "iframe[src*='recaptcha'], iframe[src*='hcaptcha'], .g-recaptcha, .h-captcha"
        )
        if captcha:
            result["status"] = "captcha_blocked"
            result["error"] = "CAPTCHA detected"
            return result

        if filled < 3:
            result["status"] = "form_incomplete"
            result["error"] = f"Only filled {filled} fields"
            return result

        # Submit
        submit = await page.query_selector(
            "input[type='submit'], button[type='submit'], "
            "button:has-text('Submit Application'), button:has-text('Submit')"
        )
        if submit and await submit.is_visible():
            await submit.click()
            await page.wait_for_timeout(5000)

            # Check for success indicators
            page_text = (await page.content()).lower()
            if any(kw in page_text for kw in [
                "thank you", "application received", "successfully submitted",
                "application has been", "we received your",
            ]):
                result["status"] = "applied"
                logger.info("  Greenhouse: application submitted successfully")
            elif any(kw in page_text for kw in [
                "please fix", "field is required", "invalid email",
                "please enter", "form has errors",
            ]):
                result["status"] = "submit_error"
                result["error"] = "Form validation error after submit"
            else:
                result["status"] = "submitted_unconfirmed"
        else:
            result["status"] = "no_submit_button"
            result["error"] = "Could not find submit button"

    except Exception as e:
        result["error"] = str(e)[:150]
        logger.debug("  Greenhouse apply failed: %s", e)

    return result
