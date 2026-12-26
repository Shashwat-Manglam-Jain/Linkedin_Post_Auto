document.getElementById("backBtn").addEventListener("click", () => window.close());

const GLOBAL_QUERIES = [
  // AI/ML (4)
  '"AI engineer" OR "ML engineer" "send your resume" OR "drop your resume" OR "share your resume" "@gmail.com" OR "@outlook.com" OR "@yahoo.com"',
  '"machine learning" OR "deep learning" "urgently hiring" OR "immediate requirement" "send resume to" OR "mail your resume"',
  '"GenAI" OR "generative AI" OR "LLM" "looking for" OR "we are hiring" "resume to" OR "cv to" OR "email at"',
  '"artificial intelligence" OR "NLP" "experience" "send resume" OR "share CV" OR "drop resume" "years"',
  // Data Science (3)
  '"data scientist" "send your resume" OR "drop your resume" OR "share your resume" "@gmail.com" OR "@outlook.com"',
  '"data analyst" OR "data analytics" "urgently hiring" OR "immediate" "send resume to" OR "mail your resume"',
  '"data science" "looking for" OR "we are hiring" "experience" "resume to" OR "email at" "years"',
  // Data Engineering (2)
  '"data engineer" OR "ETL" "send your resume" OR "drop your resume" "experience" "@gmail.com" OR "@outlook.com"',
  '"data pipeline" OR "data engineer" "urgently hiring" OR "looking for" "send resume to" OR "mail your resume"',
  // Python (3)
  '"python developer" "send your resume" OR "drop your resume" OR "share your resume" "@gmail.com" OR "@outlook.com"',
  '"python" "backend" OR "developer" "urgently hiring" OR "immediate" "send resume to" OR "mail your resume"',
  '"python" "django" OR "fastapi" OR "flask" "looking for" OR "hiring" "resume to" OR "email at"',
  // DevOps (3)
  '"devops engineer" OR "cloud engineer" "send your resume" OR "drop your resume" "@gmail.com" OR "@outlook.com"',
  '"AWS" OR "azure" OR "GCP" "devops" OR "cloud" "urgently hiring" OR "immediate" "send resume to" OR "mail"',
  '"kubernetes" OR "docker" OR "terraform" "hiring" OR "looking for" "resume to" OR "email at" "experience"',
  // QA/Tester (2)
  '"QA engineer" OR "test engineer" "send your resume" OR "drop your resume" "@gmail.com" OR "@outlook.com"',
  '"automation testing" OR "selenium" OR "playwright" "hiring" OR "looking for" "send resume to" OR "email"',
  // Frontend (2)
  '"frontend developer" OR "react developer" "send your resume" OR "drop your resume" "@gmail.com" OR "@outlook.com"',
  '"react" OR "angular" OR "vue" "frontend" "hiring" OR "looking for" "send resume to" OR "email at"',
  // React Native (1)
  '"react native" OR "mobile developer" "send your resume" OR "drop your resume" "hiring" OR "looking for"',
  // Full Stack (3)
  '"full stack developer" OR "fullstack" "send your resume" OR "drop your resume" "@gmail.com" OR "@outlook.com"',
  '"MERN" OR "MEAN" OR "node.js" "hiring" OR "looking for" "send resume to" OR "mail your resume"',
  '"full stack" "experience" "looking for" OR "we are hiring" "resume to" OR "email at" "years"',
  // Software Engineer (2)
  '"software engineer" OR "software developer" "send your resume" OR "drop your resume" "@gmail.com" OR "@outlook.com"',
  '"software engineer" "experience" "urgently hiring" OR "immediate requirement" "send resume to" OR "email"',
];

const INDIA_QUERIES = [
  // Indore (5)
  '"AI" OR "ML" OR "python" Indore "hiring" OR "looking for" "send resume" OR "drop resume" OR "email"',
  '"python developer" OR "full stack" Indore "hiring" "send your resume" OR "mail your resume"',
  '"devops" OR "cloud" Indore "hiring" OR "looking for" "send resume" OR "email at"',
  '"data scientist" OR "data analyst" Indore "hiring" "send resume" OR "email"',
  '"software" OR "developer" Indore "hiring" OR "urgently" "resume to" OR "email at"',
  // Bhopal (5)
  '"AI" OR "ML" OR "python" Bhopal "hiring" OR "looking for" "send resume" OR "drop resume" OR "email"',
  '"python developer" OR "full stack" Bhopal "hiring" "send your resume" OR "mail your resume"',
  '"devops" OR "cloud" Bhopal "hiring" OR "looking for" "send resume" OR "email at"',
  '"data scientist" OR "data analyst" Bhopal "hiring" "send resume" OR "email"',
  '"software" OR "developer" Bhopal "hiring" OR "urgently" "resume to" OR "email at"',
  // All India (10)
  '"AI engineer" OR "ML engineer" India "send your resume" OR "drop your resume" "@gmail.com" OR "@outlook.com"',
  '"GenAI" OR "LLM" OR "deep learning" India "hiring" "send resume to" OR "mail your resume"',
  '"python developer" India "send your resume" OR "drop your resume" "@gmail.com" OR "@outlook.com"',
  '"data scientist" India "send your resume" OR "drop your resume" "experience" "years"',
  '"data engineer" OR "ETL" India "hiring" OR "looking for" "send resume to" OR "email at"',
  '"devops" OR "cloud engineer" India "send your resume" OR "drop your resume" "@gmail.com" OR "@outlook.com"',
  '"QA engineer" OR "test engineer" India "hiring" "send resume to" OR "mail your resume"',
  '"frontend" OR "react developer" India "hiring" "send your resume" OR "drop your resume"',
  '"react native" OR "mobile developer" India "hiring" "send resume to" OR "email at"',
  '"full stack" OR "MERN" India "send your resume" OR "drop your resume" "@gmail.com" OR "@outlook.com"',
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
      const dateRange = document.getElementById("dateRange").value;
      const url = buildLinkedInURL(q, dateRange);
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
  const dateRange = document.getElementById("dateRange").value;
  queries.forEach((q, i) => {
    setTimeout(() => chrome.tabs.create({ url: buildLinkedInURL(q, dateRange), active: false }), i * 1500);
  });
});

renderQueries();
