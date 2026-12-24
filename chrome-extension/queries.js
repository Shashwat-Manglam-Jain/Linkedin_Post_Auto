document.getElementById("backBtn").addEventListener("click", () => window.close());

const GLOBAL_QUERIES = [
  // AI/ML (4)
  'hiring AI engineer remote "send resume" OR "email" OR "drop resume"',
  'hiring machine learning engineer remote "share resume" OR "email" OR "apply"',
  'GenAI developer remote hiring "send resume" OR "email" OR "looking for"',
  'LLM engineer remote hiring "share resume" OR "email" OR "drop CV"',
  // Data Science (3)
  'hiring data scientist remote "send resume" OR "email" OR "share resume"',
  'data analyst remote hiring "email" OR "send resume" OR "looking for"',
  'data analytics remote hiring "share resume" OR "email" OR "apply"',
  // Data Engineering (2)
  'hiring data engineer remote "email" OR "send resume" OR "share CV"',
  'ETL developer remote hiring "email" OR "send resume" OR "data pipeline"',
  // Python (3)
  'hiring python developer remote "email" OR "send resume" OR "drop CV"',
  'python backend developer remote "email" OR "send resume" OR "looking for"',
  'python engineer remote hiring "share resume" OR "email" OR "apply"',
  // Django/FastAPI (2)
  'hiring django developer remote "email" OR "send resume" OR "backend"',
  'fastapi developer remote hiring "email" OR "send resume" OR "looking for"',
  // DevOps (3)
  'hiring devops engineer remote "email" OR "send resume" OR "cloud"',
  'cloud engineer remote hiring "email" OR "send resume" OR "AWS" OR "azure"',
  'SRE engineer remote hiring "email" OR "send resume" OR "kubernetes"',
  // QA/Tester (3)
  'hiring QA engineer remote "email" OR "send resume" OR "selenium"',
  'automation tester remote hiring "email" OR "send resume" OR "playwright"',
  'software tester remote hiring "email" OR "send resume" OR "testing"',
  // Frontend (3)
  'hiring frontend developer remote "email" OR "send resume" OR "react"',
  'react developer remote hiring "email" OR "send resume" OR "angular"',
  'frontend engineer remote hiring "email" OR "send resume" OR "vue" OR "HTML"',
  // React Native (2)
  'hiring react native developer remote "email" OR "send resume" OR "mobile"',
  'mobile app developer remote hiring "email" OR "send resume" OR "react native"',
  // Full Stack (3)
  'hiring full stack developer remote "email" OR "send resume" OR "node"',
  'MERN stack developer remote hiring "email" OR "send resume" OR "looking for"',
  'full stack engineer remote hiring "email" OR "send resume" OR "backend"',
  // Broad (2)
  'hiring software developer remote "send resume" OR "email" OR "apply"',
  'hiring software engineer remote "share resume" OR "email" OR "looking for"',
];

const INDIA_QUERIES = [
  // Indore (5)
  'hiring AI engineer Indore "send resume" OR "email" OR "apply"',
  'hiring python developer Indore "email" OR "send resume" OR "looking for"',
  'hiring full stack developer Indore "email" OR "send resume" OR "node"',
  'hiring devops engineer Indore "email" OR "send resume" OR "cloud"',
  'hiring data scientist Indore "email" OR "send resume" OR "share resume"',
  // Bhopal (5)
  'hiring AI engineer Bhopal "send resume" OR "email" OR "apply"',
  'hiring python developer Bhopal "email" OR "send resume" OR "looking for"',
  'hiring full stack developer Bhopal "email" OR "send resume" OR "node"',
  'hiring devops engineer Bhopal "email" OR "send resume" OR "cloud"',
  'hiring data scientist Bhopal "email" OR "send resume" OR "share resume"',
  // All India (10)
  'hiring AI engineer India "send resume" OR "email" OR "drop resume"',
  'GenAI developer India hiring "send resume" OR "email" OR "looking for"',
  'hiring python developer India "email" OR "send resume" OR "drop CV"',
  'hiring data scientist India "email" OR "send resume" OR "share resume"',
  'hiring data engineer India "email" OR "send resume" OR "share CV"',
  'hiring devops engineer India "email" OR "send resume" OR "cloud"',
  'hiring QA tester India "email" OR "send resume" OR "selenium"',
  'hiring frontend developer India "email" OR "send resume" OR "react"',
  'hiring react native developer India "email" OR "send resume" OR "mobile"',
  'hiring full stack developer India "email" OR "send resume" OR "node"',
];

function getRegionLabel(query, group) {
  if (group === "global") return "Global";
  const lower = query.toLowerCase();
  if (lower.includes("indore")) return "Indore";
  if (lower.includes("bhopal")) return "Bhopal";
  return "India";
}

let activeTab = "global";

function renderQueries() {
  const queries = activeTab === "global" ? GLOBAL_QUERIES : INDIA_QUERIES;
  const list = document.getElementById("queryList");
  list.innerHTML = "";

  queries.forEach((q, i) => {
    const roles = getRolesForQuery(q);
    const region = getRegionLabel(q, activeTab);
    const roleTags = roles.map((r) => `<span class="role-tag">${esc(ROLE_TITLES[r] || r)}</span>`).join("");

    const item = document.createElement("div");
    item.className = "query-item";
    item.innerHTML = `
      <span class="q-num">${i + 1}</span>
      <div class="q-body">
        <div class="q-text">${esc(q)}</div>
        <div class="q-meta">
          <span class="region-tag ${region.toLowerCase()}">${region}</span>
          ${roleTags}
        </div>
      </div>
      <button class="q-open">Open</button>
    `;

    item.querySelector(".q-open").addEventListener("click", () => {
      const url = buildLinkedInURL(q);
      chrome.tabs.create({ url });
    });

    list.appendChild(item);
  });

  document.getElementById("queryCount").textContent = `${queries.length} queries`;
}

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    activeTab = btn.dataset.tab;
    renderQueries();
  });
});

document.getElementById("openAllBtn").addEventListener("click", () => {
  const queries = activeTab === "global" ? GLOBAL_QUERIES : INDIA_QUERIES;
  queries.forEach((q, i) => {
    setTimeout(() => chrome.tabs.create({ url: buildLinkedInURL(q), active: false }), i * 1500);
  });
});

renderQueries();
