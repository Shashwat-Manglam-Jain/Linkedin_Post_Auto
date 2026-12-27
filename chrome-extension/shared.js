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
const GITHUB_PHONE_DB_PATH = "data/phone_contacts.json";

const ROLE_TITLES = {
  ai_ml_data_science: "AI/ML & Data Science Engineer",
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
  data_analytics: "Data Analyst / Business Intelligence",
};

const QUERY_ROLE_MAP = [
  { keywords: ["AI", "ML", "GenAI", "LLM", "machine learning", "deep learning", "artificial intelligence"], roles: ["ai_ml_data_science"] },
  { keywords: ["data scientist", "data science"], roles: ["ai_ml_data_science"] },
  { keywords: ["data analytics", "data analyst", "business analyst", "business intelligence", "power BI", "tableau", "reporting analyst", "SQL analyst"], roles: ["data_analytics", "ai_ml_data_science"] },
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

function getAppPassword() {
  return (typeof CONFIG !== "undefined" && CONFIG.APP_PASSWORD) ? CONFIG.APP_PASSWORD : null;
}

async function apiLogin() {
  const password = getAppPassword();
  if (!password) return null;
  const resp = await fetch(`${API_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  });
  if (!resp.ok) throw new Error(`Auth login failed: ${resp.status}`);
  const data = await resp.json();
  await chrome.storage.local.set({
    jwt_access: data.access_token,
    jwt_refresh: data.refresh_token,
    jwt_expires: Date.now() + (data.expires_in - 60) * 1000,
  });
  return data.access_token;
}

async function apiRefreshToken() {
  const stored = await chrome.storage.local.get("jwt_refresh");
  if (!stored.jwt_refresh) return apiLogin();
  try {
    const resp = await fetch(`${API_URL}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: stored.jwt_refresh }),
    });
    if (!resp.ok) return apiLogin();
    const data = await resp.json();
    await chrome.storage.local.set({
      jwt_access: data.access_token,
      jwt_expires: Date.now() + (data.expires_in - 60) * 1000,
    });
    return data.access_token;
  } catch {
    return apiLogin();
  }
}

async function getAuthToken() {
  if (!getAppPassword()) return null;
  const stored = await chrome.storage.local.get(["jwt_access", "jwt_expires"]);
  if (stored.jwt_access && stored.jwt_expires && Date.now() < stored.jwt_expires) {
    return stored.jwt_access;
  }
  return apiRefreshToken();
}

async function authFetch(url, opts = {}) {
  const token = await getAuthToken();
  if (token) {
    opts.headers = opts.headers || {};
    opts.headers["Authorization"] = `Bearer ${token}`;
  }
  let resp = await fetch(url, opts);
  if (resp.status === 401 && token) {
    const newToken = await apiLogin();
    if (newToken) {
      opts.headers["Authorization"] = `Bearer ${newToken}`;
      resp = await fetch(url, opts);
    }
  }
  return resp;
}

function buildLinkedInURL(query, dateRange) {
  const kw = encodeURIComponent(query);
  const dp = encodeURIComponent(dateRange || '"past-24h"');
  return `https://www.linkedin.com/search/results/content/?keywords=${kw}&datePosted=${dp}&origin=FACETED_SEARCH`;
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

async function fetchPhoneDB() {
  const token = getGitHubToken();
  const headers = { Accept: "application/vnd.github.v3+json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  try {
    const resp = await fetch(
      `https://api.github.com/repos/${GITHUB_REPO}/contents/${GITHUB_PHONE_DB_PATH}`,
      { headers }
    );
    if (resp.status === 404) return [];
    if (!resp.ok) throw new Error(`GitHub fetch failed: ${resp.status}`);
    const fileData = await resp.json();
    const decoded = decodeURIComponent(escape(atob(fileData.content.replace(/\n/g, ""))));
    return JSON.parse(decoded);
  } catch (e) {
    if (e.message.includes("404")) return [];
    throw e;
  }
}

async function pushPhoneDB(records) {
  const token = getGitHubToken();
  if (!token) throw new Error("No GitHub token in config.js");

  for (let attempt = 0; attempt < 3; attempt++) {
    let sha = null;
    try {
      const getResp = await fetch(
        `https://api.github.com/repos/${GITHUB_REPO}/contents/${GITHUB_PHONE_DB_PATH}`,
        { headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github.v3+json" } }
      );
      if (getResp.ok) {
        const fileData = await getResp.json();
        sha = fileData.sha;
      }
    } catch (_) {}

    const encoded = btoa(unescape(encodeURIComponent(JSON.stringify(records, null, 2))));
    const body = {
      message: "Update phone_contacts.json from extension",
      content: encoded,
    };
    if (sha) body.sha = sha;

    const putResp = await fetch(
      `https://api.github.com/repos/${GITHUB_REPO}/contents/${GITHUB_PHONE_DB_PATH}`,
      {
        method: "PUT",
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "application/vnd.github.v3+json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
      }
    );

    if (putResp.ok) return await putResp.json();
    if (putResp.status === 409 && attempt < 2) continue;
    throw new Error(`Push failed: ${putResp.status}`);
  }
}
