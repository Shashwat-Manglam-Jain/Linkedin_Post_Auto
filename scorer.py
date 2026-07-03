import re

BIG_COMPANIES = {
    "google", "meta", "facebook", "amazon", "apple", "microsoft", "netflix",
    "uber", "lyft", "airbnb", "salesforce", "oracle", "ibm", "cisco", "intel",
    "qualcomm", "adobe", "vmware", "paypal", "twitter", "snap", "pinterest",
    "doordash", "instacart", "robinhood", "coinbase", "stripe", "spotify",
    "shopify", "atlassian", "slack", "zoom", "docusign", "snowflake",
    "palantir", "crowdstrike", "servicenow", "workday", "splunk", "mongodb",
    "elastic", "datadog", "cloudflare", "twilio", "hashicorp", "gitlab",
    "figma", "discord", "tiktok", "bytedance", "samsung", "sony", "dell",
    "hp", "lenovo", "ericsson", "nokia", "accenture", "deloitte", "pwc",
    "kpmg", "wipro", "infosys", "tcs", "cognizant", "capgemini", "jpmorgan",
    "goldman sachs", "morgan stanley", "visa", "mastercard", "openai",
    "anthropic", "sap", "siemens", "samsara", "1password", "agilebits",
    "nbcuniversal", "nbc", "mutual of omaha", "digitalocean", "leidos",
}


def is_big_company(company_name: str) -> bool:
    name_lower = company_name.lower().strip()
    return any(big in name_lower for big in BIG_COMPANIES)


STARTUP_INDICATORS = [
    "startup", "seed", "series a", "series b", "early stage",
    "founding", "co-founder", "yc ", "y combinator", "techstars",
    "small team", "fast-paced", "venture", "bootstrap",
]

REMOTE_FIRST_INDICATORS = [
    "remote-first", "remote first", "fully remote", "100% remote",
    "distributed team", "work from anywhere", "async",
]

INTERNATIONAL_LOCATIONS = [
    "europe", "european", "uk", "united kingdom", "london", "berlin",
    "amsterdam", "stockholm", "copenhagen", "dublin", "zurich",
    "singapore", "australia", "sydney", "melbourne", "toronto",
    "vancouver", "new zealand", "auckland", "dubai", "uae",
    "japan", "tokyo", "hong kong", "seoul", "canada",
    "ireland", "netherlands", "germany", "france", "sweden",
    "denmark", "finland", "norway", "switzerland", "spain",
    "portugal", "poland", "czech", "austria", "belgium",
]

INTERNATIONAL_TLDS = [
    ".co.uk", ".de", ".eu", ".com.au", ".sg", ".ca", ".nl",
    ".se", ".dk", ".fi", ".no", ".ch", ".fr", ".es", ".pt",
    ".ie", ".nz", ".jp", ".ae", ".at", ".be", ".pl",
]

PRIORITY_ROLES = {
    "backend_engineer", "frontend_engineer", "fullstack_developer",
    "software_engineer",
}

URGENCY_KEYWORDS = [
    "urgently hiring", "immediate start", "asap", "fast-growing",
    "expanding team", "hiring now", "multiple openings", "urgent",
    "immediate availability", "quick hire",
]


def score_company(job: dict) -> float:
    score = 0.0
    title_lower = job.get("title", "").lower()
    desc_lower = job.get("description", "")[:1000].lower()
    location_lower = job.get("location", "").lower()
    combined = f"{title_lower} {desc_lower} {location_lower}"

    if job.get("posted_at"):
        score += 0.15

    for kw in STARTUP_INDICATORS:
        if kw in combined:
            score += 0.2
            break

    for kw in REMOTE_FIRST_INDICATORS:
        if kw in combined:
            score += 0.15
            break

    if job.get("salary_min") or job.get("salary_max"):
        score += 0.1

    tags = job.get("tags", [])
    if len(tags) >= 3:
        score += 0.05

    if job.get("company_url"):
        score += 0.05

    # Software dev role priority
    if job.get("role_key") in PRIORITY_ROLES:
        score += 0.2

    # International company boost
    if any(loc in location_lower for loc in INTERNATIONAL_LOCATIONS):
        score += 0.25
    elif any(loc in combined for loc in INTERNATIONAL_LOCATIONS):
        score += 0.15

    # International TLD boost
    company_url = job.get("company_url", "").lower()
    if any(tld in company_url for tld in INTERNATIONAL_TLDS):
        score += 0.1

    # Hiring urgency signals
    for kw in URGENCY_KEYWORDS:
        if kw in combined:
            score += 0.15
            break

    # Has direct apply URL (ATS page) — higher chance of successful apply
    url = job.get("url", "").lower()
    if any(ats in url for ats in [
        "greenhouse.io", "lever.co", "workable.com", "ashbyhq.com",
        "smartrecruiters.com",
    ]):
        score += 0.1

    return min(score, 1.0)
