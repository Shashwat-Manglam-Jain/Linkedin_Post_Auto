const EMAIL_RE = /[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}/g;

const SKIP_DOMAINS = new Set([
  "example.com", "sentry.io", "wixpress.com", "github.com",
  "linkedin.com", "licdn.com", "facebook.com", "twitter.com",
  "instagram.com", "googlemail.com", "aol.com",
  "mailinator.com", "yopmail.com", "tempmail.com",
  "naukri.com", "indeed.com", "monster.com",
  "sentry-next.wixpress.com", "email.com",
]);

const SKIP_PREFIXES = new Set([
  "noreply", "no-reply", "support", "test", "demo", "spam",
  "unsubscribe", "newsletter", "notifications", "alert",
  "feedback", "abuse", "postmaster", "webmaster", "admin",
  "mailer-daemon", "donotreply", "bounces", "devnull",
]);

const FILE_EXT_RE = /\.(png|jpg|gif|svg|css|js)$/i;

function isValidEmail(email) {
  const lower = email.toLowerCase();
  const atIdx = lower.indexOf("@");
  if (atIdx === -1) return false;
  const local = lower.slice(0, atIdx);
  const domain = lower.slice(atIdx + 1);
  if (SKIP_DOMAINS.has(domain)) return false;
  if (SKIP_PREFIXES.has(local)) return false;
  for (const prefix of SKIP_PREFIXES) {
    if (local.startsWith(prefix + ".") || local.startsWith(prefix + "+")) return false;
  }
  if (FILE_EXT_RE.test(lower)) return false;
  if (local.length < 3 || domain.length < 4) return false;
  return true;
}

function expandAllPosts() {
  const buttons = document.querySelectorAll(
    'button[data-testid="expandable-text-button"], button.gjwkcb'
  );
  let clicked = 0;
  buttons.forEach((btn) => {
    const text = btn.innerText.toLowerCase().trim();
    if (text.includes("more")) {
      btn.click();
      clicked++;
    }
  });
  return clicked;
}

function extractEmails() {
  const text = document.body.innerText || "";
  const raw = text.match(EMAIL_RE) || [];
  const seen = new Set();
  const valid = [];
  for (const e of raw) {
    const lower = e.toLowerCase().trim();
    if (!seen.has(lower) && isValidEmail(lower)) {
      seen.add(lower);
      valid.push(lower);
    }
  }
  return valid;
}

let scrolling = false;
let scrollInterval = null;

function stopScrolling() {
  scrolling = false;
  if (scrollInterval) {
    clearInterval(scrollInterval);
    scrollInterval = null;
  }
}

async function expandAndExtract() {
  expandAllPosts();
  await new Promise((r) => setTimeout(r, 1500));
  expandAllPosts();
  await new Promise((r) => setTimeout(r, 500));
  return extractEmails();
}

async function startScrolling() {
  if (scrolling) return;
  scrolling = true;

  let noGrowth = 0;
  let prevHeight = 0;

  scrollInterval = setInterval(async () => {
    if (!scrolling) {
      clearInterval(scrollInterval);
      scrollInterval = null;
      return;
    }

    expandAllPosts();

    const scrollPx = 600 + Math.floor(Math.random() * 600);
    window.scrollBy(0, scrollPx);

    setTimeout(async () => {
      const curHeight = document.body.scrollHeight;
      if (curHeight > prevHeight) {
        noGrowth = 0;
        prevHeight = curHeight;
      } else {
        noGrowth++;
      }

      if (noGrowth >= 3) {
        stopScrolling();
        const emails = await expandAndExtract();
        chrome.runtime.sendMessage({
          type: "SCROLL_DONE",
          emails: emails,
          count: emails.length,
        });
      }
    }, 3000);
  }, 5000);
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === "START_SCROLL") {
    startScrolling();
    sendResponse({ status: "scrolling" });
  } else if (msg.type === "STOP_SCROLL") {
    stopScrolling();
    expandAndExtract().then((emails) => {
      chrome.runtime.sendMessage({
        type: "SCROLL_DONE",
        emails,
        count: emails.length,
      });
    });
    sendResponse({ status: "stopping" });
  } else if (msg.type === "GET_EMAILS") {
    const emails = extractEmails();
    sendResponse({ emails, count: emails.length });
  }
  return true;
});
