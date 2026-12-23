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

function doScroll(px) {
  const target = Math.min(getScrollTop() + px, getScrollHeight());
  window.scrollTo({ top: target, behavior: "smooth" });
}

async function humanScroll() {
  scrolling = true;
  const ac = new AbortController();
  scrollAbort = ac;

  let noGrowth = 0;
  let prevPos = getScrollTop();

  while (scrolling && !ac.signal.aborted) {
    const scrollPx = rand(400, 800);
    const beforePos = getScrollTop();

    doScroll(scrollPx);
    await sleep(rand(900, 1600));

    // Verify scroll actually moved
    const afterPos = getScrollTop();
    if (Math.abs(afterPos - beforePos) < 10) {
      // scrollTo didn't work — force it
      window.scroll(0, beforePos + scrollPx);
      await sleep(500);
    }

    if (Math.random() < 0.18) {
      await sleep(rand(1500, 3500));
    }

    if (Math.random() < 0.1) {
      doScroll(-rand(80, 200));
      await sleep(rand(500, 1000));
    }

    await sleep(rand(2000, 4000));

    if (ac.signal.aborted) break;

    const curPos = getScrollTop();
    const curHeight = getScrollHeight();

    if (curPos > prevPos + 50 || curHeight > prevPos) {
      noGrowth = 0;
    } else if (isNearBottom()) {
      noGrowth++;
    }
    prevPos = curPos;

    if (noGrowth === 2) {
      await sleep(5000);
      doScroll(300);
      await sleep(3000);
      const retryPos = getScrollTop();
      if (retryPos > curPos + 50) {
        noGrowth = 0;
        prevPos = retryPos;
        continue;
      }
    }

    if (noGrowth >= 4) {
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
