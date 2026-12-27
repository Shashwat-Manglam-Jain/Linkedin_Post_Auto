try { importScripts('config.js', 'shared.js'); } catch (e) {}

const BG_TEMPLATES = ["highlights", "professional", "key_highlights", "linkedin_inquiry", "direct", "simple", "formal", "role_fit"];
const BG_THIRTY_DAYS = 30 * 24 * 60 * 60 * 1000;

let sendJob = null;

async function bgGetLocalDB() {
  const data = await chrome.storage.local.get("sentEmails");
  return data.sentEmails || {};
}

async function bgSaveToLocalDB(email, roleKey, status) {
  const db = await bgGetLocalDB();
  db[email.toLowerCase().trim() + "|" + roleKey] = { role: roleKey, date: new Date().toISOString(), status };
  await chrome.storage.local.set({ sentEmails: db });
}

async function bgCheckEmail(email) {
  const db = await bgGetLocalDB();
  const normalEmail = email.toLowerCase().trim();
  for (const [key, entry] of Object.entries(db)) {
    const pipeIdx = key.lastIndexOf("|");
    if (pipeIdx === -1) continue;
    if (key.substring(0, pipeIdx) !== normalEmail) continue;
    if (entry.status === "fail" || entry.status === "pending") continue;
    const age = Date.now() - new Date(entry.date).getTime();
    if (age < BG_THIRTY_DAYS) return "skip";
  }
  return "new";
}

async function bgPushToGitHub() {
  const token = typeof getGitHubToken === "function" ? getGitHubToken() : null;
  if (!token) return { pushed: 0, error: "No token in config.js" };

  try {
    const getResp = await fetch(
      `https://api.github.com/repos/${GITHUB_REPO}/contents/${GITHUB_DB_PATH}`,
      { headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github.v3+json" } }
    );
    if (!getResp.ok) return { pushed: 0, error: `GitHub GET failed: ${getResp.status}` };

    const fileData = await getResp.json();
    const sha = fileData.sha;
    const existingContent = JSON.parse(decodeURIComponent(escape(atob(fileData.content.replace(/\n/g, "")))));
    const githubIndex = new Map();
    existingContent.forEach((r, i) => {
      githubIndex.set(`${(r.email || "").toLowerCase().trim()}|${r.role_key || "software_engineer"}`, i);
    });

    const localDB = await bgGetLocalDB();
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
          sha,
        }),
      }
    );

    if (!putResp.ok) return { pushed: 0, error: `Push failed: ${putResp.status}` };
    return { pushed: changed, total: merged.length };
  } catch (e) {
    return { pushed: 0, error: e.message };
  }
}

function broadcast(data) {
  chrome.runtime.sendMessage({ type: "BG_PROGRESS", ...data }).catch(() => {});
}

async function runSendJob(candidates, settings) {
  sendJob = {
    running: true,
    total: candidates.length,
    current: 0,
    sent: 0,
    failed: 0,
    skipped: 0,
    statuses: {},
    message: "Starting...",
  };
  broadcast(sendJob);

  let counter = settings.templateCounter || 0;

  for (let i = 0; i < candidates.length; i++) {
    if (!sendJob.running) break;

    const { email, role: roleKey } = candidates[i];
    sendJob.current = i + 1;

    const freshCheck = await bgCheckEmail(email);
    if (freshCheck === "skip") {
      sendJob.skipped++;
      sendJob.statuses[email] = "skip";
      sendJob.message = `Skipped ${i + 1}/${candidates.length}: ${email}`;
      broadcast(sendJob);
      continue;
    }

    if (settings.shouldValidate) {
      sendJob.message = `Validating ${i + 1}/${candidates.length}: ${email}`;
      broadcast(sendJob);
      try {
        const vResp = await authFetch(`${API_URL}/validate-email`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, skip_smtp: true }),
        });
        const vData = await vResp.json();
        if ((vData.score ?? 0) < 50) {
          sendJob.skipped++;
          sendJob.statuses[email] = "invalid";
          broadcast(sendJob);
          continue;
        }
      } catch {}
    }

    await bgSaveToLocalDB(email, roleKey, "pending");

    const template = BG_TEMPLATES[counter % BG_TEMPLATES.length];
    counter++;

    const roleName = (typeof ROLE_TITLES !== "undefined" && ROLE_TITLES[roleKey]) || roleKey;
    sendJob.message = `Sending ${i + 1}/${candidates.length}: ${email} (${roleName} / ${template})`;
    broadcast(sendJob);

    try {
      const form = new URLSearchParams();
      form.append("to_email", email);
      form.append("role_key", roleKey);
      form.append("template_style", template);
      form.append("experience_years", settings.experienceYears || "4");
      form.append("hr_name", "");
      form.append("company_name", "");
      form.append("skip_validation", settings.shouldValidate ? "false" : "true");

      const resp = await authFetch(`${API_URL}/send-direct`, { method: "POST", body: form });

      if (!resp.ok) {
        sendJob.failed++;
        sendJob.statuses[email] = "fail";
        await bgSaveToLocalDB(email, roleKey, "fail");
      } else {
        const result = await resp.json();
        if (result.status === "sent") {
          sendJob.sent++;
          sendJob.statuses[email] = "sent";
          await bgSaveToLocalDB(email, roleKey, "sent");
        } else {
          sendJob.failed++;
          sendJob.statuses[email] = "fail";
          await bgSaveToLocalDB(email, roleKey, "fail");
        }
      }
    } catch (e) {
      sendJob.failed++;
      sendJob.statuses[email] = "fail";
      await bgSaveToLocalDB(email, roleKey, "fail");
    }

    broadcast(sendJob);

    if (i < candidates.length - 1 && sendJob.running) {
      await new Promise((r) => setTimeout(r, 2000 + Math.random() * 3000));
    }
  }

  await chrome.storage.local.set({ templateCounter: counter });

  if (sendJob.sent > 0) {
    sendJob.message = `Syncing to GitHub... (Sent: ${sendJob.sent})`;
    broadcast(sendJob);
    const pushResult = await bgPushToGitHub();
    if (pushResult.error) {
      sendJob.message = `Done! Sent: ${sendJob.sent} | Failed: ${sendJob.failed} | Skipped: ${sendJob.skipped} | Sync failed`;
    } else {
      sendJob.message = `Done! Sent: ${sendJob.sent} | Failed: ${sendJob.failed} | Skipped: ${sendJob.skipped} | ↑${pushResult.pushed} synced`;
    }
  } else {
    sendJob.message = `Done! Sent: ${sendJob.sent} | Failed: ${sendJob.failed} | Skipped: ${sendJob.skipped}`;
  }

  sendJob.running = false;
  broadcast(sendJob);
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === "BG_START_SEND") {
    runSendJob(msg.candidates, msg.settings);
    sendResponse({ status: "started" });
    return true;
  }
  if (msg.type === "BG_GET_STATUS") {
    sendResponse(sendJob || { running: false });
    return true;
  }
  if (msg.type === "BG_STOP_SEND") {
    if (sendJob) sendJob.running = false;
    sendResponse({ status: "stopped" });
    return true;
  }
  return false;
});
