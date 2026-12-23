const startBtn = document.getElementById("startBtn");
const stopBtn = document.getElementById("stopBtn");
const copyBtn = document.getElementById("copyBtn");
const statusEl = document.getElementById("status");
const countEl = document.getElementById("count");
const emailListEl = document.getElementById("emailList");
const emptyEl = document.getElementById("empty");
const copiedMsg = document.getElementById("copiedMsg");

let collectedEmails = [];

function renderEmails(emails) {
  collectedEmails = emails;
  if (emails.length === 0) {
    emptyEl.style.display = "block";
    countEl.style.display = "none";
    emailListEl.innerHTML = "";
    copyBtn.disabled = true;
    return;
  }
  emptyEl.style.display = "none";
  countEl.style.display = "block";
  countEl.innerHTML = `${emails.length} <span>emails found</span>`;
  copyBtn.disabled = false;
  emailListEl.innerHTML = emails
    .map((e) => `<div class="email-item">${e}</div>`)
    .join("");
}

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
      if (chrome.runtime.lastError) {
        resolve(null);
      } else {
        resolve(resp);
      }
    });
  });
}

let activeTabId = null;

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
    }
  }
  startBtn.disabled = false;
  stopBtn.disabled = true;
  statusEl.textContent = "Stopped";
  statusEl.className = "status";
});

copyBtn.addEventListener("click", () => {
  if (collectedEmails.length === 0) return;
  const text = collectedEmails.join("\n");
  navigator.clipboard.writeText(text).then(() => {
    copiedMsg.classList.add("show");
    setTimeout(() => copiedMsg.classList.remove("show"), 2000);
  });
});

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

(async () => {
  const tab = await getActiveTab();
  if (!tab || !tab.url) return;
  if (tab.url.startsWith("chrome://") || tab.url.startsWith("about:")) return;
  activeTabId = tab.id;
  const injected = await ensureContentScript(tab);
  if (!injected) return;
  const resp = await sendMsg(tab.id, { type: "GET_EMAILS" });
  if (resp && resp.emails) {
    renderEmails(resp.emails);
  }
})();
