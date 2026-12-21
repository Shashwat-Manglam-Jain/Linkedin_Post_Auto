"""Tests for post_scraper.py — email extraction, classification, company parsing."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from post_scraper import (
    _is_valid_email,
    _extract_emails_from_text,
    _classify_post,
    _extract_poster_name,
    _extract_company_from_text,
    _split_posts,
    _is_remote_or_freelance,
    INDIA_QUERIES,
    GLOBAL_QUERIES,
    SEARCH_QUERIES,
)


# ── Email validation ──────────────────────────────────────────────────

class TestEmailValidation:
    def test_valid_gmail(self):
        assert _is_valid_email("user@company.com")

    def test_valid_corporate(self):
        assert _is_valid_email("hr.recruiter@infosys.com")

    def test_rejects_linkedin_domain(self):
        assert not _is_valid_email("user@linkedin.com")

    def test_rejects_naukri_domain(self):
        assert not _is_valid_email("jobs@naukri.com")

    def test_rejects_noreply(self):
        assert not _is_valid_email("noreply@company.com")

    def test_rejects_support(self):
        assert not _is_valid_email("support@company.com")

    def test_rejects_image_extension(self):
        assert not _is_valid_email("file@logo.png")

    def test_rejects_short_local(self):
        assert not _is_valid_email("ab@company.com")

    def test_rejects_short_domain(self):
        assert not _is_valid_email("user@a.c")

    def test_rejects_mailinator(self):
        assert not _is_valid_email("test@mailinator.com")


class TestEmailExtraction:
    def test_extracts_single_email(self):
        text = "Send your resume to hiring@company.com for the AI role."
        result = _extract_emails_from_text(text)
        assert result == ["hiring@company.com"]

    def test_extracts_multiple_emails(self):
        text = "Contact abc@test.org or xyz@example2.com for details."
        result = _extract_emails_from_text(text)
        assert len(result) == 2

    def test_deduplicates(self):
        text = "Email hiring@company.com or HIRING@Company.com (same person)."
        result = _extract_emails_from_text(text)
        assert len(result) == 1

    def test_filters_invalid_domains(self):
        text = "Follow me on user@linkedin.com or email real@company.com"
        result = _extract_emails_from_text(text)
        assert result == ["real@company.com"]

    def test_no_emails_in_text(self):
        text = "We are hiring AI engineers in Bangalore."
        result = _extract_emails_from_text(text)
        assert result == []


# ── Post classification ───────────────────────────────────────────────

class TestClassification:
    def test_ai_engineer_p1(self):
        text = "Hiring AI Engineer with experience in deep learning and NLP."
        priority, role = _classify_post(text)
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_genai_p1(self):
        text = "Looking for GenAI developer to build LLM-based products."
        priority, role = _classify_post(text)
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_machine_learning_p1(self):
        text = "Urgent: Machine Learning engineer needed for computer vision project."
        priority, role = _classify_post(text)
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_python_developer_p2(self):
        text = "Hiring Python Developer with Django experience for backend APIs."
        priority, role = _classify_post(text)
        assert priority == 2
        assert role == "python_developer"

    def test_fastapi_p2(self):
        text = "Need a developer with FastAPI and PostgreSQL experience."
        priority, role = _classify_post(text)
        assert priority == 2
        assert role == "python_developer"

    def test_backend_developer_p2(self):
        text = "Backend Developer needed for microservices architecture."
        priority, role = _classify_post(text)
        assert priority == 2
        assert role == "python_developer"

    def test_software_engineer_p3(self):
        text = "Hiring Software Engineer for our product team."
        priority, role = _classify_post(text)
        assert priority == 3
        assert role == "software_engineer"

    def test_devops_p3(self):
        text = "Looking for DevOps Engineer to manage our cloud infrastructure."
        priority, role = _classify_post(text)
        assert priority == 3
        assert role == "cloud_devops_engineer"

    def test_cloud_engineer_p3(self):
        text = "Cloud Engineer needed for AWS infrastructure migration."
        priority, role = _classify_post(text)
        assert priority == 3
        assert role == "cloud_devops_engineer"

    def test_excludes_data_engineer(self):
        text = "Hiring Data Engineer with Airflow and Spark experience."
        priority, role = _classify_post(text)
        assert priority == 0
        assert role == ""

    def test_excludes_frontend(self):
        text = "Frontend Developer with React needed immediately."
        priority, role = _classify_post(text)
        assert priority == 0

    def test_excludes_mobile(self):
        text = "iOS Developer for our mobile app team."
        priority, role = _classify_post(text)
        assert priority == 0

    def test_no_match(self):
        text = "Great opportunity for someone with 5 years experience."
        priority, role = _classify_post(text)
        assert priority == 0
        assert role == ""

    def test_ai_takes_priority_over_python(self):
        text = "Looking for AI Engineer with Python and machine learning skills."
        priority, role = _classify_post(text)
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_case_insensitive(self):
        text = "HIRING GENAI ENGINEER FOR OUR STARTUP"
        priority, role = _classify_post(text)
        assert priority == 1


# ── Poster name extraction ────────────────────────────────────────────

class TestPosterName:
    def test_extracts_simple_name(self):
        text = "Rahul Sharma\n3rd+\nRecruiter at TCS\nHiring for AI role"
        name = _extract_poster_name(text)
        assert name == "Rahul Sharma"

    def test_extracts_three_part_name(self):
        text = "Priya Kumari Singh\n3rd+\nSenior Recruiter"
        name = _extract_poster_name(text)
        assert name == "Priya Kumari Singh"

    def test_ignores_urls(self):
        text = "https://linkedin.com/post/123\nRahul Sharma\nRecruiter"
        name = _extract_poster_name(text)
        assert name == "Rahul Sharma"

    def test_returns_empty_for_no_name(self):
        text = "some random text\n12345\nhiring for a great role"
        name = _extract_poster_name(text)
        assert name == ""

    def test_ignores_long_lines(self):
        text = "This is a very long line that describes something about the company and role\nAnkur Patel"
        name = _extract_poster_name(text)
        assert name == "Ankur Patel"


# ── Company extraction ────────────────────────────────────────────────

class TestCompanyExtraction:
    def test_extracts_after_at(self):
        text = "Senior Recruiter at Infosys, Bangalore"
        company = _extract_company_from_text(text)
        assert company == "Infosys"

    def test_extracts_after_at_symbol(self):
        text = "Lead Engineer @ Google"
        company = _extract_company_from_text(text)
        assert company == "Google"

    def test_rejects_common_words(self):
        text = "looking at least 3 years experience"
        company = _extract_company_from_text(text)
        assert company == ""

    def test_rejects_lowercase_start(self):
        text = "working at this company for 5 years"
        company = _extract_company_from_text(text)
        assert company == ""

    def test_ignores_the_this_that(self):
        text = "expert at the moment we are hiring"
        company = _extract_company_from_text(text)
        assert company == ""


# ── Post splitting ────────────────────────────────────────────────────

class TestSplitPosts:
    def test_splits_multiple_posts(self):
        text = "Header Feed post\nPost 1 text with enough content to pass the length check yes\nFeed post\nPost 2 text with enough content to pass the length check yes"
        posts = _split_posts(text)
        assert len(posts) == 2

    def test_ignores_short_segments(self):
        text = "Feed post\nshort\nFeed post\nThis is a longer post with enough content to exceed fifty characters for sure"
        posts = _split_posts(text)
        assert len(posts) == 1

    def test_no_feed_post_marker(self):
        text = "Some random text without any markers"
        posts = _split_posts(text)
        assert len(posts) == 0

    def test_empty_text(self):
        posts = _split_posts("")
        assert posts == []


# ── Integration-style tests ──────────────────────────────────────────

class TestEndToEnd:
    def test_full_post_extraction(self):
        """Simulate a real LinkedIn post with email."""
        post = """
        Feed post
        Rahul Kumar
        3rd+
        HR Manager at TCS Innovation Labs
        2d
        Follow

        🚀 HIRING: AI Engineer | GenAI | LLM

        We're looking for an AI Engineer with experience in LLM,
        RAG pipelines, and Python. 3-5 years experience.

        Location: Bangalore, India
        Send your resume to: rahul.kumar@tcs.com

        #hiring #ai #genai #bangalore
        Feed post
        Some Other Person
        Marketing Manager at XYZ Corp
        Looking for SEO specialist, email: seo@xyz.com
        """
        posts = _split_posts(post)
        assert len(posts) == 2

        emails = _extract_emails_from_text(posts[0])
        assert "rahul.kumar@tcs.com" in emails

        priority, role = _classify_post(posts[0])
        assert priority == 1
        assert role == "ai_ml_engineer"

        # Second post should be excluded (marketing/SEO)
        priority2, _ = _classify_post(posts[1])
        assert priority2 == 0


class TestRemoteFreelanceFilter:
    def test_detects_remote(self):
        assert _is_remote_or_freelance("Hiring remote AI engineer")

    def test_detects_freelance(self):
        assert _is_remote_or_freelance("Looking for freelance Python developer")

    def test_detects_contract(self):
        assert _is_remote_or_freelance("Contract position for ML engineer")

    def test_detects_wfh(self):
        assert _is_remote_or_freelance("Work from home developer needed")

    def test_detects_worldwide(self):
        assert _is_remote_or_freelance("Hiring worldwide for AI role")

    def test_rejects_onsite_only(self):
        assert not _is_remote_or_freelance("Hiring AI engineer in Bangalore office")

    def test_case_insensitive(self):
        assert _is_remote_or_freelance("REMOTE AI ENGINEER NEEDED")

    def test_query_lists_are_separate(self):
        assert len(INDIA_QUERIES) > 0
        assert len(GLOBAL_QUERIES) > 0
        assert len(SEARCH_QUERIES) == len(INDIA_QUERIES) + len(GLOBAL_QUERIES)

    def test_global_queries_have_no_india(self):
        for q in GLOBAL_QUERIES:
            assert "india" not in q.lower(), f"Global query should not have India: {q}"
