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

  const posts = document.querySelectorAll(
    '[data-testid="expandable-text-box"], [data-view-name="feed-commentary"]'
  );
  let allText = "";
  posts.forEach((el) => {
    allText += " " + el.textContent;
  });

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

function rand(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

let scrolling = false;
let scrollAbort = null;

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

function stopScrolling() {
  scrolling = false;
  if (scrollAbort) scrollAbort.abort();
}

async function humanScroll() {
  scrolling = true;
  const ac = new AbortController();
  scrollAbort = ac;

  let noGrowth = 0;
  let prevHeight = document.documentElement.scrollHeight;

  while (scrolling && !ac.signal.aborted) {
    // Human-like: variable scroll distance
    const scrollPx = rand(400, 900);

    // Smooth scroll to look natural
    window.scrollBy({ top: scrollPx, behavior: "smooth" });

    // Wait for smooth scroll animation to finish
    await sleep(rand(800, 1500));

    // Occasionally pause longer (reading a post)
    if (Math.random() < 0.2) {
      await sleep(rand(2000, 4000));
    }

    // Occasionally scroll back up slightly (like re-reading)
    if (Math.random() < 0.1) {
      window.scrollBy({ top: -rand(100, 250), behavior: "smooth" });
      await sleep(rand(600, 1200));
    }

    // Wait for LinkedIn to lazy-load new content
    await sleep(rand(2500, 4500));

    if (ac.signal.aborted) break;

    const curHeight = document.documentElement.scrollHeight;
    if (curHeight > prevHeight) {
      noGrowth = 0;
      prevHeight = curHeight;
    } else {
      noGrowth++;
    }

    // After no-growth, do one extra long wait in case content is still loading
    if (noGrowth === 2) {
      await sleep(5000);
      const retryHeight = document.documentElement.scrollHeight;
      if (retryHeight > prevHeight) {
        noGrowth = 0;
        prevHeight = retryHeight;
        continue;
      }
    }

    if (noGrowth >= 3) {
      scrolling = false;
      const emails = extractEmails();
      try {
        chrome.runtime.sendMessage({
          type: "SCROLL_DONE",
          emails,
          count: emails.length,
        });
      } catch (_) {}
      return;
    }
  }
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === "START_SCROLL") {
    humanScroll();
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
