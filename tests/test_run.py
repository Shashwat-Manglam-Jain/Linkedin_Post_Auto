"""Tests for run.py — template rotation, follow-up day detection."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from run import (
    _next_template, _next_followup_template, _is_followup_day,
    _template_counters, TIER_TEMPLATES, FOLLOWUP_TEMPLATES,
)


class TestTemplateRotation:
    def setup_method(self):
        _template_counters[1] = 0
        _template_counters[2] = 0
        _template_counters[3] = 0

    def test_p1_cycles_through_all_templates(self):
        templates = [_next_template(1) for _ in range(10)]
        expected = TIER_TEMPLATES[1]
        assert templates[:5] == expected
        assert templates[5:10] == expected

    def test_p2_cycles_through_all_templates(self):
        templates = [_next_template(2) for _ in range(5)]
        assert templates == TIER_TEMPLATES[2]

    def test_p3_cycles_through_all_templates(self):
        templates = [_next_template(3) for _ in range(5)]
        assert templates == TIER_TEMPLATES[3]

    def test_unknown_priority_uses_p3(self):
        t = _next_template(99)
        assert t in TIER_TEMPLATES[3]


class TestFollowupRotation:
    def test_cycles_through_followup_templates(self):
        import run
        run._followup_counter = 0
        templates = [_next_followup_template() for _ in range(6)]
        assert templates[:3] == FOLLOWUP_TEMPLATES
        assert templates[3:6] == FOLLOWUP_TEMPLATES


class TestFollowupDayDetection:
    def test_is_followup_day_returns_bool(self):
        result = _is_followup_day()
        assert isinstance(result, bool)

    def test_followup_days_are_sun_mon(self):
        from unittest.mock import patch
        from datetime import datetime, timezone, timedelta
        IST = timezone(timedelta(hours=5, minutes=30))
        # Sunday = weekday 6
        sun = datetime(2026, 12, 20, 5, 0, tzinfo=IST)  # 2026-12-20 is Sunday
        with patch("run.datetime") as mock_dt:
            mock_dt.now.return_value = sun
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            assert _is_followup_day()
        # Monday = weekday 0
        mon = datetime(2026, 12, 21, 5, 0, tzinfo=IST)
        with patch("run.datetime") as mock_dt:
            mock_dt.now.return_value = mon
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            assert _is_followup_day()
        # Tuesday = weekday 1 → NOT follow-up
        tue = datetime(2026, 12, 22, 5, 0, tzinfo=IST)
        with patch("run.datetime") as mock_dt:
            mock_dt.now.return_value = tue
            mock_dt.side_effect = lambda *a, **kw: datetime(*a, **kw)
            assert not _is_followup_day()
