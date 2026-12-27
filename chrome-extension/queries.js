document.getElementById("backBtn").addEventListener("click", () => window.close());

// LinkedIn geo URNs for developed nations (kept for future use — post search doesn't support geo filter yet)
const DEVELOPED_GEO_URNS = [
  // North America
  "103644278",  // USA
  "101174742",  // Canada
  // Europe
  "101165590",  // UK
  "101282230",  // Germany
  "102257491",  // France
  "102890719",  // Netherlands
  "106693272",  // Switzerland
  "100025096",  // EU
  "105117694",  // Ireland
  "100456513",  // Sweden
  "103883259",  // Norway
  "104514075",  // Denmark
  "100364837",  // Finland
  "103350119",  // Belgium
  "104738515",  // Israel
  "106155005",  // Spain
  "103747862",  // Italy
  "100364199",  // Portugal
  "101464403",  // Austria
  "105646813",  // Singapore
  "104514572",  // Poland
  "101937825",  // Czech Republic
  "103963077",  // Luxembourg
  // Asia-Pacific
  "102095887",  // Japan
  "104187078",  // South Korea
  "101452733",  // Australia
  "104042105",  // New Zealand
  "102454443",  // Hong Kong
  "104187318",  // Taiwan
  // Middle East
  "104305776",  // UAE
  "100459316",  // Qatar
  "104801627",  // Saudi Arabia
  "101728296",  // Kuwait
  "105386060",  // Bahrain
];

const GLOBAL_TILES = [
  {
    title: "AI / ML / GenAI / Data Science",
    roles: ["ai_ml_data_science"],
    queries: [
      '#hiring "AI engineer" OR "machine learning" OR "data scientist" remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" LLM OR NLP OR "deep learning" remote OR WFH',
      '#hiring GenAI OR "computer vision" OR "prompt engineer" remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" ChatGPT OR "LLM engineer" OR "data science" remote OR WFH',
    ],
  },
  {
    title: "Data Analytics / BI",
    roles: ["data_analytics", "ai_ml_data_science"],
    queries: [
      '#hiring "data analyst" OR "data analytics" OR "business analyst" remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" "data analytics" OR "power BI" OR tableau remote OR WFH',
      '#hiring "business intelligence" OR "SQL analyst" OR "reporting analyst" remote "send your resume to" OR "email me"',
    ],
  },
  {
    title: "Python / Backend",
    roles: ["python_developer", "backend_engineer"],
    queries: [
      '#hiring "python developer" OR django OR fastapi remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" python OR flask developer remote OR WFH',
      '#hiring "backend developer" OR "backend engineer" OR API remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" backend OR microservices OR REST remote OR WFH',
    ],
  },
  {
    title: "Full Stack / MERN / Node",
    roles: ["full_stack_developer", "software_engineer"],
    queries: [
      '#hiring "full stack" OR MERN OR "node.js developer" remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" fullstack OR "full stack engineer" remote OR WFH',
      '#hiring startup OR "founding engineer" "full stack" remote "send your resume to" OR "email me"',
    ],
  },
  {
    title: "DevOps / Cloud / SRE",
    roles: ["cloud_devops_engineer"],
    queries: [
      '#hiring devops OR "cloud engineer" OR AWS OR kubernetes remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" SRE OR terraform OR docker remote OR WFH',
      '#hiring azure OR GCP OR "cloud architect" OR ansible remote "send your resume to" OR "email me"',
    ],
  },
  {
    title: "Frontend / React / Angular",
    roles: ["frontend_developer", "software_engineer"],
    queries: [
      '#hiring "frontend developer" OR "react developer" OR angular remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" frontend OR vue OR "UI developer" remote OR WFH',
      '#hiring "react native" OR "mobile developer" OR flutter remote "send your resume to" OR "email me"',
    ],
  },
  {
    title: "React Native / Mobile",
    roles: ["react_native_developer", "software_engineer"],
    queries: [
      '#hiring "react native" OR flutter OR "mobile developer" remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" iOS OR android OR "app developer" remote OR WFH',
      '#hiring "mobile app" OR "cross platform" OR swift remote "send your resume to" OR "email me"',
    ],
  },
  {
    title: "Data Engineer / ETL",
    roles: ["data_engineer", "python_developer"],
    queries: [
      '#hiring "data engineer" OR ETL OR spark OR "data pipeline" remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" "data engineering" OR airflow OR snowflake remote OR WFH',
      '#hiring "big data" OR kafka OR databricks remote "send your resume to" OR "email me"',
    ],
  },
  {
    title: "QA / Testing / Automation",
    roles: ["software_tester_qa", "software_engineer"],
    queries: [
      '#hiring "test engineer" OR SDET OR "quality assurance" OR selenium remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" QA OR "automation testing" OR playwright remote OR WFH',
      '#hiring "test automation" OR cypress OR "manual testing" remote "send your resume to" OR "email me"',
    ],
  },
  {
    title: "Software Engineer / Freelance",
    roles: ["software_engineer", "full_stack_developer"],
    queries: [
      '#hiring "software engineer" OR "software developer" remote "send your resume to" OR "email me"',
      '"we are hiring" OR "join my team" developer OR engineer remote OR freelance',
      '#hiring freelance OR contract OR C2C developer OR engineer remote "send your resume to" OR "email me"',
      '"looking for" OR "need a" freelancer OR contractor developer remote "years experience"',
    ],
  },
];

const INDIA_TILES = [
  {
    title: "AI / ML / Data Science",
    region: "India",
    roles: ["ai_ml_data_science"],
    queries: [
      '#hiring "AI engineer" OR "machine learning" OR "data scientist" India "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" LLM OR NLP OR "data science" India "years experience"',
      '#hiring GenAI OR "computer vision" OR "prompt engineer" India "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" ChatGPT OR "deep learning" OR OCR India "years experience"',
    ],
  },
  {
    title: "Data Analytics / BI",
    region: "India",
    roles: ["data_analytics", "ai_ml_data_science"],
    queries: [
      '#hiring "data analyst" OR "data analytics" OR "business analyst" India "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" "data analytics" OR "power BI" OR tableau India "years experience"',
    ],
  },
  {
    title: "Python / Full Stack / Backend",
    region: "India",
    roles: ["python_developer", "full_stack_developer", "backend_engineer"],
    queries: [
      '#hiring python OR django OR fastapi India "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" "python developer" OR "backend developer" India "years experience"',
      '#hiring "full stack" OR MERN OR node.js India "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" fullstack OR "full stack engineer" India "years experience"',
    ],
  },
  {
    title: "DevOps / Cloud / QA",
    region: "India",
    roles: ["cloud_devops_engineer", "software_tester_qa"],
    queries: [
      '#hiring devops OR "cloud engineer" OR AWS OR kubernetes India "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" terraform OR docker OR azure India "years experience"',
      '#hiring QA OR "test engineer" OR SDET OR selenium India "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" "automation testing" OR playwright India "years experience"',
    ],
  },
  {
    title: "Frontend / Mobile / Software",
    region: "India",
    roles: ["frontend_developer", "react_native_developer", "software_engineer"],
    queries: [
      '#hiring frontend OR react OR angular OR "react native" India "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" "software engineer" OR mobile OR flutter India "years experience"',
      '#hiring "data engineer" OR ETL OR spark OR airflow India "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" "software developer" OR "data pipeline" India "years experience"',
    ],
  },
  {
    title: "Indore / Bhopal",
    region: "Indore",
    roles: ["ai_ml_data_science", "python_developer", "full_stack_developer", "software_engineer"],
    queries: [
      '#hiring developer OR engineer Indore OR Bhopal "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" python OR AI OR "full stack" Indore OR Bhopal',
      '#hiring "software engineer" OR devops OR frontend Indore OR Bhopal "send your resume to" OR "email me"',
      '"we are hiring" OR "immediate joiner" react OR QA OR "data engineer" Indore OR Bhopal',
    ],
  },
];

let activeTab = "global";

function getDateRange() {
  return document.getElementById("dateRange").value;
}

function buildGlobalURL(query) {
  const kw = encodeURIComponent(query);
  const dp = encodeURIComponent(getDateRange());
  return `https://www.linkedin.com/search/results/content/?keywords=${kw}&datePosted=${dp}&origin=FACETED_SEARCH`;
}

function buildIndiaURL(query) {
  const kw = encodeURIComponent(query);
  const dp = encodeURIComponent(getDateRange());
  return `https://www.linkedin.com/search/results/content/?keywords=${kw}&datePosted=${dp}&origin=FACETED_SEARCH`;
}

function renderTiles() {
  const tiles = activeTab === "global" ? GLOBAL_TILES : INDIA_TILES;
  const list = document.getElementById("queryList");
  list.innerHTML = "";

  let globalIdx = 0;

  tiles.forEach((tile) => {
    const el = document.createElement("div");
    el.className = "tile";

    const roleTags = tile.roles.map((r) => `<span class="role-tag">${esc(ROLE_TITLES[r] || r)}</span>`).join("");
    const regionTag = tile.region
      ? `<span class="region-tag ${tile.region.toLowerCase()}">${tile.region}</span>`
      : activeTab === "global" ? '<span class="region-tag global">Remote</span>' : '';

    let queryRows = "";
    tile.queries.forEach((q, i) => {
      globalIdx++;
      queryRows += `
        <div class="q-row">
          <span class="q-num">${globalIdx}</span>
          <span class="q-text">${esc(q)}</span>
          <button class="q-open" data-qi="${i}">Open</button>
        </div>`;
    });

    el.innerHTML = `
      <div class="tile-header">
        <span class="tile-title">${esc(tile.title)}</span>
        <span class="tile-count">${tile.queries.length}</span>
      </div>
      <div class="tile-roles">${regionTag}${roleTags}</div>
      <div class="tile-queries">${queryRows}</div>
      <button class="tile-open-all">Open All ${tile.queries.length}</button>
    `;

    el.querySelectorAll(".q-open").forEach((btn) => {
      btn.addEventListener("click", () => {
        const q = tile.queries[parseInt(btn.dataset.qi)];
        const url = activeTab === "global" ? buildGlobalURL(q) : buildIndiaURL(q);
        chrome.tabs.create({ url });
      });
    });

    el.querySelector(".tile-open-all").addEventListener("click", () => {
      tile.queries.forEach((q, i) => {
        const url = activeTab === "global" ? buildGlobalURL(q) : buildIndiaURL(q);
        setTimeout(() => chrome.tabs.create({ url, active: false }), i * 1500);
      });
    });

    list.appendChild(el);
  });
}

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    activeTab = btn.dataset.tab;
    renderTiles();
  });
});

document.getElementById("openAllBtn").addEventListener("click", () => {
  const tiles = activeTab === "global" ? GLOBAL_TILES : INDIA_TILES;
  let delay = 0;
  tiles.forEach((tile) => {
    tile.queries.forEach((q) => {
      const url = activeTab === "global" ? buildGlobalURL(q) : buildIndiaURL(q);
      setTimeout(() => chrome.tabs.create({ url, active: false }), delay);
      delay += 1500;
    });
  });
});

renderTiles();
