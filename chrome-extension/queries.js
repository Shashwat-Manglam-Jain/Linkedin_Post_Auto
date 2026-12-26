document.getElementById("backBtn").addEventListener("click", () => window.close());

// LinkedIn geo URNs for developed nations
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
    roles: ["ai_ml_data_science", "data_scientist"],
    queries: [
      '#hiring AI OR ML OR "data scientist" OR GenAI remote OR WFH OR freelance "send resume" OR "drop resume" OR "email at"',
      '#hiring "machine learning" OR LLM OR NLP OR "deep learning" remote OR "work from home" OR contract "resume" OR "cv to"',
    ],
  },
  {
    title: "Python / Backend",
    roles: ["python_developer"],
    queries: [
      '#hiring python OR django OR fastapi developer remote OR WFH OR freelance "send resume" OR "drop resume" OR "email at"',
      '#hiring "python developer" OR "backend developer" remote OR "work from home" OR contract "resume" OR "cv to"',
    ],
  },
  {
    title: "Full Stack / MERN / Node",
    roles: ["full_stack_developer", "software_engineer"],
    queries: [
      '#hiring "full stack" OR MERN OR node.js developer remote OR WFH OR freelance "send resume" OR "drop resume" OR "email at"',
      '#hiring fullstack OR "full stack engineer" remote OR "work from home" OR contract "resume" OR "cv to"',
    ],
  },
  {
    title: "DevOps / Cloud / SRE",
    roles: ["cloud_devops_engineer"],
    queries: [
      '#hiring devops OR "cloud engineer" OR AWS OR azure remote OR WFH OR freelance "send resume" OR "drop resume" OR "email at"',
      '#hiring SRE OR kubernetes OR terraform OR docker remote OR "work from home" OR contract "resume" OR "cv to"',
    ],
  },
  {
    title: "Frontend / React / Angular",
    roles: ["frontend_developer", "software_engineer"],
    queries: [
      '#hiring frontend OR react OR angular OR vue developer remote OR WFH OR freelance "send resume" OR "drop resume" OR "email at"',
      '#hiring "frontend engineer" OR "react developer" OR "UI developer" remote OR "work from home" OR contract "resume" OR "cv to"',
    ],
  },
  {
    title: "React Native / Mobile",
    roles: ["react_native_developer", "software_engineer"],
    queries: [
      '#hiring "react native" OR iOS OR android OR flutter remote OR WFH OR freelance "send resume" OR "drop resume" OR "email at"',
      '#hiring "mobile developer" OR "app developer" remote OR "work from home" OR contract "resume" OR "cv to"',
    ],
  },
  {
    title: "Data Engineer / ETL",
    roles: ["data_engineer", "python_developer"],
    queries: [
      '#hiring "data engineer" OR ETL OR spark OR "data pipeline" remote OR WFH OR freelance "send resume" OR "drop resume" OR "email at"',
      '#hiring "data engineering" OR airflow OR snowflake remote OR "work from home" OR contract "resume" OR "cv to"',
    ],
  },
  {
    title: "QA / Testing / Automation",
    roles: ["software_tester_qa", "software_engineer"],
    queries: [
      '#hiring QA OR "test engineer" OR selenium OR playwright remote OR WFH OR freelance "send resume" OR "drop resume" OR "email at"',
      '#hiring "automation testing" OR SDET OR "quality assurance" remote OR "work from home" OR contract "resume" OR "cv to"',
    ],
  },
  {
    title: "Software Engineer",
    roles: ["software_engineer"],
    queries: [
      '#hiring "software engineer" OR "software developer" remote OR WFH OR freelance "send resume" OR "drop resume" OR "email at"',
      '#hiring developer OR engineer project OR contract OR remote OR "work from home" "resume" OR "cv to"',
    ],
  },
];

const INDIA_TILES = [
  {
    title: "AI / ML / Data Science",
    region: "India",
    roles: ["ai_ml_data_science", "data_scientist"],
    queries: [
      '#hiring AI OR ML OR "data scientist" OR GenAI India "send resume" OR "drop resume" OR "email"',
      '#hiring "machine learning" OR LLM OR NLP India "resume" OR "cv to" OR "email at"',
    ],
  },
  {
    title: "Python / Full Stack / Backend",
    region: "India",
    roles: ["python_developer", "full_stack_developer"],
    queries: [
      '#hiring python OR django OR "full stack" OR MERN India "send resume" OR "drop resume" OR "email"',
      '#hiring developer OR engineer python OR node.js India "resume" OR "cv to" OR "email at"',
    ],
  },
  {
    title: "DevOps / Cloud / QA",
    region: "India",
    roles: ["cloud_devops_engineer", "software_tester_qa"],
    queries: [
      '#hiring devops OR "cloud engineer" OR AWS OR QA India "send resume" OR "drop resume" OR "email"',
      '#hiring kubernetes OR selenium OR testing OR azure India "resume" OR "cv to" OR "email at"',
    ],
  },
  {
    title: "Frontend / Mobile / Software",
    region: "India",
    roles: ["frontend_developer", "software_engineer"],
    queries: [
      '#hiring frontend OR react OR angular OR "react native" India "send resume" OR "drop resume" OR "email"',
      '#hiring "software engineer" OR "software developer" OR mobile India "resume" OR "cv to" OR "email at"',
    ],
  },
  {
    title: "Indore / Bhopal",
    region: "Indore",
    roles: ["ai_ml_data_science", "python_developer", "full_stack_developer"],
    queries: [
      '#hiring developer OR engineer Indore OR Bhopal "send resume" OR "drop resume" OR "email"',
      '#hiring python OR AI OR "full stack" Indore OR Bhopal "resume" OR "cv to"',
    ],
  },
];

let activeTab = "global";

function getDateRange() {
  return document.getElementById("dateRange").value;
}

function buildGlobalURL(query) {
  const geoArray = JSON.stringify(DEVELOPED_GEO_URNS);
  const params = new URLSearchParams({
    keywords: query,
    datePosted: getDateRange(),
    authorGeoUrn: geoArray,
  });
  return `https://www.linkedin.com/search/results/content/?${params.toString()}`;
}

function buildIndiaURL(query) {
  const params = new URLSearchParams({
    keywords: query,
    datePosted: getDateRange(),
  });
  return `https://www.linkedin.com/search/results/content/?${params.toString()}`;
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
          <button class="q-open" data-query="${esc(q)}">Open</button>
        </div>`;
    });

    el.innerHTML = `
      <div class="tile-header">
        <span class="tile-title">${esc(tile.title)}</span>
        <span class="tile-count">${tile.queries.length}</span>
      </div>
      <div class="tile-roles">${regionTag}${roleTags}</div>
      <div class="tile-queries">${queryRows}</div>
      <button class="tile-open-all" data-tile="${esc(tile.title)}">Open All ${tile.queries.length}</button>
    `;

    // Individual open buttons
    el.querySelectorAll(".q-open").forEach((btn) => {
      btn.addEventListener("click", () => {
        const q = btn.getAttribute("data-query");
        const url = activeTab === "global" ? buildGlobalURL(q) : buildIndiaURL(q);
        chrome.tabs.create({ url });
      });
    });

    // Open all in tile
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
