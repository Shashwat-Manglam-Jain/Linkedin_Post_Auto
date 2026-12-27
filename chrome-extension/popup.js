const scrapeBtn = document.getElementById("scrapeBtn");
const startBtn = document.getElementById("startBtn");
const stopBtn = document.getElementById("stopBtn");
const copyBtn = document.getElementById("copyBtn");
const sendBtn = document.getElementById("sendBtn");
const syncBtn = document.getElementById("syncBtn");
const roleSelect = document.getElementById("roleSelect");
const roleInfo = document.getElementById("roleInfo");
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

const TEMPLATES = ["highlights", "professional", "key_highlights", "linkedin_inquiry", "direct"];
const THIRTY_DAYS = 30 * 24 * 60 * 60 * 1000;

let collectedEmails = [];
let collectedPhones = [];
let emailStatuses = {};
let detectedRoles = null;

// ── Navigation ─────────────────────────────────────────────────────

document.getElementById("navQueries").addEventListener("click", () => {
  chrome.tabs.create({ url: chrome.runtime.getURL("queries.html") });
});

document.getElementById("navFollowup").addEventListener("click", () => {
  chrome.tabs.create({ url: chrome.runtime.getURL("followup.html") });
});

// ── Auto-detect roles from tab URL ─────────────────────────────────

async function detectRolesFromTab() {
  const tab = await getActiveTab();
  if (!tab || !tab.url) return null;
  try {
    const url = new URL(tab.url);
    if (!url.hostname.includes("linkedin.com")) return null;
    const keywords = url.searchParams.get("keywords");
    if (!keywords) return null;
    const roles = getRolesForQuery(keywords);
    return roles.length > 0 ? roles : null;
  } catch {
    return null;
  }
}

async function applyAutoRole() {
  const roles = await detectRolesFromTab();
  if (roles && roles.length > 0) {
    detectedRoles = roles;
    roleSelect.value = roles[0];
    if (roles.length > 1) {
      const names = roles.map((r) => ROLE_TITLES[r] || r).join(" → ");
      roleInfo.textContent = `Auto: round-robin ${names}`;
      roleInfo.classList.add("show");
    } else {
      roleInfo.textContent = `Auto: ${ROLE_TITLES[roles[0]] || roles[0]}`;
      roleInfo.classList.add("show");
    }
  }
}

// ── Local DB (chrome.storage.local) ─────────────────────────────────

async function getLocalDB() {
  const data = await chrome.storage.local.get("sentEmails");
  return data.sentEmails || {};
}

async function saveToLocalDB(email, roleKey, status = "sent") {
  const db = await getLocalDB();
  db[email.toLowerCase().trim() + "|" + roleKey] = { role: roleKey, date: new Date().toISOString(), status };
  await chrome.storage.local.set({ sentEmails: db });
}

async function checkEmail(email) {
  const db = await getLocalDB();
  const normalEmail = email.toLowerCase().trim();
  for (const [key, entry] of Object.entries(db)) {
    const pipeIdx = key.lastIndexOf("|");
    if (pipeIdx === -1) continue;
    if (key.substring(0, pipeIdx) !== normalEmail) continue;
    if (entry.status === "fail" || entry.status === "pending") continue;
    const age = Date.now() - new Date(entry.date).getTime();
    if (age < THIRTY_DAYS) return "skip";
  }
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
  detectedRoles = null;
  roleInfo.classList.remove("show");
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

// ── GitHub Sync ─────────────────────────────────────────────────────

async function syncGitHubDB() {
  try {
    const records = await fetchGitHubDB();
    const db = await getLocalDB();
    let added = 0;
    for (const r of records) {
      if (!r.email) continue;
      const email = r.email.toLowerCase().trim();
      const role = r.role_key || "software_engineer";
      const key = email + "|" + role;
      const existing = db[key];
      const newDate = r.sent_at || new Date().toISOString();

      if (!existing) {
        db[key] = { role, date: newDate, status: "sent" };
        added++;
      } else {
        const existingTime = new Date(existing.date).getTime();
        const newTime = new Date(newDate).getTime();
        if (newTime > existingTime) {
          db[key] = { role, date: newDate, status: "sent" };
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

async function pushToGitHub() {
  const token = getGitHubToken();
  if (!token) return { pushed: 0, error: "No token in config.js" };

  try {
    const getResp = await fetch(
      `https://api.github.com/repos/${GITHUB_REPO}/contents/${GITHUB_DB_PATH}`,
      { headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github.v3+json" } }
    );
    if (!getResp.ok) return { pushed: 0, error: `GitHub GET failed: ${getResp.status}` };

    const fileData = await getResp.json();
    const sha = fileData.sha;
    const existingContent = JSON.parse(atob(fileData.content.replace(/\n/g, "")));
    const githubKeys = new Set(
      existingContent.map((r) => `${(r.email || "").toLowerCase().trim()}|${r.role_key || "software_engineer"}`)
    );

    const githubIndex = new Map();
    existingContent.forEach((r, i) => {
      githubIndex.set(`${(r.email || "").toLowerCase().trim()}|${r.role_key || "software_engineer"}`, i);
    });

    const localDB = await getLocalDB();
    let changed = 0;
    for (const [key, entry] of Object.entries(localDB)) {
      if (entry.status !== "sent") continue;
      const pipeIdx = key.lastIndexOf("|");
      if (pipeIdx === -1) continue;
      const email = key.substring(0, pipeIdx);
      const d = new Date(entry.date);
      const idx = githubIndex.get(key);
      if (idx !== undefined) {
        const existing = existingContent[idx];
        if (existing.sent_at !== entry.date) {
          existing.sent_at = entry.date;
          existing.sent_date = d.toISOString().split("T")[0];
          existing.sent_day = d.toLocaleDateString("en-US", { weekday: "long" });
          existing.status = "sent";
          existing.followup_sent_at = null;
          changed++;
        }
      } else {
        existingContent.push({
          email,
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
        changed++;
      }
    }

    if (changed === 0) return { pushed: 0, total: existingContent.length };

    const merged = existingContent;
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
          message: `Sync ${changed} emails from extension`,
          content: encoded,
          sha: sha,
        }),
      }
    );

    if (!putResp.ok) {
      const err = await putResp.text();
      return { pushed: 0, error: `Push failed: ${putResp.status} ${err}` };
    }

    return { pushed: changed, total: merged.length };
  } catch (e) {
    return { pushed: 0, error: e.message };
  }
}

// ── Rendering ───────────────────────────────────────────────────────

function renderPhones(phones) {
  collectedPhones = phones || [];
  const phoneListEl = document.getElementById("phoneList");
  const phoneCountEl = document.getElementById("phoneCount");
  if (!phoneListEl || !phoneCountEl) return;
  if (collectedPhones.length === 0) {
    phoneCountEl.style.display = "none";
    phoneListEl.innerHTML = "";
    return;
  }
  phoneCountEl.style.display = "block";
  phoneCountEl.innerHTML = `${collectedPhones.length} <span>phone numbers found</span>`;
  phoneListEl.innerHTML = collectedPhones
    .map((p) => {
      const safe = esc(p);
      return `<div class="email-item phone-item" title="Click to copy" data-phone="${safe}"><span>${safe}</span><span class="tag phone-tag">phone</span></div>`;
    })
    .join("");
  phoneListEl.querySelectorAll(".phone-item").forEach((el) => {
    el.addEventListener("click", () => {
      navigator.clipboard.writeText(el.dataset.phone).then(() => {
        const tag = el.querySelector(".tag");
        tag.textContent = "copied!";
        tag.className = "tag sent";
        setTimeout(() => { tag.textContent = "phone"; tag.className = "tag phone-tag"; }, 1200);
      });
    });
  });
}

async function savePhonesToGitHub(phones, sourceUrl) {
  if (!phones || phones.length === 0) return;
  const token = getGitHubToken();
  if (!token) return;
  try {
    const existing = await fetchPhoneDB();
    const existingDigits = new Set(existing.map((r) => (r.phone || "").replace(/\D/g, "")));
    let added = 0;
    for (const p of phones) {
      const digits = p.replace(/\D/g, "");
      if (existingDigits.has(digits)) continue;
      existingDigits.add(digits);
      existing.push({
        phone: p,
        source_url: sourceUrl || "",
        found_at: new Date().toISOString(),
        found_date: new Date().toISOString().split("T")[0],
        contacted: false,
        notes: "",
      });
      added++;
    }
    if (added > 0) await pushPhoneDB(existing);
  } catch (_) {}
}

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

  const db = await getLocalDB();
  const THIRTY = 30 * 24 * 60 * 60 * 1000;
  const rolesToCheck = detectedRoles && detectedRoles.length > 0 ? detectedRoles : [roleSelect.value];

  // Build a set of emails sent with ANY role in last 30 days
  const recentlySent = new Set();
  for (const [key, entry] of Object.entries(db)) {
    if (entry.status !== "sent") continue;
    const age = Date.now() - new Date(entry.date).getTime();
    if (age >= THIRTY) continue;
    const pipeIdx = key.lastIndexOf("|");
    if (pipeIdx !== -1) recentlySent.add(key.substring(0, pipeIdx));
  }

  for (const email of emails) {
    if (emailStatuses[email] === "sent" || emailStatuses[email] === "fail" || emailStatuses[email] === "invalid") continue;
    const normalEmail = email.toLowerCase().trim();
    if (recentlySent.has(normalEmail)) emailStatuses[email] = "skip";
  }

  emptyEl.style.display = "none";
  countEl.style.display = "block";
  const newCount = emails.filter((e) => !emailStatuses[e] || emailStatuses[e] === "new").length;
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
      const safe = esc(e);
      return `<div class="email-item" title="Click to copy"><span>${safe}</span><span class="tag ${tagClass}">${tagText}</span></div>`;
    })
    .join("");

  collectedEmails.forEach((e, i) => {
    const el = emailListEl.children[i];
    if (el) el.dataset.email = e;
  });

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
    renderPhones(resp.phones);
    if (resp.phones && resp.phones.length > 0) {
      const tab = await getActiveTab();
      savePhonesToGitHub(resp.phones, tab?.url || "");
    }
    statusEl.textContent = `Found ${resp.emails.length} emails, ${(resp.phones || []).length} phones`;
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
    if (r && r.emails) {
      renderEmails(r.emails);
      renderPhones(r.phones);
    }
  }, 3000);
  stopBtn._poll = poll;
});

stopBtn.addEventListener("click", async () => {
  if (stopBtn._poll) clearInterval(stopBtn._poll);
  if (activeTabId) {
    const resp = await sendMsg(activeTabId, { type: "STOP_SCROLL" });
    if (resp && resp.emails) {
      renderEmails(resp.emails);
      renderPhones(resp.phones);
      if (resp.phones && resp.phones.length > 0) {
        const tab = await getActiveTab();
        savePhonesToGitHub(resp.phones, tab?.url || "");
      }
    }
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

// ── Send All (delegates to background service worker) ──────────────

let progressHideTimer = null;

sendBtn.addEventListener("click", async () => {
  if (collectedEmails.length === 0) return;

  if (progressHideTimer) {
    clearTimeout(progressHideTimer);
    progressHideTimer = null;
  }

  sendBtn.disabled = true;
  startBtn.disabled = true;

  const roles = detectedRoles && detectedRoles.length > 0 ? detectedRoles : [roleSelect.value];
  let roleIdx = 0;

  const candidates = [];
  for (const email of collectedEmails) {
    if ((await checkEmail(email)) === "skip") {
      emailStatuses[email] = "skip";
      continue;
    }
    const assignedRole = roles[roleIdx % roles.length];
    roleIdx++;
    emailStatuses[email] = "new";
    candidates.push({ email, role: assignedRole });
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

  progressBar.classList.add("show");
  progressFill.style.width = "0%";
  sendProgress.textContent = "Starting background send...";
  sendProgress.classList.add("show");

  const counter = await getTemplateCounter();
  chrome.runtime.sendMessage({
    type: "BG_START_SEND",
    candidates,
    settings: {
      templateCounter: counter,
      shouldValidate: validateToggle.checked,
      experienceYears: document.getElementById("expSelect").value,
    },
  });
});

// ── Background progress + Scroll Done listener ─────────────────────

chrome.runtime.onMessage.addListener((msg) => {
  if (msg.type === "SCROLL_DONE") {
    if (stopBtn._poll) clearInterval(stopBtn._poll);
    startBtn.disabled = false;
    stopBtn.disabled = true;
    statusEl.textContent = "Done — reached bottom";
    statusEl.className = "status";
    renderEmails(msg.emails || []);
    renderPhones(msg.phones || []);
    if (msg.phones && msg.phones.length > 0) {
      getActiveTab().then((tab) => savePhonesToGitHub(msg.phones, tab?.url || ""));
    }
  }

  if (msg.type === "BG_PROGRESS") {
    const pct = msg.total > 0 ? Math.round((msg.current / msg.total) * 100) : 0;
    progressBar.classList.add("show");
    progressFill.style.width = pct + "%";
    sendProgress.textContent = msg.message || "";
    sendProgress.classList.add("show");

    if (msg.statuses) {
      for (const [email, st] of Object.entries(msg.statuses)) {
        emailStatuses[email] = st;
      }
      updateEmailList();
      updateStats();
    }

    if (!msg.running) {
      sendBtn.disabled = false;
      startBtn.disabled = false;
      getLocalDB().then((db) => {
        syncStatus.textContent = `DB: ${Object.keys(db).length} emails`;
      });
      progressHideTimer = setTimeout(() => {
        progressBar.classList.remove("show");
        progressFill.style.width = "0%";
        progressHideTimer = null;
      }, 5000);
    }
  }
});

// ── Sync DB button ──────────────────────────────────────────────────

syncBtn.addEventListener("click", async () => {
  syncBtn.disabled = true;

  syncStatus.textContent = "Pulling from GitHub...";
  const pullResult = await syncGitHubDB();
  await chrome.storage.local.set({ lastGitSync: Date.now() });

  if (pullResult.error) {
    syncStatus.textContent = `Pull failed: ${pullResult.error}`;
    syncBtn.disabled = false;
    return;
  }

  syncStatus.textContent = "Pushing to GitHub...";
  const pushResult = await pushToGitHub();

  if (pushResult.error) {
    syncStatus.textContent = `DB: ${pullResult.total} | +${pullResult.synced} pulled | Push: ${pushResult.error}`;
  } else {
    syncStatus.textContent = `DB: ${pushResult.total || pullResult.total} | ↓${pullResult.synced} ↑${pushResult.pushed}`;
  }
  syncBtn.disabled = false;
});

// ── Init ────────────────────────────────────────────────────────────

(async () => {
  const db = await getLocalDB();
  const dbSize = Object.keys(db).length;
  syncStatus.textContent = `DB: ${dbSize} emails`;

  const syncResult = await ensureGitHubSync();
  if (syncResult) {
    if (syncResult.error) {
      syncStatus.textContent = `DB: ${dbSize} emails (sync failed)`;
    } else {
      syncStatus.textContent = `DB: ${syncResult.total} emails | +${syncResult.synced} synced`;
    }
  }

  await applyAutoRole();

  // Check if background is currently sending
  chrome.runtime.sendMessage({ type: "BG_GET_STATUS" }, (status) => {
    if (chrome.runtime.lastError) return;
    if (status && status.running) {
      sendBtn.disabled = true;
      startBtn.disabled = true;
      progressBar.classList.add("show");
      sendSection.classList.add("show");
      const pct = status.total > 0 ? Math.round((status.current / status.total) * 100) : 0;
      progressFill.style.width = pct + "%";
      sendProgress.textContent = status.message || "Sending in background...";
      sendProgress.classList.add("show");
      if (status.statuses) {
        for (const [email, st] of Object.entries(status.statuses)) {
          emailStatuses[email] = st;
        }
      }
    }
  });

  const tab = await getActiveTab();
  if (!tab || !tab.url) return;
  if (tab.url.startsWith("chrome://") || tab.url.startsWith("about:")) return;
  activeTabId = tab.id;
  const injected = await ensureContentScript(tab);
  if (!injected) return;
  const resp = await sendMsg(tab.id, { type: "GET_EMAILS" });
  if (resp && resp.emails) {
    renderEmails(resp.emails);
    renderPhones(resp.phones);
  }
})();
