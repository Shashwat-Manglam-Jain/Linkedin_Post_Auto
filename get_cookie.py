"""
Get a fresh LinkedIn li_at cookie using credentials from .env

Usage:
  python get_cookie.py

Reads LINKEDIN_EMAIL and LINKEDIN_PASSWORD from .env, logs in,
and prints the li_at cookie value. Copy-paste it into your
GitHub secret LINKEDIN_COOKIES.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from playwright.async_api import async_playwright

load_dotenv()

COOKIE_PATH = Path(__file__).parent / "data" / "linkedin_cookies.json"


async def get_cookie():
    email = os.getenv("LINKEDIN_EMAIL", "")
    password = os.getenv("LINKEDIN_PASSWORD", "")

    if not email or not password:
        print("ERROR: Set LINKEDIN_EMAIL and LINKEDIN_PASSWORD in .env")
        sys.exit(1)

    print(f"Logging in as {email}...")

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=False)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800},
        )
        page = await context.new_page()

        await page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded", timeout=60000)

        login_sel = 'input[type="email"]:visible, #username:visible, input[name="session_key"]:visible'

        for _ in range(20):
            await asyncio.sleep(1)
            if "/feed" in page.url:
                break
            if await page.locator(login_sel).count() > 0:
                break

        if "/feed" not in page.url:
            if await page.locator(login_sel).count() == 0:
                print("ERROR: Login form not found")
                await browser.close()
                sys.exit(1)

            email_input = page.locator(login_sel).first
            await email_input.fill(email)
            await asyncio.sleep(0.5)
            await page.locator('input[type="password"]:visible').fill(password)
            await asyncio.sleep(0.5)
            await page.get_by_role("button", name="Sign in", exact=True).click()

            print("Waiting for login (solve CAPTCHA if shown)...")
            for _ in range(120):
                await asyncio.sleep(1)
                if "/feed" in page.url or "/search" in page.url:
                    break
            else:
                print("ERROR: Login timed out after 2 minutes")
                await browser.close()
                sys.exit(1)

        cookies = await context.cookies()
        li_at = next((c["value"] for c in cookies if c["name"] == "li_at"), None)

        if not li_at:
            print("ERROR: li_at cookie not found after login")
            await browser.close()
            sys.exit(1)

        COOKIE_PATH.parent.mkdir(parents=True, exist_ok=True)
        COOKIE_PATH.write_text(json.dumps(cookies, indent=2))

        await browser.close()

    print("\n" + "=" * 60)
    print("li_at cookie:")
    print("=" * 60)
    print(li_at)
    print("=" * 60)
    print("\nCopy the value above and update your GitHub secret:")
    print("  Repo → Settings → Secrets → LINKEDIN_COOKIES")
    print(f"\nAlso saved full cookies to {COOKIE_PATH}")


if __name__ == "__main__":
    asyncio.run(get_cookie())
