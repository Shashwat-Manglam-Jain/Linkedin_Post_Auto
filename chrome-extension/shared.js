function esc(str) {
  const d = document.createElement("div");
  d.textContent = str;
  return d.innerHTML;
}

function sanitize(str) {
  return String(str || "").replace(/[\r\n]/g, "");
}

const API_URL = "https://mail-resume.vercel.app";
const GITHUB_REPO = "Shashwat-Manglam-Jain/Linkedin_Post_Auto";
const GITHUB_DB_PATH = "data/sent_emails.json";
const GITHUB_DB_URL = `https://raw.githubusercontent.com/${GITHUB_REPO}/main/${GITHUB_DB_PATH}`;

const ROLE_TITLES = {
  ai_ml_data_science: "AI/ML & Data Science Engineer",
  data_scientist: "Data Scientist",
  python_developer: "Python Developer",
  cloud_devops_engineer: "DevOps Engineer",
  full_stack_developer: "Full-Stack Python Developer",
  backend_engineer: "Backend Developer",
  data_engineer: "Data Engineer",
  software_tester_qa: "QA Engineer",
  react_native_developer: "React Native Developer",
  frontend_developer: "Frontend Developer",
  software_engineer: "Software Engineer",
  seo_digital_marketing: "Digital Marketing Specialist",
};

const QUERY_ROLE_MAP = [
  { keywords: ["AI", "ML", "GenAI", "LLM", "machine learning", "deep learning", "artificial intelligence"], roles: ["ai_ml_data_science"] },
  { keywords: ["data scientist", "data science", "data analytics", "data analyst"], roles: ["data_scientist", "ai_ml_data_science"] },
  { keywords: ["data engineer", "ETL", "data pipeline"], roles: ["data_engineer", "python_developer"] },
  { keywords: ["python developer", "python engineer"], roles: ["python_developer"] },
  { keywords: ["django", "fastapi", "flask"], roles: ["python_developer", "backend_engineer"] },
  { keywords: ["devops", "cloud engineer", "SRE", "AWS", "azure", "kubernetes"], roles: ["cloud_devops_engineer"] },
  { keywords: ["QA", "tester", "selenium", "playwright", "automation test"], roles: ["software_tester_qa", "software_engineer"] },
  { keywords: ["frontend", "react developer", "angular", "vue", "HTML", "CSS"], roles: ["frontend_developer", "software_engineer"] },
  { keywords: ["react native", "mobile developer", "app developer"], roles: ["react_native_developer", "software_engineer"] },
  { keywords: ["full stack", "MERN", "node.js", "full-stack"], roles: ["full_stack_developer", "python_developer", "software_engineer"] },
];

function getRolesForQuery(queryText) {
  const lower = queryText.toLowerCase();
  for (const mapping of QUERY_ROLE_MAP) {
    for (const kw of mapping.keywords) {
      if (lower.includes(kw.toLowerCase())) return mapping.roles;
    }
  }
  return ["software_engineer"];
}

function getGitHubToken() {
  return (typeof CONFIG !== "undefined" && CONFIG.GITHUB_TOKEN && CONFIG.GITHUB_TOKEN !== "YOUR_GITHUB_PAT_HERE")
    ? CONFIG.GITHUB_TOKEN : null;
}

function buildLinkedInURL(query, dateRange) {
  const params = new URLSearchParams({
    keywords: query,
    datePosted: dateRange || '"past-24h"',
  });
  return `https://www.linkedin.com/search/results/content/?${params.toString()}`;
}

async function fetchGitHubDB() {
  const token = getGitHubToken();
  const headers = { Accept: "application/vnd.github.v3+json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const resp = await fetch(
    `https://api.github.com/repos/${GITHUB_REPO}/contents/${GITHUB_DB_PATH}`,
    { headers }
  );
  if (!resp.ok) throw new Error(`GitHub fetch failed: ${resp.status}`);
  const fileData = await resp.json();
  const decoded = decodeURIComponent(escape(atob(fileData.content.replace(/\n/g, ""))));
  const records = JSON.parse(decoded);
  if (!Array.isArray(records)) throw new Error("Invalid DB format");
  return records;
}

async function pushGitHubDB(records) {
  const token = getGitHubToken();
  if (!token) throw new Error("No GitHub token in config.js");

  for (let attempt = 0; attempt < 3; attempt++) {
    const getResp = await fetch(
      `https://api.github.com/repos/${GITHUB_REPO}/contents/${GITHUB_DB_PATH}`,
      { headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github.v3+json" } }
    );
    if (!getResp.ok) throw new Error(`GitHub GET failed: ${getResp.status}`);
    const fileData = await getResp.json();

    const encoded = btoa(unescape(encodeURIComponent(JSON.stringify(records, null, 2))));
    const putResp = await fetch(
      `https://api.github.com/repos/${GITHUB_REPO}/contents/${GITHUB_DB_PATH}`,
      {
        method: "PUT",
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/vnd.github.v3+json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: `Update sent_emails.json from extension`,
          content: encoded,
          sha: fileData.sha,
        }),
      }
    );

    if (putResp.ok) return await putResp.json();
    if (putResp.status === 409 && attempt < 2) continue;
    throw new Error(`Push failed: ${putResp.status}`);
  }
}
