# LinkedIn Post Auto Job Applier

Automated pipeline that scrapes LinkedIn **posts** (not job listings) where people share hiring needs with their email addresses, extracts emails, classifies roles by priority, and sends personalized applications via API — with automatic follow-ups.

## How It Works

```
LinkedIn Posts → Extract Emails → Classify Role → Dedup → Send Email + Resume → Record in DB
```

1. **Scrape** — Logs into LinkedIn using Playwright (headless Chromium), searches 18 queries with `#hiring` hashtags, filters to last 24 hours
2. **Extract** — Splits page by "Feed post" delimiter, extracts emails from each post via regex, validates and deduplicates
3. **Classify** — Assigns priority: P1 (AI/GenAI) > P2 (Python/Backend) > P3 (Software/DevOps). Excludes data engineer, frontend, mobile roles
4. **Dedup** — Checks `data/sent_emails.json` to skip already-emailed addresses. Same email keeps highest priority
5. **Send** — Calls the email API (`mail-resume.vercel.app/send-direct`) with role-specific template, auto-generates resume PDF
6. **Record** — Saves to JSON DB and commits back to repo via GitHub Actions

## Schedule

Runs daily at **5:00 AM IST** via GitHub Actions cron.

| Day (IST) | Action | What It Scrapes |
|---|---|---|
| **Tuesday** | Send new emails | Monday's posts |
| **Wednesday** | Send new emails | Tuesday's posts |
| **Thursday** | Send new emails | Wednesday's posts |
| **Friday** | Send new emails | Thursday's posts |
| **Saturday** | Send new emails | Friday's posts |
| **Sunday** | Send follow-ups | *(Saturday was weekend — no scraping)* |
| **Monday** | Send follow-ups | *(Sunday was weekend — no scraping)* |

**Follow-ups** go only to emails sent in the **current week** (Tue-Sat). Previous weeks' emails are not followed up again.

## Priority Classification

| Priority | Role Key | Keywords |
|---|---|---|
| **P1** (highest) | `ai_ml_engineer` | ai engineer, genai, llm, deep learning, nlp, computer vision, pytorch, langchain, rag, mlops... |
| **P2** | `python_developer` | python developer, backend developer, django, fastapi, flask, api developer... |
| **P3** | `cloud_devops_engineer` | cloud engineer, devops, sre, platform engineer, kubernetes, terraform... |
| **P3** | `software_engineer` | software engineer, software developer, full stack... |
| **Excluded** | *(skipped)* | data engineer, frontend, react, mobile, ios, android, seo, marketing, sales |

## Email Templates

9 templates available, 7 used in rotation per tier (excluding `simple` and `profile_inquiry`):

| Template | Style | Used For |
|---|---|---|
| `highlights` | Skill-years breakdown list | P1, P2 |
| `professional` | Exploring opportunities, brief | P1, P2, P3 |
| `key_highlights` | Full categorized skills | P1, P2, P3 |
| `formal` | Traditional, polite | P2, P3 |
| `direct` | Short, uses HR name | P1, P3 |
| `linkedin_inquiry` | References LinkedIn post | P1 |
| `role_fit` | Quick fit check, shortest | P2, P3 |

**Template rotation per tier:**
- P1: highlights → professional → key_highlights → linkedin_inquiry → direct
- P2: highlights → key_highlights → professional → formal → role_fit
- P3: professional → key_highlights → formal → direct → role_fit

## Follow-up Messages

3 custom follow-up messages rotate on Sun/Mon, referencing "my earlier email":

1. `"Following up – {role} Application"` — Polite check if resume was reviewed
2. `"Quick follow-up – {role} Position"` — Mentions Python + AI/ML experience
3. `"Re: {role} Application – Any update?"` — Short status check

Each includes the HR name, company, and role from the original email.

## Project Structure

```
run.py              # Main pipeline orchestrator
post_scraper.py     # LinkedIn post scraper (Playwright)
sent_db.py          # JSON-based sent email tracker
config.py           # Environment config (API URL, delays)
requirements.txt    # Python dependencies (httpx, playwright, python-dotenv)
data/
  sent_emails.json  # Sent email database (auto-committed by CI)
tests/
  test_post_scraper.py  # 45 tests: email validation, extraction, classification
  test_run.py           # 10 tests: template rotation, follow-up messages, day detection
  test_sent_db.py       # 13 tests: DB operations, batch writes, follow-up tracking
.github/
  workflows/
    daily_apply.yml     # GitHub Actions cron (5 AM IST daily)
```

## Setup

### 1. Local Setup

```bash
# Clone
git clone https://github.com/Shashwat-Manglam-Jain/Linkedin_Post_Auto.git
cd Linkedin_Post_Auto

# Install dependencies
pip install -r requirements.txt
playwright install chromium

# Create .env
cat > .env << 'EOF'
LINKEDIN_EMAIL=your_linkedin_email@gmail.com
LINKEDIN_PASSWORD=your_linkedin_password
MODE=prod
EOF
```

### 2. GitHub Actions Setup

**Secrets** (Repo → Settings → Secrets and variables → Actions → Secrets):

| Secret | Value |
|---|---|
| `LINKEDIN_EMAIL` | Your LinkedIn email |
| `LINKEDIN_PASSWORD` | Your LinkedIn password |
| `LINKEDIN_COOKIES` | Session cookies JSON (see below) |

**Variables** (Repo → Settings → Secrets and variables → Actions → Variables):

| Variable | Value | Purpose |
|---|---|---|
| `PIPELINE_ENABLED` | `true` | Set to `false` to stop the cron |

### 3. Getting LinkedIn Cookies

LinkedIn blocks login from GitHub Actions datacenter IPs. Run locally once to get cookies:

```bash
python run.py --scrape-only
```

This creates `data/linkedin_cookies.json`. Upload it as a GitHub secret:

```bash
cat data/linkedin_cookies.json | gh secret set LINKEDIN_COOKIES
```

Cookies last ~1 year. Refresh by running locally again if they expire.

## Usage

### CLI

```bash
python run.py                # Auto: Tue-Sat = scrape+send, Sun/Mon = follow-up
python run.py --scrape-only  # Scrape and display (no emails sent)
python run.py --dry-run      # Full pipeline but skip actual API calls
python run.py --followup     # Force follow-up mode
python run.py --send         # Force send mode (even on Sun/Mon)
```

### GitHub Actions (Manual Trigger)

Go to **Actions** tab → **Daily LinkedIn Post Pipeline** → **Run workflow** → Select mode:
- `auto` — Automatic (send or follow-up based on day)
- `send` — Force send new emails
- `scrape-only` — Just scrape, no emails
- `followup` — Force follow-ups
- `dry-run` — Full pipeline, no actual sends

### Run Tests

```bash
pytest tests/ -v
```

## Email API

Emails are sent via `https://mail-resume.vercel.app/send-direct`. The API:
- Auto-generates a role-specific resume PDF
- Sends from the configured SMTP account
- Returns `{"status": "queued"}` on success

Profile details (name, experience, skills) are managed on the API side, not in this repo.

**API endpoints used:**
- `POST /send-direct` — Send email with resume
- `POST /message-preview` — Preview email subject + body
- `GET /profile` — View sender profile
- `GET /template-styles` — List available templates
- `GET /roles` — List available role keys

## Sent Email Database

`data/sent_emails.json` stores every sent email:

```json
{
  "email": "hr@company.com",
  "company": "TechCorp",
  "hr_name": "Priya",
  "role_key": "ai_ml_engineer",
  "job_title": "P1 post",
  "job_url": "https://linkedin.com/search/...",
  "sent_at": "2026-12-21T02:54:48+00:00",
  "status": "sent",
  "followup_sent_at": null
}
```

- **30-day cooldown**: Same email is skipped only if sent within the last 30 days. After 30 days, the person can be re-emailed if they post a new opportunity. Old entries stay in the DB for history
- **Follow-up tracking**: `followup_sent_at` is set when follow-up is sent — prevents double follow-ups
- **Week scope**: Follow-ups only target emails from the last 6 days (current week's Tue-Sat sends)
- **Dry-run safe**: `status: "dry_run"` entries don't block real sends

## Search Queries

18 LinkedIn search queries grouped by priority:

**P1 — AI/GenAI (8 queries):**
- `#hiring AI engineer email resume India`
- `#hiring GenAI engineer send resume`
- `#hiring machine learning engineer email India`
- `actively hiring AI ML engineer email`
- `looking for LLM engineer share resume email`
- `hiring deep learning NLP engineer email India`
- `immediate hiring AI engineer drop resume`
- `#GenAI #hiring engineer email remote`

**P2 — Python/Backend (4 queries):**
- `#hiring Python developer email resume India`
- `#hiring backend developer Django FastAPI email`
- `looking for Python developer send resume email`
- `actively hiring backend engineer email India`

**P3 — Software/DevOps (3 queries):**
- `#hiring software engineer email resume India`
- `#hiring DevOps cloud engineer email India`
- `urgently hiring engineer share CV email India`

**Freelance/Remote (3 queries):**
- `freelance Python AI developer remote email`
- `contract hiring engineer remote email India`
- `remote hiring developer share resume email`

All searches use `sortBy=date_posted` and `datePosted=past-24h` to get only recent posts.
