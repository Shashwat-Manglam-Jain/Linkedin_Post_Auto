"""Tests for run.py — template rotation, follow-up messages, follow-up day detection."""

import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from run import (
    _next_template, _next_followup_message, _is_followup_day,
    TEMPLATES, FOLLOWUP_MESSAGES,
    ROLE_TITLES,
)


class TestTemplateRotation:
    def setup_method(self):
        import run
        run._template_counter = 0

    def test_cycles_through_all_templates(self):
        templates = [_next_template() for _ in range(10)]
        assert templates[:5] == TEMPLATES
        assert templates[5:10] == TEMPLATES

    def test_wraps_around(self):
        first_cycle = [_next_template() for _ in range(5)]
        second_cycle = [_next_template() for _ in range(5)]
        assert first_cycle == second_cycle

    def test_all_templates_are_valid_strings(self):
        for t in TEMPLATES:
            assert isinstance(t, str) and len(t) > 0

    def test_has_five_templates(self):
        assert len(TEMPLATES) == 5

    def test_no_duplicate_templates(self):
        assert len(set(TEMPLATES)) == len(TEMPLATES)


class TestFollowupMessages:
    def setup_method(self):
        import run
        run._followup_counter = 0

    def test_cycles_through_all_messages(self):
        msgs = [_next_followup_message("ai_ml_engineer", "Priya", "TechCorp") for _ in range(6)]
        assert msgs[0]["subject"] != msgs[1]["subject"]
        assert msgs[0]["subject"] == msgs[3]["subject"]

    def test_includes_role_and_company(self):
        msg = _next_followup_message("ai_ml_engineer", "Priya", "TechCorp")
        assert "AI/ML Engineer" in msg["subject"]
        assert "TechCorp" in msg["body"]
        assert "Priya" in msg["body"]

    def test_handles_empty_hr_name(self):
        msg = _next_followup_message("python_developer", "", "")
        assert "Team" in msg["body"]
        assert "Python Developer" in msg["subject"]

    def test_handles_unknown_role(self):
        msg = _next_followup_message("unknown_role", "John", "Corp")
        assert "Software Engineer" in msg["subject"]


class TestFollowupDayDetection:
    def test_is_followup_day_returns_bool(self):
        result = _is_followup_day()
        assert isinstance(result, bool)

    def test_followup_days_are_sun_mon(self):
        IST_tz = timezone(timedelta(hours=5, minutes=30))
        sun = datetime(2026, 12, 20, 5, 0, tzinfo=IST_tz)
        with patch("run.datetime") as mock_dt:
            mock_dt.now.return_value = sun
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            assert _is_followup_day()
        mon = datetime(2026, 12, 21, 5, 0, tzinfo=IST_tz)
        with patch("run.datetime") as mock_dt:
            mock_dt.now.return_value = mon
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            assert _is_followup_day()
        tue = datetime(2026, 12, 22, 5, 0, tzinfo=IST_tz)
        with patch("run.datetime") as mock_dt:
            mock_dt.now.return_value = tue
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            assert not _is_followup_day()


class TestTemplateList:
    def test_has_expected_templates(self):
        expected = {"highlights", "professional", "key_highlights", "linkedin_inquiry", "direct"}
        assert set(TEMPLATES) == expected

    def test_templates_are_ordered(self):
        assert TEMPLATES[0] == "highlights"
        assert TEMPLATES[-1] == "direct"


class TestRoleTitles:
    def test_all_role_keys_have_titles(self):
        expected = [
            "ai_ml_engineer", "python_developer", "software_engineer",
            "cloud_devops_engineer", "data_scientist", "data_engineer",
            "software_tester_qa", "frontend_developer", "backend_engineer",
            "full_stack_developer", "react_native_developer",
        ]
        for key in expected:
            assert key in ROLE_TITLES

    def test_unknown_role_defaults_to_software_engineer(self):
        import run
        run._followup_counter = 0
        msg = _next_followup_message("nonexistent_role", "Test", "Corp")
        assert "Software Engineer" in msg["subject"]


class TestFollowupMessageContent:
    def setup_method(self):
        import run
        run._followup_counter = 0

    def test_all_three_messages_have_subject_and_body(self):
        for _ in range(3):
            msg = _next_followup_message("ai_ml_engineer", "Priya", "TechCo")
            assert "subject" in msg
            assert "body" in msg
            assert len(msg["subject"]) > 0
            assert len(msg["body"]) > 0

    def test_body_includes_contact_info(self):
        msg = _next_followup_message("ai_ml_engineer", "Priya", "TechCo")
        assert "shashwat" in msg["body"].lower() or "Shashwat" in msg["body"]

    def test_at_company_appears_when_company_given(self):
        msg = _next_followup_message("ai_ml_engineer", "Priya", "Google")
        assert "Google" in msg["body"]

    def test_no_at_company_when_empty(self):
        msg = _next_followup_message("ai_ml_engineer", "Priya", "")
        assert " at " not in msg["body"].split("available")[0]

    def test_all_messages_are_different(self):
        subjects = set()
        for _ in range(3):
            msg = _next_followup_message("ai_ml_engineer", "Priya", "TechCo")
            subjects.add(msg["subject"])
        assert len(subjects) == 3


class TestFollowupDayAllDays:
    def test_weekday_send_days(self):
        IST_tz = timezone(timedelta(hours=5, minutes=30))
        base = datetime(2026, 12, 22, 5, 0, tzinfo=IST_tz)  # Tuesday
        for offset in range(5):  # Tue-Sat
            dt = base + timedelta(days=offset)
            with patch("run.datetime") as mock_dt:
                mock_dt.now.return_value = dt
                mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
                assert not _is_followup_day(), f"{dt.strftime('%A')} should be send day"

    def test_weekend_followup_days(self):
        IST_tz = timezone(timedelta(hours=5, minutes=30))
        sun = datetime(2026, 12, 20, 5, 0, tzinfo=IST_tz)
        mon = datetime(2026, 12, 21, 5, 0, tzinfo=IST_tz)
        for dt in [sun, mon]:
            with patch("run.datetime") as mock_dt:
                mock_dt.now.return_value = dt
                mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
                assert _is_followup_day(), f"{dt.strftime('%A')} should be followup day"


class TestExperienceYears:
    def test_api_payload_has_experience_1(self):
        import asyncio
        from unittest.mock import AsyncMock, patch
        from run import send_via_api

        mock_client = AsyncMock()
        mock_response = AsyncMock()
        mock_response.json.return_value = {"status": "sent"}
        mock_client.post.return_value = mock_response

        asyncio.get_event_loop().run_until_complete(
            send_via_api(mock_client, "test@test.com", role_key="ai_ml_engineer")
        )

        call_kwargs = mock_client.post.call_args
        payload = call_kwargs.kwargs.get("data") or call_kwargs[1].get("data")
        assert payload["experience_years"] == "1"

    def test_api_sends_custom_subject_body_for_followup(self):
        import asyncio
        from unittest.mock import AsyncMock
        from run import send_via_api

        mock_client = AsyncMock()
        mock_response = AsyncMock()
        mock_response.json.return_value = {"status": "sent"}
        mock_client.post.return_value = mock_response

        asyncio.get_event_loop().run_until_complete(
            send_via_api(mock_client, "test@test.com",
                         custom_subject="Follow up", custom_body="Hi there",
                         attach_resume=False)
        )

        call_kwargs = mock_client.post.call_args
        payload = call_kwargs.kwargs.get("data") or call_kwargs[1].get("data")
        assert payload["custom_subject"] == "Follow up"
        assert payload["custom_body"] == "Hi there"
        assert "template_style" not in payload, "follow-up must not send template_style"
        assert "role_key" not in payload, "follow-up without resume must not send role_key"

    def test_api_new_email_has_template_and_role(self):
        import asyncio
        from unittest.mock import AsyncMock
        from run import send_via_api

        mock_client = AsyncMock()
        mock_response = AsyncMock()
        mock_response.json.return_value = {"status": "sent"}
        mock_client.post.return_value = mock_response

        asyncio.get_event_loop().run_until_complete(
            send_via_api(mock_client, "test@test.com",
                         role_key="python_developer", template_style="highlights")
        )

        call_kwargs = mock_client.post.call_args
        payload = call_kwargs.kwargs.get("data") or call_kwargs[1].get("data")
        assert payload["role_key"] == "python_developer"
        assert payload["template_style"] == "highlights"
        assert "custom_subject" not in payload
        assert "custom_body" not in payload
