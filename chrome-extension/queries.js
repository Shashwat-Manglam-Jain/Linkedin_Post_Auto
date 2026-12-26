document.getElementById("backBtn").addEventListener("click", () => window.close());

const GLOBAL_QUERIES = [
  // AI/ML — US/UK/Canada/EU remote
  '"AI engineer" OR "ML engineer" "remote" "USA" OR "US" OR "United States" "send resume" OR "drop resume" OR "email"',
  '"machine learning" OR "deep learning" "remote" "UK" OR "Canada" OR "Europe" "hiring" "send resume" OR "email"',
  '"GenAI" OR "LLM" OR "generative AI" "remote" "USA" OR "United States" OR "Canada" "hiring" "resume" OR "email"',
  '"AI" OR "ML" "remote" "Australia" OR "Germany" OR "Netherlands" "hiring" "send resume" OR "email"',
  // Data Science — remote developed nations
  '"data scientist" "remote" "USA" OR "US" OR "United States" "hiring" "send resume" OR "drop resume" OR "email"',
  '"data scientist" OR "data analyst" "remote" "UK" OR "Canada" OR "Europe" "hiring" "resume" OR "email"',
  '"data analytics" OR "data science" "remote" "Australia" OR "Germany" OR "Singapore" "hiring" "resume" OR "email"',
  // Data Engineering
  '"data engineer" OR "ETL" "remote" "USA" OR "US" OR "Canada" "hiring" "send resume" OR "email"',
  '"data pipeline" OR "data engineer" "remote" "UK" OR "Europe" OR "Australia" "hiring" "resume" OR "email"',
  // Python
  '"python developer" "remote" "USA" OR "US" OR "United States" "hiring" "send resume" OR "drop resume" OR "email"',
  '"python" OR "django" OR "fastapi" "remote" "UK" OR "Canada" OR "Europe" "hiring" "resume" OR "email"',
  // DevOps / Cloud
  '"devops engineer" OR "cloud engineer" "remote" "USA" OR "US" OR "Canada" "hiring" "send resume" OR "email"',
  '"AWS" OR "azure" OR "kubernetes" "devops" "remote" "UK" OR "Europe" OR "Australia" "hiring" "resume" OR "email"',
  // QA / Testing
  '"QA engineer" OR "test engineer" "remote" "USA" OR "US" OR "Canada" "hiring" "send resume" OR "email"',
  '"automation testing" OR "selenium" "remote" "UK" OR "Europe" OR "Australia" "hiring" "resume" OR "email"',
  // Frontend
  '"frontend developer" OR "react developer" "remote" "USA" OR "US" OR "Canada" "hiring" "send resume" OR "email"',
  '"react" OR "angular" OR "vue" "frontend" "remote" "UK" OR "Europe" OR "Australia" "hiring" "resume" OR "email"',
  // React Native / Mobile
  '"react native" OR "mobile developer" "remote" "USA" OR "US" OR "UK" OR "Canada" "hiring" "resume" OR "email"',
  // Full Stack
  '"full stack developer" OR "fullstack" "remote" "USA" OR "US" OR "Canada" "hiring" "send resume" OR "email"',
  '"MERN" OR "node.js" OR "full stack" "remote" "UK" OR "Europe" OR "Australia" "hiring" "resume" OR "email"',
  // Software Engineer
  '"software engineer" "remote" "USA" OR "US" OR "United States" "hiring" "send resume" OR "drop resume" OR "email"',
  '"software engineer" OR "software developer" "remote" "UK" OR "Canada" OR "Europe" "hiring" "resume" OR "email"',
  // Broad remote — developed nations
  '"hiring" "remote" "USA" OR "US" "engineer" OR "developer" "send resume" OR "drop resume" OR "email"',
  '"hiring" "remote" "UK" OR "Canada" OR "Australia" "engineer" OR "developer" "send resume" OR "email"',
  '"hiring" "remote" "Germany" OR "Netherlands" OR "Singapore" OR "Japan" "developer" "resume" OR "email"',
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
