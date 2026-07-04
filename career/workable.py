"""Workable ATS form handler."""

import logging

logger = logging.getLogger(__name__)


async def apply_workable(page, url: str, profile: dict, resume_path: str | None) -> dict:
    """
    Fill Workable application form.
    Workable jobs: apply.workable.com/{company}/j/{job_id}
    """
    result = {"status": "failed", "method": "workable", "fields_filled": 0, "error": ""}

    try:
        await page.goto(url, wait_until="networkidle", timeout=25000)
        await page.wait_for_timeout(2000)

        # Click the Apply button if we're on the job description page
        for sel in [
            "button[data-ui='overview-apply-btn']",
            "a[data-ui='overview-apply-btn']",
            "button:has-text('Apply for this job')",
            "button:has-text('Apply now')",
            "a:has-text('Apply for this job')",
            "a:has-text('Apply now')",
            "button:has-text('Apply')",
        ]:
            btn = await page.query_selector(sel)
            if btn and await btn.is_visible():
                await btn.click()
                await page.wait_for_timeout(3000)
                break

        # Fill form fields — Workable uses data-ui attributes and name attributes
        filled = 0

        # Direct selectors for known Workable field names
        workable_fields = [
            ("input[data-ui='firstname'], input[name='firstname']", profile.get("first_name", "")),
            ("input[data-ui='lastname'], input[name='lastname']", profile.get("last_name", "")),
            ("input[data-ui='email'], input[name='email']", profile.get("email", "")),
            ("input[data-ui='phone'], input[name='phone']", profile.get("phone", "")),
        ]

        for selector, value in workable_fields:
            if not value:
                continue
            try:
                el = await page.query_selector(selector)
                if el and await el.is_visible():
                    await el.fill(value)
                    filled += 1
            except Exception as e:
                logger.debug("  Workable field %s fill error: %s", selector, e)

        # Fallback: fill by placeholder / aria-label / name patterns
        if filled < 3:
            inputs = await page.query_selector_all(
                "input[type='text'], input[type='email'], input[type='tel'], "
                "input[type='url'], input:not([type]), textarea"
            )
            for inp in inputs:
                try:
                    if not await inp.is_visible():
                        continue

                    inp_type = (await inp.get_attribute("type") or "text").lower()
                    if inp_type in ("hidden", "submit", "button", "checkbox", "radio", "file"):
                        continue

                    name = (await inp.get_attribute("name") or "").lower()
                    ph = (await inp.get_attribute("placeholder") or "").lower()
                    aria = (await inp.get_attribute("aria-label") or "").lower()
                    data_ui = (await inp.get_attribute("data-ui") or "").lower()
                    inp_id = (await inp.get_attribute("id") or "").lower()

                    ident = f"{name} {ph} {aria} {data_ui} {inp_id}"

                    value = None
                    if any(k in ident for k in ["firstname", "first_name", "first name"]) and "last" not in ident:
                        value = profile.get("first_name", "")
                    elif any(k in ident for k in ["lastname", "last_name", "last name", "surname"]):
                        value = profile.get("last_name", "")
                    elif any(k in ident for k in ["full name", "your name", "candidate name"]):
                        value = profile.get("full_name", "")
                    elif "email" in ident and "notify" not in ident:
                        value = profile.get("email", "")
                    elif any(k in ident for k in ["phone", "tel", "mobile"]):
                        value = profile.get("phone", "")
                    elif "linkedin" in ident:
                        value = profile.get("linkedin", "")
                    elif any(k in ident for k in ["github", "portfolio", "website"]):
                        value = profile.get("github", "") or profile.get("portfolio", "")
                    elif "location" in ident or "city" in ident or "address" in ident:
                        value = profile.get("location", "")
                    elif any(k in ident for k in ["cover", "letter", "summary"]):
                        tag = await inp.evaluate("el => el.tagName.toLowerCase()")
                        if tag == "textarea":
                            value = profile.get("cover_letter", "")

                    if value:
                        await inp.fill(value)
                        filled += 1

                except Exception as e:
                    logger.debug("  Workable fallback field fill error: %s", e)

        # Resume upload
        if resume_path:
            try:
                file_input = await page.query_selector(
                    "input[type='file'][data-ui='resume'], input[type='file'][name*='resume'], "
                    "input[type='file']"
                )
                if file_input:
                    await file_input.set_input_files(resume_path)
                    filled += 1
                    logger.debug("  Workable: resume uploaded")
            except Exception as e:
                logger.debug("  Workable file upload failed: %s", e)

        result["fields_filled"] = filled

        # CAPTCHA check
        captcha = await page.query_selector(
            "iframe[src*='recaptcha'], iframe[src*='hcaptcha'], .g-recaptcha, .h-captcha, [data-sitekey]"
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
            "button[data-ui='submit'], button[type='submit'], "
            "input[type='submit'], button:has-text('Submit'), "
            "button:has-text('Submit Application')"
        )
        if submit and await submit.is_visible():
            await submit.click()
            await page.wait_for_timeout(5000)

            page_text = (await page.content()).lower()
            if any(kw in page_text for kw in [
                "thank you", "application received", "successfully submitted",
                "application has been", "we received your",
            ]):
                result["status"] = "applied"
                logger.info("  Workable: application submitted successfully")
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
        logger.debug("  Workable apply failed: %s", e)

    return result
