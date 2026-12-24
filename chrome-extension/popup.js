const scrapeBtn = document.getElementById("scrapeBtn");
const startBtn = document.getElementById("startBtn");
const stopBtn = document.getElementById("stopBtn");
const copyBtn = document.getElementById("copyBtn");
const sendBtn = document.getElementById("sendBtn");
const syncBtn = document.getElementById("syncBtn");
const roleSelect = document.getElementById("roleSelect");
const statusEl = document.getElementById("status");
const countEl = document.getElementById("count");
const emailListEl = document.getElementById("emailList");
const emptyEl = document.getElementById("empty");
const copiedMsg = document.getElementById("copiedMsg");
const sendSection = document.getElementById("sendSection");
const sendProgress = document.getElementById("sendProgress");
const statsEl = document.getElementById("stats");
const statNew = document.getElementById("statNew");
const statSkip = document.getElementById("statSkip");
const statSent = document.getElementById("statSent");
const syncStatus = document.getElementById("syncStatus");
const progressBar = document.getElementById("progressBar");
const progressFill = document.getElementById("progressFill");
const validateToggle = document.getElementById("validateToggle");

const API_URL = "https://mail-resume.vercel.app";
const GITHUB_DB_URL = "https://raw.githubusercontent.com/Shashwat-Manglam-Jain/Linkedin_Post_Auto/main/data/sent_emails.json";
const GITHUB_REPO = "Shashwat-Manglam-Jain/Linkedin_Post_Auto";
const GITHUB_DB_PATH = "data/sent_emails.json";
const TEMPLATES = ["highlights", "professional", "key_highlights", "linkedin_inquiry", "direct"];
const THIRTY_DAYS = 30 * 24 * 60 * 60 * 1000;

let collectedEmails = [];
let emailStatuses = {};

// ── Search Queries ──────────────────────────────────────────────────

const GLOBAL_QUERIES = [
  'hiring AI engineer remote "send resume" OR "email" OR "drop resume" OR "apply"',
  'hiring data scientist remote "send resume" OR "email" OR "share resume" OR "looking for"',
  'hiring data engineer remote "email" OR "send resume" OR "share CV" OR "ETL"',
  'hiring python developer remote "email" OR "send resume" OR "drop CV" OR "looking for"',
  'hiring django OR fastapi developer remote "email" OR "send resume" OR "backend"',
  'hiring devops engineer remote "email" OR "send resume" OR "cloud" OR "AWS" OR "SRE"',
  'hiring QA tester remote "email" OR "send resume" OR "selenium" OR "playwright" OR "automation"',
  'hiring frontend developer remote "email" OR "send resume" OR "react" OR "angular" OR "vue"',
  'hiring react native developer remote "email" OR "send resume" OR "mobile" OR "app"',
  'hiring full stack developer remote "email" OR "send resume" OR "node" OR "MERN"',
];

const INDIA_QUERIES = [
  'hiring AI engineer India "send resume" OR "email" OR "drop resume" OR "apply"',
  'hiring data scientist India "send resume" OR "email" OR "share resume" OR "looking for"',
  'hiring data engineer India "email" OR "send resume" OR "share CV" OR "ETL"',
  'hiring python developer India "email" OR "send resume" OR "drop CV" OR "looking for"',
  'hiring django OR fastapi developer India "email" OR "send resume" OR "backend"',
  'hiring devops engineer India "email" OR "send resume" OR "cloud" OR "AWS" OR "SRE"',
  'hiring QA tester India "email" OR "send resume" OR "selenium" OR "playwright"',
  'hiring frontend developer India "email" OR "send resume" OR "react" OR "angular"',
  'hiring react native developer India "email" OR "send resume" OR "mobile" OR "app"',
  'hiring full stack developer India "email" OR "send resume" OR "node" OR "MERN"',
];

const queriesSection = document.getElementById("queriesSection");
const queriesToggle = document.getElementById("queriesToggle");
const queryListEl = document.getElementById("queryList");

let activeQueryTab = "global";

queriesToggle.addEventListener("click", () => {
  queriesSection.classList.toggle("show");
  renderQueries();
});

document.querySelectorAll(".q-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".q-tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    activeQueryTab = tab.dataset.tab;
    renderQueries();
  });
});

function renderQueries() {
  const queries = activeQueryTab === "global" ? GLOBAL_QUERIES : INDIA_QUERIES;
  queryListEl.innerHTML = "";
  queries.forEach((q, i) => {
    const item = document.createElement("div");
    item.className = "query-item";
    item.innerHTML = `
      <span class="q-num">${i + 1}</span>
      <span class="q-text">${q}</span>
      <button class="q-copy" data-idx="${i}">Copy</button>
    `;
    const copyBtn = item.querySelector(".q-copy");
    copyBtn.addEventListener("click", () => {
      navigator.clipboard.writeText(q).then(() => {
        copyBtn.textContent = "Copied!";
        copyBtn.classList.add("copied");
        setTimeout(() => {
          copyBtn.textContent = "Copy";
          copyBtn.classList.remove("copied");
        }, 1500);
      });
    });
    queryListEl.appendChild(item);
  });
}

// ── Local DB (chrome.storage.local) ─────────────────────────────────

async function getLocalDB() {
  const data = await chrome.storage.local.get("sentEmails");
  return data.sentEmails || {};
}

async function saveToLocalDB(email, roleKey, status = "sent") {
  const db = await getLocalDB();
  db[email] = { role: roleKey, date: new Date().toISOString(), status };
  await chrome.storage.local.set({ sentEmails: db });
}

async function saveBatchToLocalDB(entries) {
  const db = await getLocalDB();
  for (const e of entries) {
    db[e.email] = { role: e.role, date: e.date, status: e.status || "sent" };
  }
  await chrome.storage.local.set({ sentEmails: db });
}

async function checkEmail(email, roleKey) {
  const db = await getLocalDB();
  const entry = db[email];
  if (!entry) return "new";
  if (entry.status === "fail" || entry.status === "pending") return "new";
  const age = Date.now() - new Date(entry.date).getTime();
  if (age >= THIRTY_DAYS) return "new";
  if (entry.role === roleKey) return "skip";
  return "new";
}

async function getTemplateCounter() {
  const data = await chrome.storage.local.get("templateCounter");
  return data.templateCounter || 0;
}

async function setTemplateCounter(val) {
  await chrome.storage.local.set({ templateCounter: val });
}

// Re-render email list when role changes (skip/new depends on role)
roleSelect.addEventListener("change", () => {
  if (collectedEmails.length > 0) {
    emailStatuses = {};
    renderEmails(collectedEmails);
  }
});

// Load saved validate toggle state (default: OFF)
chrome.storage.local.get("validateEmails", (data) => {
  validateToggle.checked = data.validateEmails === true;
});
validateToggle.addEventListener("change", () => {
  chrome.storage.local.set({ validateEmails: validateToggle.checked });
});

async function syncGitHubDB() {
  try {
    const resp = await fetch(GITHUB_DB_URL + "?t=" + Date.now());
    if (!resp.ok) return { synced: 0, error: "fetch failed" };
    const records = await resp.json();
    if (!Array.isArray(records)) return { synced: 0, error: "invalid format" };

    const db = await getLocalDB();
    let added = 0;
    for (const r of records) {
      if (!r.email) continue;
      const email = r.email.toLowerCase().trim();
      const existing = db[email];
      const newDate = r.sent_at || new Date().toISOString();
      const newRole = r.role_key || "software_engineer";

      if (!existing) {
        db[email] = { role: newRole, date: newDate, status: "sent" };
        added++;
      } else {
        const existingTime = new Date(existing.date).getTime();
        const newTime = new Date(newDate).getTime();
        if (newTime > existingTime) {
          db[email] = { role: newRole, date: newDate, status: "sent" };
          added++;
        }
      }
    }
    await chrome.storage.local.set({ sentEmails: db });
    return { synced: added, total: Object.keys(db).length };
  } catch (e) {
    return { synced: 0, error: e.message };
  }
}

async function ensureGitHubSync() {
  const data = await chrome.storage.local.get("lastGitSync");
  const last = data.lastGitSync || 0;
  const hoursSince = (Date.now() - last) / (1000 * 60 * 60);
  if (hoursSince < 12) return null;
  const result = await syncGitHubDB();
  await chrome.storage.local.set({ lastGitSync: Date.now() });
  return result;
}

// ── GitHub Token & Push Sync ────────────────────────────────────────

const ghTokenInput = document.getElementById("ghToken");
const saveTokenBtn = document.getElementById("saveTokenBtn");

chrome.storage.local.get("ghToken", (data) => {
  if (data.ghToken) {
    ghTokenInput.value = "••••••••••••";
    ghTokenInput.classList.add("saved");
    saveTokenBtn.textContent = "Saved";
  }
});

saveTokenBtn.addEventListener("click", () => {
  const token = ghTokenInput.value.trim();
  if (!token || token === "••••••••••••") return;
  chrome.storage.local.set({ ghToken: token }, () => {
    ghTokenInput.value = "••••••••••••";
    ghTokenInput.classList.add("saved");
    saveTokenBtn.textContent = "Saved";
    setTimeout(() => { saveTokenBtn.textContent = "Save"; }, 2000);
  });
});

ghTokenInput.addEventListener("focus", () => {
  if (ghTokenInput.value === "••••••••••••") {
    ghTokenInput.value = "";
    ghTokenInput.classList.remove("saved");
  }
});

async function pushToGitHub() {
  const tokenData = await chrome.storage.local.get("ghToken");
  const token = tokenData.ghToken;
  if (!token) return { pushed: 0, error: "No GitHub token — add your PAT to enable push" };

  try {
    const getResp = await fetch(
      `https://api.github.com/repos/${GITHUB_REPO}/contents/${GITHUB_DB_PATH}`,
      { headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github.v3+json" } }
    );
    if (!getResp.ok) return { pushed: 0, error: `GitHub GET failed: ${getResp.status}` };

    const fileData = await getResp.json();
    const sha = fileData.sha;
    const existingContent = JSON.parse(atob(fileData.content));
    const githubEmails = new Set(existingContent.map((r) => (r.email || "").toLowerCase().trim()));

    const localDB = await getLocalDB();
    const newRecords = [];
    for (const [email, entry] of Object.entries(localDB)) {
      if (entry.status !== "sent") continue;
      if (githubEmails.has(email.toLowerCase().trim())) continue;
      const d = new Date(entry.date);
      newRecords.push({
        email: email.toLowerCase().trim(),
        company: "",
        hr_name: "",
        role_key: entry.role || "software_engineer",
        job_title: "",
        job_url: "",
        sent_at: entry.date,
        sent_date: d.toISOString().split("T")[0],
        sent_day: d.toLocaleDateString("en-US", { weekday: "long" }),
        status: "sent",
        followup_sent_at: null,
      });
    }

    if (newRecords.length === 0) return { pushed: 0, total: existingContent.length };

    const merged = [...existingContent, ...newRecords];
    const encoded = btoa(unescape(encodeURIComponent(JSON.stringify(merged, null, 2))));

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
          message: `Sync ${newRecords.length} emails from extension`,
          content: encoded,
          sha: sha,
        }),
      }
    );

    if (!putResp.ok) {
      const err = await putResp.text();
      return { pushed: 0, error: `Push failed: ${putResp.status} ${err}` };
    }

    return { pushed: newRecords.length, total: merged.length };
  } catch (e) {
    return { pushed: 0, error: e.message };
  }
}

// ── Rendering ───────────────────────────────────────────────────────

async function renderEmails(emails) {
  collectedEmails = emails;
  if (emails.length === 0) {
    emptyEl.style.display = "block";
    countEl.style.display = "none";
    emailListEl.innerHTML = "";
    copyBtn.disabled = true;
    sendSection.classList.remove("show");
    statsEl.classList.remove("show");
    return;
  }

  // Check all emails against local DB and mark already-sent ones
  const db = await getLocalDB();
  const THIRTY = 30 * 24 * 60 * 60 * 1000;
  const selectedRole = roleSelect.value;
  for (const email of emails) {
    const entry = db[email];
    if (entry) {
      if (entry.status === "fail" || entry.status === "pending") continue;
      const age = Date.now() - new Date(entry.date).getTime();
      if (age < THIRTY && entry.role === selectedRole) {
        emailStatuses[email] = "skip";
      }
    }
  }

  emptyEl.style.display = "none";
  countEl.style.display = "block";
  const newCount = emails.filter((e) => emailStatuses[e] !== "skip").length;
  countEl.innerHTML = `${emails.length} <span>emails found | ${newCount} new</span>`;
  copyBtn.disabled = false;
  sendSection.classList.add("show");
  updateEmailList();
  updateStats();
}

function updateEmailList() {
  emailListEl.innerHTML = collectedEmails
    .map((e) => {
      const st = emailStatuses[e] || "new";
      const tagClass = st === "skip" ? "skip" : st === "invalid" ? "invalid" : st === "sent" ? "sent" : st === "fail" ? "fail" : "new";
      const tagText = st === "skip" ? "30d skip" : st === "invalid" ? "invalid" : st === "sent" ? "sent" : st === "fail" ? "failed" : "new";
      return `<div class="email-item" data-email="${e}" title="Click to copy"><span>${e}</span><span class="tag ${tagClass}">${tagText}</span></div>`;
    })
    .join("");

  emailListEl.querySelectorAll(".email-item").forEach((el) => {
    el.addEventListener("click", () => {
      const email = el.dataset.email;
      navigator.clipboard.writeText(email).then(() => {
        el.style.background = "#e8f5e9";
        el.style.borderColor = "#4caf50";
        const tag = el.querySelector(".tag");
        const origText = tag.textContent;
        const origClass = tag.className;
        tag.textContent = "copied!";
        tag.className = "tag sent";
        setTimeout(() => {
          el.style.background = "";
          el.style.borderColor = "";
          tag.textContent = origText;
          tag.className = origClass;
        }, 1200);
      });
    });
  });
}

function updateStats() {
  let n = 0, s = 0, sent = 0;
  for (const e of collectedEmails) {
    const st = emailStatuses[e] || "new";
    if (st === "new") n++;
    else if (st === "skip") s++;
    else if (st === "sent") sent++;
  }
  statNew.textContent = n;
  statSkip.textContent = s;
  statSent.textContent = sent;
  statsEl.classList.add("show");
}

// ── Tab / Content Script ────────────────────────────────────────────

async function getActiveTab() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  return tabs[0] || null;
}

function delay(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function ensureContentScript(tab) {
  try {
    await chrome.tabs.sendMessage(tab.id, { type: "GET_EMAILS" });
    return true;
  } catch {
    try {
      await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        files: ["content.js"],
      });
      await delay(500);
      return true;
    } catch {
      return false;
    }
  }
}

function sendMsg(tabId, msg) {
  return new Promise((resolve) => {
    chrome.tabs.sendMessage(tabId, msg, (resp) => {
      if (chrome.runtime.lastError) resolve(null);
      else resolve(resp);
    });
  });
}

// ── Scrape (no scroll) ──────────────────────────────────────────────

let activeTabId = null;

scrapeBtn.addEventListener("click", async () => {
  const tab = await getActiveTab();
  if (!tab || !tab.url) {
    statusEl.textContent = "No active tab found";
    statusEl.className = "status";
    return;
  }
  if (tab.url.startsWith("chrome://") || tab.url.startsWith("chrome-extension://") || tab.url.startsWith("about:")) {
    statusEl.textContent = "Cannot run on browser internal pages";
    statusEl.className = "status";
    return;
  }
  activeTabId = tab.id;
  const injected = await ensureContentScript(tab);
  if (!injected) {
    statusEl.textContent = "Cannot inject into this page — try refreshing";
    statusEl.className = "status";
    return;
  }
  statusEl.textContent = "Scraping current page...";
  statusEl.className = "status active";
  const resp = await sendMsg(activeTabId, { type: "GET_EMAILS" });
  if (resp && resp.emails) {
    renderEmails(resp.emails);
    statusEl.textContent = `Found ${resp.emails.length} emails`;
  } else {
    statusEl.textContent = "No emails found on this page";
  }
  statusEl.className = "status";
});

// ── Scroll & Scrape ─────────────────────────────────────────────────

startBtn.addEventListener("click", async () => {
  const tab = await getActiveTab();
  if (!tab || !tab.url) {
    statusEl.textContent = "No active tab found";
    statusEl.className = "status";
    return;
  }
  if (tab.url.startsWith("chrome://") || tab.url.startsWith("chrome-extension://") || tab.url.startsWith("about:")) {
    statusEl.textContent = "Cannot run on browser internal pages";
    statusEl.className = "status";
    return;
  }

  activeTabId = tab.id;
  const injected = await ensureContentScript(tab);
  if (!injected) {
    statusEl.textContent = "Cannot inject into this page — try refreshing";
    statusEl.className = "status";
    return;
  }

  emailStatuses = {};
  startBtn.disabled = true;
  stopBtn.disabled = false;
  statusEl.textContent = "Scrolling & scanning...";
  statusEl.className = "status active";

  const resp = await sendMsg(activeTabId, { type: "START_SCROLL" });
  if (!resp) {
    statusEl.textContent = "Failed to start — refresh the page and try again";
    statusEl.className = "status";
    startBtn.disabled = false;
    stopBtn.disabled = true;
    return;
  }

  const poll = setInterval(async () => {
    const r = await sendMsg(activeTabId, { type: "GET_EMAILS" });
    if (r && r.emails) renderEmails(r.emails);
  }, 3000);
  stopBtn._poll = poll;
});

stopBtn.addEventListener("click", async () => {
  if (stopBtn._poll) clearInterval(stopBtn._poll);
  if (activeTabId) {
    const resp = await sendMsg(activeTabId, { type: "STOP_SCROLL" });
    if (resp && resp.emails) renderEmails(resp.emails);
  }
  startBtn.disabled = false;
  stopBtn.disabled = true;
  statusEl.textContent = "Stopped";
  statusEl.className = "status";
});

// ── Copy ────────────────────────────────────────────────────────────

copyBtn.addEventListener("click", () => {
  if (collectedEmails.length === 0) return;
  navigator.clipboard.writeText(collectedEmails.join("\n")).then(() => {
    copiedMsg.classList.add("show");
    setTimeout(() => copiedMsg.classList.remove("show"), 2000);
  });
});

// ── Send All ────────────────────────────────────────────────────────

let progressHideTimer = null;

sendBtn.addEventListener("click", async () => {
  if (collectedEmails.length === 0) return;

  if (progressHideTimer) {
    clearTimeout(progressHideTimer);
    progressHideTimer = null;
  }

  const roleKey = roleSelect.value;
  sendBtn.disabled = true;
  startBtn.disabled = true;

  // Check all emails against local DB first (show skip status)
  const candidates = [];
  for (const email of collectedEmails) {
    const status = await checkEmail(email, roleKey);
    if (status === "skip") {
      emailStatuses[email] = "skip";
    } else {
      emailStatuses[email] = "new";
      candidates.push(email);
    }
  }
  updateEmailList();
  updateStats();

  if (candidates.length === 0) {
    sendProgress.textContent = "All emails already sent in last 30 days for this role.";
    sendProgress.classList.add("show");
    sendBtn.disabled = false;
    startBtn.disabled = false;
    return;
  }

  // Send with round-robin templates — save each to DB RIGHT BEFORE sending
  // so parallel tabs see it immediately
  let counter = await getTemplateCounter();
  let sentCount = 0;
  let failCount = 0;
  let skipCount = 0;

  progressBar.classList.add("show");
  progressFill.style.width = "0%";

  for (let i = 0; i < candidates.length; i++) {
    const email = candidates[i];
    const pct = Math.round(((i + 1) / candidates.length) * 100);
    progressFill.style.width = pct + "%";

    // Re-check DB right before send (another tab may have saved it)
    const freshCheck = await checkEmail(email, roleKey);
    if (freshCheck === "skip") {
      emailStatuses[email] = "skip";
      skipCount++;
      updateEmailList();
      updateStats();
      continue;
    }

    const shouldValidate = validateToggle.checked;

    // Verify email if validation is enabled
    if (shouldValidate) {
      sendProgress.textContent = `Verifying ${i + 1}/${candidates.length}: ${email}`;
      sendProgress.classList.add("show");
      try {
        const vResp = await fetch(`${API_URL}/validate-email`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, skip_smtp: true }),
        });
        const vData = await vResp.json();
        const score = vData.score ?? 0;
        if (score < 50) {
          emailStatuses[email] = "invalid";
          skipCount++;
          updateEmailList();
          updateStats();
          continue;
        }
      } catch {
        // Verification API failed — send anyway
      }
    }

    // Save as "pending" before sending (parallel-tab safety)
    await saveToLocalDB(email, roleKey, "pending");

    const template = TEMPLATES[counter % TEMPLATES.length];
    counter++;

    sendProgress.textContent = `Sending ${i + 1}/${candidates.length}: ${email} (${template})`;

    try {
      const form = new URLSearchParams();
      form.append("to_email", email);
      form.append("role_key", roleKey);
      form.append("template_style", template);
      form.append("experience_years", "1");
      form.append("hr_name", "");
      form.append("company_name", "");
      form.append("skip_validation", shouldValidate ? "false" : "true");

      const resp = await fetch(`${API_URL}/send-direct`, {
        method: "POST",
        body: form,
      });

      if (!resp.ok) {
        const err = await resp.text();
        console.error(`Send failed for ${email}:`, err);
        emailStatuses[email] = "fail";
        await saveToLocalDB(email, roleKey, "fail");
        failCount++;
      } else {
        const result = await resp.json();
        if (result.status === "sent") {
          emailStatuses[email] = "sent";
          await saveToLocalDB(email, roleKey, "sent");
          sentCount++;
        } else {
          emailStatuses[email] = "fail";
          await saveToLocalDB(email, roleKey, "fail");
          failCount++;
        }
      }
    } catch (e) {
      console.error(`Send error for ${email}:`, e);
      emailStatuses[email] = "fail";
      await saveToLocalDB(email, roleKey, "fail");
      failCount++;
    }

    updateEmailList();
    updateStats();

    if (i < candidates.length - 1) {
      await delay(2000 + Math.random() * 3000);
    }
  }

  await setTemplateCounter(counter);

  progressFill.style.width = "100%";
  const skipped = collectedEmails.length - candidates.length + skipCount;
  sendProgress.textContent = `Done! Sent: ${sentCount} | Failed: ${failCount} | Skipped: ${skipped}`;
  progressHideTimer = setTimeout(() => {
    progressBar.classList.remove("show");
    progressFill.style.width = "0%";
    progressHideTimer = null;
  }, 5000);
  sendBtn.disabled = false;
  startBtn.disabled = false;
});

// ── Scroll Done listener ────────────────────────────────────────────

chrome.runtime.onMessage.addListener((msg) => {
  if (msg.type === "SCROLL_DONE") {
    if (stopBtn._poll) clearInterval(stopBtn._poll);
    startBtn.disabled = false;
    stopBtn.disabled = true;
    statusEl.textContent = "Done — reached bottom";
    statusEl.className = "status";
    renderEmails(msg.emails || []);
  }
});

// ── Sync DB button ──────────────────────────────────────────────────

syncBtn.addEventListener("click", async () => {
  syncBtn.disabled = true;

  // Step 1: Pull from GitHub
  syncStatus.textContent = "Pulling from GitHub...";
  const pullResult = await syncGitHubDB();
  await chrome.storage.local.set({ lastGitSync: Date.now() });

  if (pullResult.error) {
    syncStatus.textContent = `Pull failed: ${pullResult.error}`;
    syncBtn.disabled = false;
    return;
  }

  // Step 2: Push local-only entries to GitHub
  syncStatus.textContent = "Pushing to GitHub...";
  const pushResult = await pushToGitHub();

  if (pushResult.error) {
    syncStatus.textContent = `DB: ${pullResult.total} | +${pullResult.synced} pulled | Push: ${pushResult.error}`;
  } else {
    syncStatus.textContent = `DB: ${pushResult.total || pullResult.total} | ↓${pullResult.synced} ↑${pushResult.pushed}`;
  }
  syncBtn.disabled = false;
});

// ── Init: auto-sync + load existing emails ──────────────────────────

(async () => {
  // Show current DB size
  const db = await getLocalDB();
  const dbSize = Object.keys(db).length;
  syncStatus.textContent = `DB: ${dbSize} emails`;

  // Auto-sync from GitHub every 12 hours
  const syncResult = await ensureGitHubSync();
  if (syncResult) {
    if (syncResult.error) {
      syncStatus.textContent = `DB: ${dbSize} emails (sync failed)`;
    } else {
      syncStatus.textContent = `DB: ${syncResult.total} emails | +${syncResult.synced} synced`;
    }
  }

  // Load emails from active tab
  const tab = await getActiveTab();
  if (!tab || !tab.url) return;
  if (tab.url.startsWith("chrome://") || tab.url.startsWith("about:")) return;
  activeTabId = tab.id;
  const injected = await ensureContentScript(tab);
  if (!injected) return;
  const resp = await sendMsg(tab.id, { type: "GET_EMAILS" });
  if (resp && resp.emails) renderEmails(resp.emails);
})();
