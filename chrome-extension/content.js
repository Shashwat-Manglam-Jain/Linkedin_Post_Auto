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

function extractEmails() {
  const seen = new Set();
  const valid = [];

  // Read full text from post containers — includes hidden/truncated content
  const posts = document.querySelectorAll(
    '[data-testid="expandable-text-box"], [data-view-name="feed-commentary"]'
  );
  let allText = "";
  posts.forEach((el) => {
    allText += " " + el.textContent;
  });

  // Fallback: also scan full page text in case selectors miss something
  allText += " " + (document.body.innerText || "");

  const raw = allText.match(EMAIL_RE) || [];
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

async function startScrolling() {
  if (scrolling) return;
  scrolling = true;

  let noGrowth = 0;
  let prevHeight = 0;

  scrollInterval = setInterval(() => {
    if (!scrolling) {
      clearInterval(scrollInterval);
      scrollInterval = null;
      return;
    }

    const scrollPx = 600 + Math.floor(Math.random() * 600);
    window.scrollBy(0, scrollPx);

    setTimeout(() => {
      const curHeight = document.body.scrollHeight;
      if (curHeight > prevHeight) {
        noGrowth = 0;
        prevHeight = curHeight;
      } else {
        noGrowth++;
      }

      if (noGrowth >= 3) {
        stopScrolling();
        const emails = extractEmails();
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
    const emails = extractEmails();
    sendResponse({ status: "stopped", emails, count: emails.length });
  } else if (msg.type === "GET_EMAILS") {
    const emails = extractEmails();
    sendResponse({ emails, count: emails.length });
  }
  return true;
});
