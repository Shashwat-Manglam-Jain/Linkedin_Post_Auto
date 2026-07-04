"""Lever ATS form handler."""

import logging

logger = logging.getLogger(__name__)


async def apply_lever(page, url: str, profile: dict, resume_path: str | None) -> dict:
    """
    Fill Lever application form.
    Lever jobs: jobs.lever.co/{company}/{job_id}
    Apply page: jobs.lever.co/{company}/{job_id}/apply
    """
    result = {"status": "failed", "method": "lever", "fields_filled": 0, "error": ""}

    try:
        # Navigate directly to apply page if possible
        apply_url = url.rstrip("/")
        if "/apply" not in apply_url:
            apply_url = f"{apply_url}/apply"

        await page.goto(apply_url, wait_until="networkidle", timeout=25000)
        await page.wait_for_timeout(2000)

        # Check if we landed on the apply form
        page_text = await page.content()
        if "couldn't find anything" in page_text.lower() or "404" in page_text:
            # Try original URL and click Apply
            await page.goto(url, wait_until="networkidle", timeout=25000)
            await page.wait_for_timeout(2000)
            for sel in [
                "a.postings-btn-submit", "a:has-text('Apply for this job')",
                "a:has-text('Apply')", "button:has-text('Apply')",
            ]:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    href = await btn.get_attribute("href")
                    if href and "/apply" in href:
                        full = href if href.startswith("http") else f"https://jobs.lever.co{href}"
                        await page.goto(full, wait_until="networkidle", timeout=25000)
                    else:
                        await btn.click()
                    await page.wait_for_timeout(3000)
                    break

        # Fill Lever form fields
        filled = 0

        # Lever uses name attributes
        lever_fields = [
            ("input[name='name']", profile.get("full_name", "")),
            ("input[name='email']", profile.get("email", "")),
            ("input[name='phone']", profile.get("phone", "")),
            ("input[name='org']", profile.get("current_company", "")),
            ("input[name='urls[LinkedIn]']", profile.get("linkedin", "")),
            ("input[name='urls[GitHub]']", profile.get("github", "")),
            ("input[name='urls[Portfolio]']", profile.get("portfolio", "")),
        ]

        for selector, value in lever_fields:
            if not value:
                continue
            try:
                el = await page.query_selector(selector)
                if el and await el.is_visible():
                    await el.fill(value)
                    filled += 1
            except Exception as e:
                logger.debug("  Lever field %s fill error: %s", selector, e)

        # Fallback: fill by placeholder text
        if filled < 3:
            placeholder_map = {
                "full name": profile.get("full_name", ""),
                "email": profile.get("email", ""),
                "phone": profile.get("phone", ""),
                "linkedin": profile.get("linkedin", ""),
            }
            inputs = await page.query_selector_all("input[type='text'], input[type='email'], input[type='tel'], input[type='url']")
            for inp in inputs:
                try:
                    if not await inp.is_visible():
                        continue
                    ph = (await inp.get_attribute("placeholder") or "").lower()
                    for key, val in placeholder_map.items():
                        if key in ph and val:
                            await inp.fill(val)
                            filled += 1
                            break
                except Exception as e:
                    logger.debug("  Lever placeholder fill error: %s", e)

        # Resume upload
        if resume_path:
            try:
                file_input = await page.query_selector("input[type='file'], input[name='resume']")
                if file_input:
                    await file_input.set_input_files(resume_path)
                    filled += 1
                    logger.debug("  Lever: resume uploaded")
            except Exception as e:
                logger.debug("  Lever file upload failed: %s", e)

        result["fields_filled"] = filled

        # CAPTCHA check
        captcha = await page.query_selector("iframe[src*='recaptcha'], .g-recaptcha")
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
            "button[type='submit'], button:has-text('Submit application'), "
            "button:has-text('Submit'), input[type='submit']"
        )
        if submit and await submit.is_visible():
            await submit.click()
            await page.wait_for_timeout(5000)

            page_text = (await page.content()).lower()
            if any(kw in page_text for kw in [
                "thank you", "application received", "successfully",
                "we received", "application has been",
            ]):
                result["status"] = "applied"
                logger.info("  Lever: application submitted successfully")
            else:
                result["status"] = "submitted_unconfirmed"
        else:
            result["status"] = "no_submit_button"
            result["error"] = "Could not find submit button"

    except Exception as e:
        result["error"] = str(e)[:150]
        logger.debug("  Lever apply failed: %s", e)

    return result
