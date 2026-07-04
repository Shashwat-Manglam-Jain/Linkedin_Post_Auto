"""Ashby ATS form handler."""

import logging

logger = logging.getLogger(__name__)


async def apply_ashby(page, url: str, profile: dict, resume_path: str | None) -> dict:
    """
    Fill Ashby application form.
    Ashby jobs: jobs.ashbyhq.com/{company}/{job_id}
    Ashby uses React — forms are rendered dynamically, so we scan by
    label text, placeholder, and aria attributes rather than fixed IDs.
    """
    result = {"status": "failed", "method": "ashby", "fields_filled": 0, "error": ""}

    try:
        await page.goto(url, wait_until="networkidle", timeout=25000)
        await page.wait_for_timeout(3000)  # extra wait for React hydration

        # Click Apply button if on the job description page
        for sel in [
            "button:has-text('Apply')",
            "a:has-text('Apply for this job')",
            "a:has-text('Apply now')",
            "a:has-text('Apply')",
            "button:has-text('Apply Now')",
        ]:
            btn = await page.query_selector(sel)
            if btn and await btn.is_visible():
                await btn.click()
                await page.wait_for_timeout(3000)
                break

        # Ashby renders form fields dynamically — scan all visible inputs
        filled = 0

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

                tag = await inp.evaluate("el => el.tagName.toLowerCase()")
                name = (await inp.get_attribute("name") or "").lower()
                ph = (await inp.get_attribute("placeholder") or "").lower()
                aria = (await inp.get_attribute("aria-label") or "").lower()
                inp_id = (await inp.get_attribute("id") or "").lower()

                # Ashby often wraps inputs in label elements — grab parent label
                label_text = ""
                if inp_id:
                    label = await page.query_selector(f"label[for='{inp_id}']")
                    if label:
                        label_text = (await label.inner_text()).lower()
                if not label_text:
                    try:
                        label_text = await inp.evaluate(
                            "el => { const l = el.closest('label'); return l ? l.innerText.toLowerCase() : ''; }"
                        )
                    except Exception:
                        pass

                ident = f"{name} {ph} {aria} {inp_id} {label_text}"

                value = None
                if any(k in ident for k in ["first name", "first_name", "given name", "fname"]) and "last" not in ident:
                    value = profile.get("first_name", "")
                elif any(k in ident for k in ["last name", "last_name", "family name", "lname", "surname"]):
                    value = profile.get("last_name", "")
                elif any(k in ident for k in ["full name", "your name", "candidate name"]):
                    value = profile.get("full_name", "")
                elif ident.strip() and any(k in ident for k in ["full name", "your name", "candidate name", "applicant name"]):
                    value = profile.get("full_name", "")
                elif "email" in ident and "notify" not in ident and "alert" not in ident:
                    value = profile.get("email", "")
                elif any(k in ident for k in ["phone", "tel", "mobile"]):
                    value = profile.get("phone", "")
                elif "linkedin" in ident:
                    value = profile.get("linkedin", "")
                elif any(k in ident for k in ["github", "portfolio", "website", "personal url"]):
                    value = profile.get("github", "") or profile.get("portfolio", "")
                elif "location" in ident or "city" in ident or "address" in ident:
                    value = profile.get("location", "")
                elif "current company" in ident or "current employer" in ident or "organization" in ident:
                    value = profile.get("current_company", "")
                elif tag == "textarea" and any(k in ident for k in ["cover", "letter", "message", "about", "additional"]):
                    value = profile.get("cover_letter", "")

                if value:
                    await inp.fill(value)
                    filled += 1

            except Exception as e:
                logger.debug("  Ashby field fill error: %s", e)

        # Resume upload — Ashby may use drag-drop zones, but the underlying file input still exists
        if resume_path:
            try:
                file_input = await page.query_selector("input[type='file']")
                if file_input:
                    await file_input.set_input_files(resume_path)
                    filled += 1
                    logger.debug("  Ashby: resume uploaded")
            except Exception as e:
                logger.debug("  Ashby file upload failed: %s", e)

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

        # Submit — Ashby submit buttons vary in text
        submit = None
        for sel in [
            "button[type='submit']", "input[type='submit']",
            "button:has-text('Submit Application')",
            "button:has-text('Submit application')",
            "button:has-text('Submit')",
            "button:has-text('Apply')",
        ]:
            s = await page.query_selector(sel)
            if s and await s.is_visible():
                submit = s
                break

        if submit:
            await submit.click()
            await page.wait_for_timeout(5000)

            page_text = (await page.content()).lower()
            if any(kw in page_text for kw in [
                "thank you", "application received", "successfully submitted",
                "application has been", "we received your", "thanks for applying",
            ]):
                result["status"] = "applied"
                logger.info("  Ashby: application submitted successfully")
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
        logger.debug("  Ashby apply failed: %s", e)

    return result
