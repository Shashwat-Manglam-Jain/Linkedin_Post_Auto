"""SmartRecruiters ATS form handler."""

import logging

logger = logging.getLogger(__name__)


async def apply_smartrecruiters(page, url: str, profile: dict, resume_path: str | None) -> dict:
    """
    Fill SmartRecruiters application form.
    SmartRecruiters jobs: jobs.smartrecruiters.com/{company}/{job_id}
    Note: SmartRecruiters may redirect to an external apply page.
    """
    result = {"status": "failed", "method": "smartrecruiters", "fields_filled": 0, "error": ""}

    try:
        await page.goto(url, wait_until="networkidle", timeout=25000)
        await page.wait_for_timeout(2000)

        # Click the Apply button if we're on the job listing page
        for sel in [
            "a.js-apply-button", "button.js-apply-button",
            "a:has-text('Apply Now')", "a:has-text('Apply on company site')",
            "a:has-text('Apply')", "button:has-text('Apply Now')",
            "button:has-text('Apply')",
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

        # SmartRecruiters may redirect externally — check if we left the domain
        current_url = page.url
        if "smartrecruiters" not in current_url:
            logger.debug("  SmartRecruiters: redirected to external page %s", current_url)

        # Fill form fields — scan inputs by name, placeholder, and aria-label
        filled = 0

        # Try SmartRecruiters-specific selectors first
        sr_fields = [
            ("input[name='firstName'], input[name='first_name']", profile.get("first_name", "")),
            ("input[name='lastName'], input[name='last_name']", profile.get("last_name", "")),
            ("input[name='email'], input[name='emailAddress']", profile.get("email", "")),
            ("input[name='phoneNumber'], input[name='phone']", profile.get("phone", "")),
            ("input[name='location'], input[name='city']", profile.get("location", "")),
        ]

        for selector, value in sr_fields:
            if not value:
                continue
            try:
                el = await page.query_selector(selector)
                if el and await el.is_visible():
                    await el.fill(value)
                    filled += 1
            except Exception as e:
                logger.debug("  SmartRecruiters field %s fill error: %s", selector, e)

        # Fallback: scan all visible inputs by placeholder / aria-label / name patterns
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

                    tag = await inp.evaluate("el => el.tagName.toLowerCase()")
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
                    if any(k in ident for k in ["first name", "first_name", "firstname", "given", "fname"]) and "last" not in ident:
                        value = profile.get("first_name", "")
                    elif any(k in ident for k in ["last name", "last_name", "lastname", "family", "lname", "surname"]):
                        value = profile.get("last_name", "")
                    elif any(k in ident for k in ["full name", "your name", "candidate name"]):
                        value = profile.get("full_name", "")
                    elif "email" in ident and "notify" not in ident and "alert" not in ident:
                        value = profile.get("email", "")
                    elif any(k in ident for k in ["phone", "tel", "mobile"]) and "job" not in ident:
                        value = profile.get("phone", "")
                    elif "linkedin" in ident:
                        value = profile.get("linkedin", "")
                    elif any(k in ident for k in ["github", "portfolio", "website", "personal url"]):
                        value = profile.get("github", "") or profile.get("portfolio", "")
                    elif "location" in ident or "city" in ident or "address" in ident:
                        value = profile.get("location", "")
                    elif "current company" in ident or "current employer" in ident:
                        value = profile.get("current_company", "")
                    elif tag == "textarea" and any(k in ident for k in ["cover", "letter", "message", "about"]):
                        value = profile.get("cover_letter", "")

                    if value:
                        await inp.fill(value)
                        filled += 1

                except Exception as e:
                    logger.debug("  SmartRecruiters fallback field fill error: %s", e)

        # Resume upload
        if resume_path:
            try:
                file_input = await page.query_selector(
                    "input[type='file'][name*='resume'], input[type='file'][name*='cv'], "
                    "input[type='file']"
                )
                if file_input:
                    await file_input.set_input_files(resume_path)
                    filled += 1
                    logger.debug("  SmartRecruiters: resume uploaded")
            except Exception as e:
                logger.debug("  SmartRecruiters file upload failed: %s", e)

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
        submit = None
        for sel in [
            "button[type='submit']", "input[type='submit']",
            "button:has-text('Submit Application')",
            "button:has-text('Submit application')",
            "button:has-text('Submit')",
            "button:has-text('Apply')",
            "button:has-text('Send')",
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
                "application has been", "we received your",
            ]):
                result["status"] = "applied"
                logger.info("  SmartRecruiters: application submitted successfully")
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
        logger.debug("  SmartRecruiters apply failed: %s", e)

    return result
