"""
India Apply via Extension — opens 10 LinkedIn search tabs for India/Indore jobs.

Each tab filters to posts from the last 24 hours. The browser extension
handles scrolling, email extraction, and sending.

Usage:
  python india_apply.py

Priority order (highest first):
  1. AI / ML / GenAI / LLM
  2. Data Science / Analytics
  3. Data Engineering / ETL
  4. Python Developer
  5. Django / FastAPI Backend
  6. DevOps / Cloud / SRE
  7. QA / Tester (Selenium, Playwright)
  8. Frontend (React, Angular, Vue)
  9. React Native / App Dev
  10. Full Stack Developer
"""

import webbrowser
import time
import urllib.parse

QUERIES = [
    'hiring AI engineer India Indore "send resume" OR "email" OR "drop resume" OR "apply"',
    'hiring data scientist India Indore "send resume" OR "email" OR "share resume" OR "looking for"',
    'hiring data engineer India Indore "email" OR "send resume" OR "share CV" OR "ETL"',
    'hiring python developer India Indore "email" OR "send resume" OR "drop CV" OR "looking for"',
    'hiring django OR fastapi developer India Indore "email" OR "send resume" OR "backend"',
    'hiring devops engineer India Indore "email" OR "send resume" OR "cloud" OR "AWS" OR "SRE"',
    'hiring QA tester India Indore "email" OR "send resume" OR "selenium" OR "playwright"',
    'hiring frontend developer India Indore "email" OR "send resume" OR "react" OR "angular"',
    'hiring react native developer India Indore "email" OR "send resume" OR "mobile" OR "app"',
    'hiring full stack developer India Indore "email" OR "send resume" OR "node" OR "MERN"',
]

BASE_URL = "https://www.linkedin.com/search/results/content/"


def build_url(query):
    params = urllib.parse.urlencode({
        "keywords": query,
        "datePosted": '"past-24h"',
        "sortBy": '"date_posted"',
    })
    return f"{BASE_URL}?{params}"


def main():
    print(f"Opening {len(QUERIES)} LinkedIn search tabs (India/Indore)...\n")
    for i, q in enumerate(QUERIES, 1):
        url = build_url(q)
        print(f"  [{i:2d}] {q[:70]}...")
        webbrowser.open_new_tab(url)
        if i < len(QUERIES):
            time.sleep(2)
    print(f"\nAll {len(QUERIES)} tabs opened.")
    print("Use the extension in each tab: Scroll & Scrape → Select role → Send All")


if __name__ == "__main__":
    main()
