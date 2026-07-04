"""Generic career page form handler — works on any site by detecting form fields."""

import logging

logger = logging.getLogger(__name__)


async def apply_generic(page, url: str, profile: dict, resume_path: str | None) -> dict:
    """
    Detect and fill application forms on unknown career pages.
    Scans for forms with file upload inputs, maps fields by label/name/placeholder.
    """
    result = {"status": "failed", "method": "generic", "fields_filled": 0, "error": ""}

    try:
        await page.goto(url, wait_until="networkidle", timeout=25000)
        await page.wait_for_timeout(2000)

        # Look for Apply button first
        for sel in [
            "a:has-text('Apply Now')", "a:has-text('Apply for this job')",
            "a:has-text('Apply')", "button:has-text('Apply Now')",
            "button:has-text('Apply for this')", "button:has-text('Apply')",
        ]:
            btn = await page.query_selector(sel)
            if btn and await btn.is_visible():
                href = await btn.get_attribute("href")
                if href and href.startswith("http"):
                    await page.goto(href, wait_until="networkidle", timeout=25000)
                else:
                    await btn.click()
                await page.wait_for_timeout(3000)
                break

        # Find application form — prefer form with file upload
        app_form = None
        forms = await page.query_selector_all("form")

        for form in forms:
            file_input = await form.query_selector("input[type='file']")
            if file_input:
                app_form = form
                break

        if not app_form and forms:
            for form in forms:
                inputs = await form.query_selector_all(
                    "input[type='text'], input[type='email'], input[type='tel']"
                )
                if len(inputs) >= 2:
                    app_form = form
                    break

        if not app_form:
            result["status"] = "no_form"
            result["error"] = "No application form detected"
            return result

        # Scan and fill all inputs in the form
        filled = 0
        inputs = await app_form.query_selector_all(
            "input[type='text'], input[type='email'], input[type='tel'], "
            "input[type='url'], input:not([type]), textarea"
        )

        for inp in inputs:
            try:
                if not await inp.is_visible():
                    continue

                tag = await inp.evaluate("el => el.tagName.toLowerCase()")
                inp_type = (await inp.get_attribute("type") or "text").lower()

                if inp_type in ("hidden", "submit", "button", "checkbox", "radio", "file"):
                    continue

                name = (await inp.get_attribute("name") or "").lower()
                ph = (await inp.get_attribute("placeholder") or "").lower()
                aria = (await inp.get_attribute("aria-label") or "").lower()
                inp_id = (await inp.get_attribute("id") or "").lower()

                label_text = ""
                if inp_id:
                    label = await page.query_selector(f"label[for='{inp_id}']")
                    if label:
                        label_text = (await label.inner_text()).lower()

                ident = f"{name} {ph} {aria} {inp_id} {label_text}"

                value = None
                if any(k in ident for k in ["first_name", "first name", "given", "fname"]) and "last" not in ident:
                    value = profile.get("first_name", "")
                elif any(k in ident for k in ["last_name", "last name", "family", "lname", "surname"]):
                    value = profile.get("last_name", "")
                elif any(k in ident for k in ["full name", "your name", "candidate name"]):
                    value = profile.get("full_name", "")
                elif ident.strip() and ident.strip().split()[0] == "name" and "first" not in ident and "last" not in ident and "company" not in ident:
                    value = profile.get("full_name", "")
                elif "email" in ident and "notify" not in ident and "alert" not in ident:
                    value = profile.get("email", "")
                elif any(k in ident for k in ["phone", "tel", "mobile"]) and "job" not in ident:
                    value = profile.get("phone", "")
                elif "linkedin" in ident:
                    value = profile.get("linkedin", "")
                elif any(k in ident for k in ["github", "portfolio", "website", "personal url"]):
                    value = profile.get("github", "") or profile.get("portfolio", "")
                elif "location" in ident or "city" in ident:
                    value = profile.get("location", "")
                elif tag == "textarea" and any(k in ident for k in ["cover", "letter", "message", "about"]):
                    value = profile.get("cover_letter", "")

                if value:
                    await inp.fill(value)
                    filled += 1

            except Exception as e:
                logger.debug("  Generic field fill error: %s", e)

        # Resume upload
        if resume_path:
            try:
                file_input = await app_form.query_selector("input[type='file']")
                if not file_input:
                    file_input = await page.query_selector("input[type='file']")
                if file_input:
                    await file_input.set_input_files(resume_path)
                    filled += 1
                    logger.debug("  Generic: resume uploaded")
            except Exception as e:
                logger.debug("  Generic file upload failed: %s", e)

        result["fields_filled"] = filled

        # CAPTCHA check
        captcha = await page.query_selector(
            "iframe[src*='recaptcha'], iframe[src*='hcaptcha'], .g-recaptcha, .h-captcha, [data-sitekey]"
        )
        if captcha:
            result["status"] = "captcha_blocked"
            result["error"] = "CAPTCHA detected"
            return result

        if filled < 2:
            result["status"] = "form_incomplete"
            result["error"] = f"Only filled {filled} fields"
            return result

        # Submit
        submit = None
        for sel in [
            "button[type='submit']", "input[type='submit']",
            "button:has-text('Submit Application')", "button:has-text('Submit')",
            "button:has-text('Apply')", "button:has-text('Send')",
        ]:
            s = await app_form.query_selector(sel)
            if not s:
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
                logger.info("  Generic: application submitted")
            else:
                result["status"] = "submitted_unconfirmed"
        else:
            result["status"] = "no_submit_button"
            result["error"] = "Could not find submit button"

    except Exception as e:
        result["error"] = str(e)[:150]
        logger.debug("  Generic apply failed: %s", e)

    return result
