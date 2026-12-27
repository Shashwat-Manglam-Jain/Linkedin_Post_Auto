const FOLLOWUP_TEMPLATES = [
  {
    subject: "Following up \u2013 {role} Application | Shashwat Manglam Jain",
    body:
      "Hi {hr_name},\n\n" +
      "I had shared my resume earlier for the {role} opportunity{at_company}. " +
      "I wanted to follow up and check if you had a chance to review it.\n\n" +
      "I am available for a discussion at your convenience. " +
      "Please let me know if any additional details are needed.\n\n" +
      "Looking forward to hearing from you.\n\n" +
      "Best regards,\n" +
      "Shashwat Manglam Jain\n" +
      "+91 9424422001 | shashwat100k@gmail.com",
  },
  {
    subject: "Quick follow-up \u2013 {role} Position",
    body:
      "Hi {hr_name},\n\n" +
      "Just following up on my application for the {role} role{at_company}.\n\n" +
      "I believe my experience in Python backend development and AI/ML engineering " +
      "could be a good fit. Happy to connect whenever convenient.\n\n" +
      "Regards,\n" +
      "Shashwat Manglam Jain\n" +
      "shashwat100k@gmail.com | +91 9424422001",
  },
  {
    subject: "Re: {role} Application \u2013 Any update?",
    body:
      "Hi {hr_name},\n\n" +
      "I hope you are doing well. I am writing to follow up on my earlier email " +
      "regarding the {role} opportunity{at_company}.\n\n" +
      "I remain very interested in the position and would appreciate any update " +
      "on the application status.\n\n" +
      "Thank you for your time.\n\n" +
      "Best regards,\n" +
      "Shashwat Manglam Jain",
  },
];

const DATE_FILTERS = [
  { label: "Past 7 days", days: 7 },
  { label: "Past 14 days", days: 14 },
  { label: "Past 21 days", days: 21 },
  { label: "Past 28 days", days: 28 },
  { label: "Past 35 days", days: 35 },
  { label: "Past 42 days", days: 42 },
  { label: "Past 48 days", days: 48 },
];

const filterSelect = document.getElementById("filterSelect");
const loadBtn = document.getElementById("loadBtn");
const sendFollowupBtn = document.getElementById("sendFollowupBtn");
const emailListEl = document.getElementById("emailList");
const statusEl = document.getElementById("status");
const progressBar = document.getElementById("progressBar");
const progressFill = document.getElementById("progressFill");
const countEl = document.getElementById("count");

let followupRecords = [];
let allRecords = [];
let templateCounter = 0;

const _counterReady = (async () => {
  const data = await chrome.storage.local.get("followupCounter");
  templateCounter = data.followupCounter || 0;
})().catch(() => {});

async function saveFollowupCounter() {
  await chrome.storage.local.set({ followupCounter: templateCounter });
}

document.getElementById("backBtn").addEventListener("click", () => window.close());

loadBtn.addEventListener("click", loadEmails);

async function loadEmails() {
  const days = parseInt(filterSelect.value);
  loadBtn.disabled = true;
  statusEl.textContent = "Fetching from GitHub...";
  statusEl.className = "status active";

  try {
    allRecords = await fetchGitHubDB();
    const cutoff = Date.now() - days * 24 * 60 * 60 * 1000;

    followupRecords = allRecords.filter((r) => {
      if (r.status !== "sent") return false;
      if (r.followup_sent_at) return false;
      const sentTime = new Date(r.sent_at).getTime();
      if (isNaN(sentTime)) return false;
      return sentTime >= cutoff;
    });

    renderEmails();
    statusEl.textContent = `Found ${followupRecords.length} emails needing follow-up`;
    statusEl.className = "status";
    countEl.innerHTML = `${followupRecords.length} <span>emails to follow up</span>`;
    countEl.style.display = followupRecords.length > 0 ? "block" : "none";
    sendFollowupBtn.disabled = followupRecords.length === 0;
  } catch (e) {
    statusEl.textContent = `Error: ${e.message}`;
    statusEl.className = "status";
  }
  loadBtn.disabled = false;
}

function renderEmails() {
  emailListEl.innerHTML = "";
  if (followupRecords.length === 0) {
    emailListEl.innerHTML = '<div class="empty">No emails need follow-up for this period.</div>';
    return;
  }

  followupRecords.forEach((r, idx) => {
    const role = ROLE_TITLES[r.role_key] || r.role_key || "Software Engineer";
    const sentDate = new Date(r.sent_at).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
    const daysAgo = Math.floor((Date.now() - new Date(r.sent_at).getTime()) / (24 * 60 * 60 * 1000));

    const safeEmail = esc(r.email);
    const safeCompany = esc(r.company || "Unknown");
    const safeRole = esc(role);

    const item = document.createElement("div");
    item.className = "email-item";
    item.dataset.email = r.email;
    item.innerHTML = `
      <div class="e-main">
        <span class="e-email">${safeEmail}</span>
        <span class="e-company">${safeCompany}</span>
      </div>
      <div class="e-meta">
        <span class="role-tag">${safeRole}</span>
        <span class="date-tag">${esc(sentDate)} (${daysAgo}d ago)</span>
      </div>
      <span class="e-status" data-idx="${idx}"></span>
    `;
    emailListEl.appendChild(item);
  });
}

function formatTemplate(tpl, record) {
  const role = ROLE_TITLES[record.role_key] || record.role_key || "Software Engineer";
  const hrName = sanitize(record.hr_name || "Team");
  const atCompany = record.company ? ` at ${sanitize(record.company)}` : "";
  return {
    subject: tpl.subject.replace(/\{role\}/g, role).replace(/\{hr_name\}/g, hrName).replace(/\{at_company\}/g, atCompany),
    body: tpl.body.replace(/\{role\}/g, role).replace(/\{hr_name\}/g, hrName).replace(/\{at_company\}/g, atCompany),
  };
}

sendFollowupBtn.addEventListener("click", async () => {
  if (followupRecords.length === 0) return;

  await _counterReady;
  sendFollowupBtn.disabled = true;
  loadBtn.disabled = true;
  progressBar.classList.add("show");
  progressFill.style.width = "0%";

  let sentCount = 0;
  let failCount = 0;

  for (let i = 0; i < followupRecords.length; i++) {
    const record = followupRecords[i];
    const pct = Math.round(((i + 1) / followupRecords.length) * 100);
    progressFill.style.width = pct + "%";

    const tpl = FOLLOWUP_TEMPLATES[templateCounter % FOLLOWUP_TEMPLATES.length];
    templateCounter++;
    const msg = formatTemplate(tpl, record);

    statusEl.textContent = `Sending follow-up ${i + 1}/${followupRecords.length}: ${record.email}`;
    statusEl.className = "status active";

    const statusSpan = document.querySelector(`.e-status[data-idx="${i}"]`);

    try {
      const form = new URLSearchParams();
      form.append("to_email", record.email);
      form.append("role_key", record.role_key || "software_engineer");
      form.append("custom_subject", msg.subject);
      form.append("custom_body", msg.body);
      form.append("experience_years", "1");
      form.append("hr_name", record.hr_name || "");
      form.append("company_name", record.company || "");
      form.append("skip_validation", "true");

      const resp = await authFetch(`${API_URL}/send-direct`, { method: "POST", body: form });

      if (!resp.ok) {
        if (statusSpan) { statusSpan.textContent = "FAIL"; statusSpan.className = "e-status fail"; }
        failCount++;
      } else {
        const result = await resp.json();
        if (result.status === "sent") {
          if (statusSpan) { statusSpan.textContent = "SENT"; statusSpan.className = "e-status sent"; }
          record.followup_sent_at = new Date().toISOString();
          sentCount++;
        } else {
          if (statusSpan) { statusSpan.textContent = "FAIL"; statusSpan.className = "e-status fail"; }
          failCount++;
        }
      }
    } catch (e) {
      console.error(`Follow-up error for ${record.email}:`, e);
      if (statusSpan) { statusSpan.textContent = "FAIL"; statusSpan.className = "e-status fail"; }
      failCount++;
    }

    if (i < followupRecords.length - 1) {
      await new Promise((r) => setTimeout(r, 2000 + Math.random() * 3000));
    }
  }

  try { await saveFollowupCounter(); } catch (_) {}

  statusEl.textContent = `Done! Sent: ${sentCount} | Failed: ${failCount}`;
  statusEl.className = "status";

  if (sentCount > 0) {
    statusEl.textContent += " | Pushing to GitHub...";
    const sentFollowups = followupRecords
      .filter((f) => f.followup_sent_at)
      .map((f) => ({ email: f.email, role_key: f.role_key, sent_at: f.sent_at, followup_sent_at: f.followup_sent_at }));
    try { await chrome.storage.local.set({ pendingFollowups: sentFollowups }); } catch (_) {}
    try {
      const freshRecords = await fetchGitHubDB();
      for (const rec of freshRecords) {
        const matched = sentFollowups.find(
          (f) => f.email === rec.email && f.role_key === rec.role_key && f.sent_at === rec.sent_at
        );
        if (matched) rec.followup_sent_at = matched.followup_sent_at;
      }
      await pushGitHubDB(freshRecords);
      try { await chrome.storage.local.remove("pendingFollowups"); } catch (_) {}
      statusEl.textContent = `Done! Sent: ${sentCount} | Failed: ${failCount} | Synced to GitHub`;
    } catch (e) {
      statusEl.textContent = `Done! Sent: ${sentCount} | Failed: ${failCount} | Sync failed: ${e.message}`;
    }
  }

  setTimeout(() => {
    progressBar.classList.remove("show");
    progressFill.style.width = "0%";
  }, 5000);
  sendFollowupBtn.disabled = false;
  loadBtn.disabled = false;
});
