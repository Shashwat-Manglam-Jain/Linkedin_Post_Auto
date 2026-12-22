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
    _get_active_queries,
    INDIA_QUERIES,
    GLOBAL_QUERIES,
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
        text = "Hiring Python Developer for backend APIs."
        priority, role = _classify_post(text)
        assert priority == 2
        assert role == "python_developer"

    def test_fastapi_p2(self):
        text = "Need a developer with FastAPI and PostgreSQL experience."
        priority, role = _classify_post(text)
        assert priority == 2
        assert role == "python_developer"

    def test_backend_developer_p4(self):
        text = "Backend Developer needed for microservices architecture."
        priority, role = _classify_post(text)
        assert priority == 4
        assert role == "backend_engineer"

    def test_software_engineer_p5(self):
        text = "Hiring Software Engineer for our product team."
        priority, role = _classify_post(text)
        assert priority == 5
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

    def test_data_engineer_p5(self):
        text = "Hiring Data Engineer with Airflow and Spark experience."
        priority, role = _classify_post(text)
        assert priority == 5
        assert role == "data_engineer"

    def test_data_scientist_p1(self):
        text = "Remote Data Scientist for ML analytics team."
        priority, role = _classify_post(text)
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_frontend_p8(self):
        text = "Frontend Developer needed immediately."
        priority, role = _classify_post(text)
        assert priority == 8
        assert role == "frontend_developer"

    def test_qa_tester_p6(self):
        text = "QA Engineer for automation testing team."
        priority, role = _classify_post(text)
        assert priority == 6
        assert role == "software_tester_qa"

    def test_nodejs_p4(self):
        text = "Node.js Developer for backend API services."
        priority, role = _classify_post(text)
        assert priority == 4
        assert role == "full_stack_developer"

    def test_react_native_p7(self):
        text = "React Native developer for mobile app project."
        priority, role = _classify_post(text)
        assert priority == 7
        assert role == "react_native_developer"

    def test_excludes_ios_mobile(self):
        text = "iOS Developer for our mobile app team."
        priority, _ = _classify_post(text)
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

    def test_rag_false_positive_storage(self):
        text = "Python developer needed for cloud storage solutions. Send resume."
        priority, role = _classify_post(text)
        assert role != "ai_ml_engineer"

    def test_rag_false_positive_coverage(self):
        text = "Full stack developer with good test coverage. Share resume."
        priority, role = _classify_post(text)
        assert role != "ai_ml_engineer"

    def test_rag_true_positive(self):
        text = "Hiring engineer to build RAG pipeline with LangChain."
        priority, role = _classify_post(text)
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_llm_false_positive_enrollment(self):
        text = "Backend developer for enrollment management system."
        priority, role = _classify_post(text)
        assert role != "ai_ml_engineer"

    def test_llm_true_positive(self):
        text = "Need developer to fine-tune LLM models for chatbot."
        priority, role = _classify_post(text)
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_nlp_false_positive_online(self):
        text = "Frontend developer for online platform. Share resume."
        priority, role = _classify_post(text)
        assert role != "ai_ml_engineer"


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

    def test_india_query_count(self):
        assert 30 <= len(INDIA_QUERIES) <= 45, f"Expected 30-45 India queries, got {len(INDIA_QUERIES)}"

    def test_global_query_count(self):
        assert 40 <= len(GLOBAL_QUERIES) <= 60, f"Expected 40-60 Global queries, got {len(GLOBAL_QUERIES)}"

    def test_india_and_global_queries_exist(self):
        assert len(INDIA_QUERIES) > 0
        assert len(GLOBAL_QUERIES) > 0

    def test_india_queries_have_india(self):
        for q in INDIA_QUERIES:
            assert "india" in q.lower(), f"India query missing India: {q}"

    def test_global_queries_no_india(self):
        for q in GLOBAL_QUERIES:
            assert "india" not in q.lower(), f"Global query has India: {q}"

    def test_all_india_queries_are_strings(self):
        for q in INDIA_QUERIES:
            assert isinstance(q, str) and len(q) > 10

    def test_all_global_queries_are_strings(self):
        for q in GLOBAL_QUERIES:
            assert isinstance(q, str) and len(q) > 10

    def test_no_duplicate_india_queries(self):
        assert len(set(INDIA_QUERIES)) == len(INDIA_QUERIES)

    def test_no_duplicate_global_queries(self):
        assert len(set(GLOBAL_QUERIES)) == len(GLOBAL_QUERIES)

    def test_global_mode_toggle(self):
        import os
        os.environ["GLOBAL_MODE"] = "true"
        queries, is_global = _get_active_queries()
        assert is_global is True
        assert queries is GLOBAL_QUERIES
        os.environ["GLOBAL_MODE"] = "false"
        queries, is_global = _get_active_queries()
        assert is_global is False
        assert queries is INDIA_QUERIES
        del os.environ["GLOBAL_MODE"]

    def test_default_mode_is_india(self):
        import os
        os.environ.pop("GLOBAL_MODE", None)
        queries, is_global = _get_active_queries()
        assert is_global is False
        assert queries is INDIA_QUERIES

    def test_detects_distributed(self):
        assert _is_remote_or_freelance("Join our distributed team as AI engineer")

    def test_detects_hybrid_remote(self):
        assert _is_remote_or_freelance("Hybrid remote position for ML engineer")

    def test_detects_location_independent(self):
        assert _is_remote_or_freelance("Location independent role for backend dev")

    def test_detects_freelancer(self):
        assert _is_remote_or_freelance("Need a freelancer for Python project")

    def test_detects_contractor(self):
        assert _is_remote_or_freelance("Looking for contractor to build AI pipeline")

    def test_rejects_office_only_post(self):
        assert not _is_remote_or_freelance("Hiring AI engineer at our Mumbai office, full time onsite role")

    def test_rejects_no_work_type_mentioned(self):
        assert not _is_remote_or_freelance("We need a senior Python developer with 5 years experience")


class TestEmailEdgeCases:
    def test_valid_subdomain_email(self):
        assert _is_valid_email("hire@jobs.company.com")

    def test_valid_plus_email(self):
        assert _is_valid_email("user+tag@company.com")

    def test_valid_dots_in_local(self):
        assert _is_valid_email("first.last@company.com")

    def test_rejects_tempmail(self):
        assert not _is_valid_email("user@tempmail.com")

    def test_rejects_yopmail(self):
        assert not _is_valid_email("user@yopmail.com")

    def test_rejects_github_domain(self):
        assert not _is_valid_email("user@github.com")

    def test_rejects_svg_extension(self):
        assert not _is_valid_email("icon@logo.svg")

    def test_rejects_css_extension(self):
        assert not _is_valid_email("style@theme.css")

    def test_rejects_newsletter_prefix(self):
        assert not _is_valid_email("newsletter@company.com")

    def test_rejects_abuse_prefix(self):
        assert not _is_valid_email("abuse@company.com")

    def test_extracts_from_messy_text(self):
        text = "DM me or mail at careers@startup.io, cc:  JOBS@startup.io for the role"
        result = _extract_emails_from_text(text)
        assert "careers@startup.io" in result
        assert "jobs@startup.io" in result

    def test_handles_email_in_parentheses(self):
        text = "Contact us (apply@techco.com) for opportunities"
        result = _extract_emails_from_text(text)
        assert "apply@techco.com" in result

    def test_handles_email_after_colon(self):
        text = "Email: talent@company.in"
        result = _extract_emails_from_text(text)
        assert "talent@company.in" in result


class TestClassificationEdgeCases:
    def test_llm_is_p1(self):
        priority, role = _classify_post("Building LLM products, need an engineer")
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_rag_is_p1(self):
        priority, role = _classify_post("Need engineer for RAG pipeline development")
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_langchain_is_p1(self):
        priority, role = _classify_post("Hiring developer with LangChain experience")
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_pytorch_is_p1(self):
        priority, role = _classify_post("Looking for PyTorch engineer for vision model")
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_huggingface_is_p1(self):
        priority, role = _classify_post("Need HuggingFace fine-tuning expert")
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_agentic_ai_is_p1(self):
        priority, role = _classify_post("Building agentic AI systems, hiring now")
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_flask_p2(self):
        priority, role = _classify_post("Flask developer needed for REST API project")
        assert priority == 2
        assert role == "python_developer"

    def test_api_developer_p5(self):
        priority, role = _classify_post("API developer needed for backend services")
        assert priority == 5
        assert role == "software_engineer"

    def test_sre_p3(self):
        priority, role = _classify_post("Hiring SRE for production reliability")
        assert priority == 3
        assert role == "cloud_devops_engineer"

    def test_fullstack_p4(self):
        priority, role = _classify_post("Fullstack developer needed for product team")
        assert priority == 4
        assert role == "full_stack_developer"

    def test_etl_developer_p5(self):
        priority, role = _classify_post("ETL developer with Airflow experience needed")
        assert priority == 5
        assert role == "data_engineer"

    def test_react_developer_p8(self):
        priority, role = _classify_post("React developer for our frontend team")
        assert priority == 8
        assert role == "frontend_developer"

    def test_angular_developer_p8(self):
        priority, role = _classify_post("Angular developer for web application")
        assert priority == 8
        assert role == "frontend_developer"

    def test_excludes_seo_specialist(self):
        priority, _ = _classify_post("SEO specialist needed for marketing team")
        assert priority == 0

    def test_excludes_sales_executive(self):
        priority, _ = _classify_post("Sales executive for enterprise segment")
        assert priority == 0

    def test_ai_priority_over_devops(self):
        priority, role = _classify_post("AI engineer to build MLOps DevOps pipeline")
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_python_priority_over_fullstack(self):
        priority, role = _classify_post("Python developer fullstack engineer role")
        assert priority == 2
        assert role == "python_developer"

    def test_selenium_tester_p6(self):
        priority, role = _classify_post("Selenium automation tester for QA team")
        assert priority == 6
        assert role == "software_tester_qa"

    def test_playwright_tester_p6(self):
        priority, role = _classify_post("Playwright automation tester needed")
        assert priority == 6
        assert role == "software_tester_qa"

    def test_data_warehouse_p5(self):
        priority, role = _classify_post("Data warehouse engineer for analytics platform")
        assert priority == 5
        assert role == "data_engineer"

    def test_data_analyst_p1(self):
        priority, role = _classify_post("Data analyst for business intelligence")
        assert priority == 1
        assert role == "ai_ml_engineer"

    def test_react_native_app_dev_p7(self):
        priority, role = _classify_post("React Native app developer for mobile platform")
        assert priority == 7
        assert role == "react_native_developer"

    def test_html_css_frontend_p8(self):
        priority, role = _classify_post("HTML developer with CSS skills for web portal")
        assert priority == 8
        assert role == "frontend_developer"

    def test_excludes_content_writer(self):
        priority, _ = _classify_post("Content writer for tech blog")
        assert priority == 0


class TestCompanyEdgeCases:
    def test_extracts_company_with_organization_prefix(self):
        text = "Organization: Accenture Labs, working on AI"
        company = _extract_company_from_text(text)
        assert company == "Accenture Labs"

    def test_rejects_long_company(self):
        text = "working at " + "A" * 55
        company = _extract_company_from_text(text)
        assert company == ""

    def test_rejects_short_company(self):
        text = "working at AB"
        company = _extract_company_from_text(text)
        assert company == ""


class TestPosterNameEdgeCases:
    def test_ignores_all_lowercase(self):
        text = "looking for talent\nhiring now\nsend resume"
        name = _extract_poster_name(text)
        assert name == ""

    def test_ignores_single_word(self):
        text = "Recruiter\nHiring for AI role"
        name = _extract_poster_name(text)
        assert name == ""

    def test_extracts_four_part_name(self):
        text = "Syed Mohammed Ali Khan\n3rd+\nRecruiter"
        name = _extract_poster_name(text)
        assert name == "Syed Mohammed Ali Khan"

    def test_ignores_five_part_string(self):
        text = "One Two Three Four Five\nRecruiter at TCS"
        name = _extract_poster_name(text)
        assert name == ""
