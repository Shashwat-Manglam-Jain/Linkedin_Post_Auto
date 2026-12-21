"""Tests for sent_db.py — JSON-based email tracking."""

import sys
import json
import tempfile
from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))

import sent_db


class TestSentDB:
    def setup_method(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
        self.tmp_path = Path(self.tmp.name)
        self.tmp.write(b"[]")
        self.tmp.close()
        self._orig = sent_db.DB_PATH
        sent_db.DB_PATH = self.tmp_path

    def teardown_method(self):
        sent_db.DB_PATH = self._orig
        self.tmp_path.unlink(missing_ok=True)
        self.tmp_path.with_suffix(".tmp").unlink(missing_ok=True)

    def test_load_empty(self):
        records = sent_db.load_sent()
        assert records == []

    def test_record_and_load(self):
        sent_db.record_sent("test@example.org", "TestCo")
        records = sent_db.load_sent()
        assert len(records) == 1
        assert records[0]["email"] == "test@example.org"
        assert records[0]["company"] == "TestCo"
        assert records[0]["status"] == "sent"
        assert "sent_date" in records[0]
        assert "sent_day" in records[0]

    def test_sent_date_and_day_format(self):
        sent_db.record_sent("test@example.org", "TestCo")
        r = sent_db.load_sent()[0]
        datetime.strptime(r["sent_date"], "%Y-%m-%d")
        assert r["sent_day"] in [
            "Monday", "Tuesday", "Wednesday", "Thursday",
            "Friday", "Saturday", "Sunday",
        ]

    def test_batch_includes_date_and_day(self):
        entries = [{"email": "x@test.com", "company": "X", "status": "sent"}]
        sent_db.record_sent_batch(entries)
        r = sent_db.load_sent()[0]
        assert "sent_date" in r
        assert "sent_day" in r

    def test_is_already_sent(self):
        sent_db.record_sent("test@example.org", "TestCo")
        assert sent_db.is_already_sent("test@example.org")
        assert sent_db.is_already_sent("TEST@EXAMPLE.ORG")
        assert not sent_db.is_already_sent("other@example.org")

    def test_get_sent_emails_set(self):
        sent_db.record_sent("a@test.com", "A")
        sent_db.record_sent("b@test.com", "B")
        emails = sent_db.get_sent_emails()
        assert emails == {"a@test.com", "b@test.com"}

    def test_get_sent_emails_lowercases(self):
        sent_db.record_sent("USER@Test.COM", "X")
        emails = sent_db.get_sent_emails()
        assert "user@test.com" in emails

    def test_record_sent_batch(self):
        entries = [
            {"email": "a@test.com", "company": "A", "status": "sent"},
            {"email": "b@test.com", "company": "B", "status": "sent"},
            {"email": "c@test.com", "company": "C", "status": "failed"},
        ]
        sent_db.record_sent_batch(entries)
        records = sent_db.load_sent()
        assert len(records) == 3
        assert records[0]["email"] == "a@test.com"
        assert records[2]["status"] == "failed"

    def test_batch_does_not_duplicate(self):
        sent_db.record_sent("existing@test.com", "Old")
        entries = [{"email": "new@test.com", "company": "New", "status": "sent"}]
        sent_db.record_sent_batch(entries)
        records = sent_db.load_sent()
        assert len(records) == 2

    def test_get_week_sent_filters_by_date(self):
        sent_db.record_sent("recent@test.com", "Recent")
        records = sent_db.load_sent()
        old_date = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
        records.append({
            "email": "old@test.com", "company": "Old",
            "sent_at": old_date, "status": "sent",
            "followup_sent_at": None,
        })
        sent_db._save(records)

        week = sent_db.get_week_sent(days=5)
        emails = [r["email"] for r in week]
        assert "recent@test.com" in emails
        assert "old@test.com" not in emails

    def test_get_week_sent_excludes_dry_run(self):
        sent_db.record_sent("test@test.com", "X", status="dry_run")
        week = sent_db.get_week_sent(days=5)
        assert len(week) == 0

    def test_get_week_sent_excludes_already_followed_up(self):
        sent_db.record_sent("test@test.com", "X")
        sent_db.record_followup("test@test.com")
        week = sent_db.get_week_sent(days=5)
        assert len(week) == 0

    def test_record_followup(self):
        sent_db.record_sent("test@test.com", "X")
        sent_db.record_followup("test@test.com")
        records = sent_db.load_sent()
        assert records[0]["followup_sent_at"] is not None

    def test_record_followup_case_insensitive(self):
        sent_db.record_sent("Test@Test.COM", "X")
        sent_db.record_followup("test@test.com")
        records = sent_db.load_sent()
        assert records[0]["followup_sent_at"] is not None

    def test_corrupt_json_returns_empty(self):
        self.tmp_path.write_text("not valid json {{{")
        records = sent_db.load_sent()
        assert records == []

    def test_get_sent_emails_excludes_old_entries(self):
        from datetime import datetime, timezone, timedelta
        import json
        old_date = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
        recent_date = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
        records = [
            {"email": "old@test.com", "sent_at": old_date, "status": "sent"},
            {"email": "recent@test.com", "sent_at": recent_date, "status": "sent"},
        ]
        self.tmp_path.write_text(json.dumps(records))
        emails = sent_db.get_sent_emails(cooldown_days=30)
        assert "recent@test.com" in emails
        assert "old@test.com" not in emails

    def test_get_sent_emails_old_entry_allows_resend(self):
        import json
        old_date = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
        records = [
            {"email": "repeat@test.com", "sent_at": old_date, "status": "sent"},
        ]
        self.tmp_path.write_text(json.dumps(records))
        emails = sent_db.get_sent_emails(cooldown_days=30)
        assert "repeat@test.com" not in emails

    def test_get_sent_emails_excludes_dry_run(self):
        sent_db.record_sent("dry@test.com", "X", status="dry_run")
        emails = sent_db.get_sent_emails()
        assert "dry@test.com" not in emails

    def test_get_sent_emails_includes_sent(self):
        sent_db.record_sent("real@test.com", "X", status="sent")
        emails = sent_db.get_sent_emails()
        assert "real@test.com" in emails

    def test_get_sent_emails_includes_failed(self):
        sent_db.record_sent("fail@test.com", "X", status="failed")
        emails = sent_db.get_sent_emails()
        assert "fail@test.com" in emails

    def test_cooldown_boundary_within_30_days(self):
        import json
        within_30 = (datetime.now(timezone.utc) - timedelta(days=29, hours=23)).isoformat()
        records = [{"email": "edge@test.com", "sent_at": within_30, "status": "sent"}]
        self.tmp_path.write_text(json.dumps(records))
        emails = sent_db.get_sent_emails(cooldown_days=30)
        assert "edge@test.com" in emails

    def test_cooldown_boundary_just_past_30_days(self):
        import json
        past_30 = (datetime.now(timezone.utc) - timedelta(days=30, seconds=1)).isoformat()
        records = [{"email": "expired@test.com", "sent_at": past_30, "status": "sent"}]
        self.tmp_path.write_text(json.dumps(records))
        emails = sent_db.get_sent_emails(cooldown_days=30)
        assert "expired@test.com" not in emails

    def test_record_sent_stores_all_fields(self):
        sent_db.record_sent("full@test.com", "FullCo", hr_name="John",
                            role_key="python_developer", job_title="Dev",
                            job_url="https://example.com", status="sent")
        r = sent_db.load_sent()[0]
        assert r["email"] == "full@test.com"
        assert r["company"] == "FullCo"
        assert r["hr_name"] == "John"
        assert r["role_key"] == "python_developer"
        assert r["job_title"] == "Dev"
        assert r["job_url"] == "https://example.com"
        assert r["status"] == "sent"
        assert r["followup_sent_at"] is None
        assert r["sent_date"] is not None
        assert r["sent_day"] is not None

    def test_record_sent_lowercases_email(self):
        sent_db.record_sent("USER@COMPANY.COM", "Co")
        r = sent_db.load_sent()[0]
        assert r["email"] == "user@company.com"

    def test_batch_lowercases_email(self):
        entries = [{"email": "UPPER@TEST.COM", "company": "X", "status": "sent"}]
        sent_db.record_sent_batch(entries)
        r = sent_db.load_sent()[0]
        assert r["email"] == "upper@test.com"

    def test_get_week_sent_respects_days_param(self):
        sent_db.record_sent("recent@test.com", "X")
        records = sent_db.load_sent()
        four_days_ago = (datetime.now(timezone.utc) - timedelta(days=4)).isoformat()
        records.append({
            "email": "older@test.com", "company": "Y",
            "sent_at": four_days_ago, "status": "sent",
            "followup_sent_at": None,
        })
        sent_db._save(records)
        week3 = sent_db.get_week_sent(days=3)
        week6 = sent_db.get_week_sent(days=6)
        emails3 = [r["email"] for r in week3]
        emails6 = [r["email"] for r in week6]
        assert "recent@test.com" in emails3
        assert "older@test.com" not in emails3
        assert "older@test.com" in emails6

    def test_followup_does_not_affect_unsent(self):
        sent_db.record_sent("first@test.com", "A")
        sent_db.record_sent("second@test.com", "B")
        sent_db.record_followup("first@test.com")
        records = sent_db.load_sent()
        assert records[0]["followup_sent_at"] is not None
        assert records[1]["followup_sent_at"] is None

    def test_multiple_records_same_email(self):
        import json
        old = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
        new = datetime.now(timezone.utc).isoformat()
        records = [
            {"email": "repeat@test.com", "sent_at": old, "status": "sent"},
            {"email": "repeat@test.com", "sent_at": new, "status": "sent"},
        ]
        self.tmp_path.write_text(json.dumps(records))
        emails = sent_db.get_sent_emails(cooldown_days=30)
        assert "repeat@test.com" in emails

    def test_missing_sent_at_still_included(self):
        import json
        records = [{"email": "nodate@test.com", "status": "sent"}]
        self.tmp_path.write_text(json.dumps(records))
        emails = sent_db.get_sent_emails(cooldown_days=30)
        assert "nodate@test.com" in emails

    def test_db_file_created_if_missing(self):
        self.tmp_path.unlink()
        records = sent_db.load_sent()
        assert records == []
        assert self.tmp_path.exists()
