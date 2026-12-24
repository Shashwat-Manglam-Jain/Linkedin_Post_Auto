import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
import fcntl

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent / "data" / "sent_emails.json"
LOCK_PATH = DB_PATH.with_suffix(".lock")


def _ensure_file():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not DB_PATH.exists():
        DB_PATH.write_text("[]")


def load_sent() -> list[dict]:
    _ensure_file()
    try:
        with open(DB_PATH, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []


def _locked(fn):
    """Run fn under an exclusive file lock so read-modify-write is atomic."""
    _ensure_file()
    with open(LOCK_PATH, "w") as lock_f:
        fcntl.flock(lock_f, fcntl.LOCK_EX)
        return fn()


def _save(records: list[dict]):
    _ensure_file()
    tmp = DB_PATH.with_suffix(".tmp")
    with open(tmp, "w") as f:
        json.dump(records, f, indent=2, default=str)
    tmp.replace(DB_PATH)


def is_already_sent(email: str, cooldown_days: int = 30) -> bool:
    email = email.lower().strip()
    cutoff = datetime.now(timezone.utc) - timedelta(days=cooldown_days)
    for r in load_sent():
        if r.get("email", "").lower().strip() != email:
            continue
        if r.get("status") == "dry_run":
            continue
        try:
            sent_at = datetime.fromisoformat(r["sent_at"])
            if sent_at.tzinfo is None:
                sent_at = sent_at.replace(tzinfo=timezone.utc)
            if sent_at >= cutoff:
                return True
        except (ValueError, KeyError):
            return True
    return False


def record_sent(email: str, company: str, hr_name: str = "",
                role_key: str = "ai_ml_engineer", job_title: str = "",
                job_url: str = "", status: str = "sent"):
    def _do():
        records = load_sent()
        now = datetime.now(timezone.utc)
        records.append({
            "email": email.lower().strip(),
            "company": company,
            "hr_name": hr_name,
            "role_key": role_key,
            "job_title": job_title,
            "job_url": job_url,
            "sent_at": now.isoformat(),
            "sent_date": now.strftime("%Y-%m-%d"),
            "sent_day": now.strftime("%A"),
            "status": status,
            "followup_sent_at": None,
        })
        _save(records)
    _locked(_do)
    logger.info("Recorded sent: %s → %s", email, company)


def record_sent_batch(entries: list[dict]):
    """Write multiple sent records in one file I/O operation."""
    def _do():
        records = load_sent()
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        sent_date = now.strftime("%Y-%m-%d")
        sent_day = now.strftime("%A")
        for entry in entries:
            records.append({
                "email": entry["email"].lower().strip(),
                "company": entry.get("company", ""),
                "hr_name": entry.get("hr_name", ""),
                "role_key": entry.get("role_key", "ai_ml_engineer"),
                "job_title": entry.get("job_title", ""),
                "job_url": entry.get("job_url", ""),
                "sent_at": now_iso,
                "sent_date": sent_date,
                "sent_day": sent_day,
                "status": entry.get("status", "sent"),
                "followup_sent_at": None,
            })
        _save(records)
    _locked(_do)
    logger.info("Batch recorded %d sent emails", len(entries))


def get_week_sent(days: int = 5) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    results = []
    for r in load_sent():
        if r.get("status") != "sent":
            continue
        if r.get("followup_sent_at"):
            continue
        try:
            sent_at = datetime.fromisoformat(r["sent_at"])
            if sent_at.tzinfo is None:
                sent_at = sent_at.replace(tzinfo=timezone.utc)
            if sent_at >= cutoff:
                results.append(r)
        except (ValueError, KeyError):
            continue
    return results


def record_followup(email: str):
    email = email.lower().strip()
    def _do():
        records = load_sent()
        for r in records:
            if r.get("email", "").lower().strip() == email and not r.get("followup_sent_at"):
                r["followup_sent_at"] = datetime.now(timezone.utc).isoformat()
                break
        _save(records)
    _locked(_do)
    logger.info("Recorded follow-up: %s", email)


def get_sent_emails(cooldown_days: int = 30) -> set[str]:
    """Return emails sent within the last cooldown_days. Older entries are ignored
    so the same person can be re-emailed if they post a new opportunity."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=cooldown_days)
    result = set()
    for r in load_sent():
        if r.get("status") == "dry_run":
            continue
        email = r.get("email", "")
        if not email:
            continue
        try:
            sent_at = datetime.fromisoformat(r["sent_at"])
            if sent_at.tzinfo is None:
                sent_at = sent_at.replace(tzinfo=timezone.utc)
            if sent_at >= cutoff:
                result.add(email.lower().strip())
        except (ValueError, KeyError):
            result.add(email.lower().strip())
    return result
