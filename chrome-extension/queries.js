document.getElementById("backBtn").addEventListener("click", () => window.close());

const GLOBAL_QUERIES = [
  // ── USA remote ────────────────────────────────
  'hiring "AI engineer" remote USA "send resume"',
  'hiring "machine learning" remote USA "drop resume"',
  'hiring "data scientist" remote USA "send resume"',
  'hiring "python developer" remote USA "send resume"',
  'hiring "devops engineer" remote USA "send resume"',
  'hiring "full stack developer" remote USA "send resume"',
  'hiring "software engineer" remote USA "send resume"',
  'hiring "frontend developer" remote USA "send resume"',
  // ── UK remote ─────────────────────────────────
  'hiring "AI engineer" remote UK "send resume"',
  'hiring "data scientist" remote UK "send resume"',
  'hiring "python developer" remote UK "send resume"',
  'hiring "software engineer" remote UK "send resume"',
  // ── Canada remote ─────────────────────────────
  'hiring "AI engineer" remote Canada "send resume"',
  'hiring "data scientist" remote Canada "send resume"',
  'hiring "python developer" remote Canada "send resume"',
  'hiring "software engineer" remote Canada "send resume"',
  // ── Australia / Europe remote ─────────────────
  'hiring "AI engineer" remote Australia "send resume"',
  'hiring "software engineer" remote Australia "send resume"',
  'hiring "data scientist" remote Germany "send resume"',
  'hiring "python developer" remote Europe "send resume"',
  // ── Broad developed nations ───────────────────
  'hiring "GenAI" OR "LLM" remote USA "send resume"',
  'hiring "react native" remote USA OR UK "send resume"',
  'hiring "QA engineer" remote USA OR Canada "send resume"',
  'hiring "data engineer" remote USA OR UK "send resume"',
  'hiring "cloud engineer" remote USA OR Canada "send resume"',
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
