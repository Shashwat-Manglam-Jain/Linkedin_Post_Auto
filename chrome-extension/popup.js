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

function sendMsg(msg) {
  return new Promise((resolve) => {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      if (!tabs[0]) {
        resolve(null);
        return;
      }
      chrome.tabs.sendMessage(tabs[0].id, msg, (resp) => {
        if (chrome.runtime.lastError) {
          resolve(null);
        } else {
          resolve(resp);
        }
      });
    });
  });
}

startBtn.addEventListener("click", async () => {
  startBtn.disabled = true;
  stopBtn.disabled = false;
  statusEl.textContent = "Scrolling page...";
  statusEl.className = "status active";

  const resp = await sendMsg({ type: "START_SCROLL" });
  if (!resp) {
    statusEl.textContent = "Error — make sure you're on a LinkedIn page";
    statusEl.className = "status";
    startBtn.disabled = false;
    stopBtn.disabled = true;
    return;
  }

  const poll = setInterval(async () => {
    const r = await sendMsg({ type: "GET_EMAILS" });
    if (r && r.emails) {
      renderEmails(r.emails);
    }
  }, 3000);

  stopBtn._poll = poll;
});

stopBtn.addEventListener("click", async () => {
  if (stopBtn._poll) clearInterval(stopBtn._poll);
  const resp = await sendMsg({ type: "STOP_SCROLL" });
  startBtn.disabled = false;
  stopBtn.disabled = true;
  statusEl.textContent = "Stopped";
  statusEl.className = "status";
  if (resp && resp.emails) {
    renderEmails(resp.emails);
  }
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
    statusEl.textContent = "Done — scroll finished";
    statusEl.className = "status";
    renderEmails(msg.emails || []);
  }
});

(async () => {
  const resp = await sendMsg({ type: "GET_EMAILS" });
  if (resp && resp.emails) {
    renderEmails(resp.emails);
  }
})();
