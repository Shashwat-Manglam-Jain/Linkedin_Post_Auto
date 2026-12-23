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

  // Grab all visible text from the entire page
  const allText = document.body.innerText || document.body.textContent || "";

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

function getScrollTop() {
  return window.pageYOffset || document.documentElement.scrollTop || document.body.scrollTop || 0;
}

function getScrollHeight() {
  return Math.max(
    document.body.scrollHeight || 0,
    document.documentElement.scrollHeight || 0,
    document.body.offsetHeight || 0,
    document.documentElement.offsetHeight || 0
  );
}

function getViewportHeight() {
  return window.innerHeight || document.documentElement.clientHeight;
}

function isNearBottom() {
  return getScrollTop() + getViewportHeight() >= getScrollHeight() - 200;
}

async function scrollDown(px) {
  const before = getScrollTop();
  const target = before + px;

  window.scrollTo(0, target);
  await sleep(100);

  if (Math.abs(getScrollTop() - before) < 10) {
    window.scroll(0, target);
    await sleep(100);
  }

  if (Math.abs(getScrollTop() - before) < 10) {
    document.documentElement.scrollTop = target;
    document.body.scrollTop = target;
    await sleep(100);
  }

  return getScrollTop() - before;
}

async function humanScroll() {
  scrolling = true;
  const ac = new AbortController();
  scrollAbort = ac;

  let stuckCount = 0;
  let prevHeight = getScrollHeight();

  while (scrolling && !ac.signal.aborted) {
    // Big scroll jumps — roughly 2-3 viewport heights per step
    const vh = getViewportHeight();
    const scrollPx = rand(vh * 2, vh * 3);
    const moved = await scrollDown(scrollPx);

    // Wait 5 seconds for infinite-scroll content to load
    await sleep(5000);

    if (ac.signal.aborted) break;

    const newHeight = getScrollHeight();
    const atBottom = isNearBottom();

    if (newHeight > prevHeight) {
      stuckCount = 0;
      prevHeight = newHeight;
    } else if (moved < 20 && atBottom) {
      stuckCount++;
    } else if (atBottom) {
      stuckCount++;
    } else {
      stuckCount = 0;
    }

    if (stuckCount === 3) {
      await sleep(6000);
      const retryHeight = getScrollHeight();
      if (retryHeight > prevHeight) {
        stuckCount = 0;
        prevHeight = retryHeight;
        continue;
      }
    }

    if (stuckCount >= 4) {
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
