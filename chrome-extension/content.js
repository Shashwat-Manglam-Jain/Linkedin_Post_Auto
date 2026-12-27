// Remove old listener if re-injected after extension reload
if (window.__emailScraperListener) {
  try { chrome.runtime.onMessage.removeListener(window.__emailScraperListener); } catch (_) {}
}
if (window.__emailScrollAbort) {
  try { window.__emailScrollAbort.abort(); } catch (_) {}
}

(function () {

const EMAIL_RE = /[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}/g;
const PHONE_RE = /(?:\+?\d{1,3}[\s\-.]?)?\(?\d{2,4}\)?[\s\-.]?\d{3,4}[\s\-.]?\d{3,4}/g;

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

function isValidPhone(raw) {
  const digits = raw.replace(/\D/g, "");
  if (digits.length < 7 || digits.length > 15) return false;
  if (/^0{4,}/.test(digits)) return false;
  if (/^(\d)\1{6,}$/.test(digits)) return false;
  return true;
}

function extractPhones() {
  const seen = new Set();
  const valid = [];
  const text = document.body.innerText || document.body.textContent || "";
  const matches = text.match(PHONE_RE) || [];
  for (const m of matches) {
    const digits = m.replace(/\D/g, "");
    if (!seen.has(digits) && isValidPhone(m)) {
      seen.add(digits);
      valid.push(m.trim());
    }
  }
  return valid;
}

function extractEmails() {
  const seen = new Set();
  const valid = [];

  function collect(text) {
    if (!text) return;
    const raw = text.match(EMAIL_RE) || [];
    for (const e of raw) {
      const lower = e.toLowerCase().trim();
      if (!seen.has(lower) && isValidEmail(lower)) {
        seen.add(lower);
        valid.push(lower);
      }
    }
  }

  collect(document.body.innerText || document.body.textContent || "");

  document.querySelectorAll("input, textarea").forEach((el) => {
    collect(el.value);
    collect(el.placeholder);
  });

  document.querySelectorAll('a[href^="mailto:"]').forEach((el) => {
    collect(el.href.replace("mailto:", "").split("?")[0]);
  });

  document.querySelectorAll("[title], [alt], [data-email], [data-clipboard-text], [email], [data-hovercard-id]").forEach((el) => {
    collect(el.getAttribute("title"));
    collect(el.getAttribute("alt"));
    collect(el.getAttribute("data-email"));
    collect(el.getAttribute("data-clipboard-text"));
    collect(el.getAttribute("email"));
    collect(el.getAttribute("data-hovercard-id"));
  });

  document.querySelectorAll("iframe").forEach((iframe) => {
    try {
      const iDoc = iframe.contentDocument || iframe.contentWindow?.document;
      if (iDoc && iDoc.body) {
        collect(iDoc.body.innerText || iDoc.body.textContent || "");
        iDoc.querySelectorAll("input, textarea").forEach((el) => collect(el.value));
      }
    } catch (_) {}
  });

  return valid;
}

function rand(min, max) {
  return Math.floor(Math.random() * (max - min + 1)) + min;
}

let scrolling = false;

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

function stopScrolling() {
  scrolling = false;
  if (window.__emailScrollAbort) window.__emailScrollAbort.abort();
}

function findScrollContainer() {
  const selectors = [
    '.scaffold-layout__main',
    '.scaffold-layout__content',
    'main.scaffold-layout__main',
    'main',
  ];
  for (const sel of selectors) {
    const el = document.querySelector(sel);
    if (el && el.scrollHeight > el.clientHeight) return el;
  }
  return null;
}

function getScrollHeight() {
  const container = findScrollContainer();
  if (container) return container.scrollHeight;
  return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
}

function scrollToBottom() {
  const h = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
  window.scrollTo(0, h);
  document.documentElement.scrollTop = h;
  document.body.scrollTop = h;

  const container = findScrollContainer();
  if (container) container.scrollTop = container.scrollHeight;

  const lastItem = document.querySelector(
    '.search-results-container > div:last-child, ' +
    '.reusable-search__entity-result-list > li:last-child, ' +
    '.scaffold-finite-scroll__content > div:last-child'
  );
  if (lastItem) lastItem.scrollIntoView({ behavior: "instant", block: "end" });
}

async function humanScroll() {
  scrolling = true;
  const ac = new AbortController();
  window.__emailScrollAbort = ac;

  let noGrowth = 0;
  let prevHeight = getScrollHeight();

  while (scrolling && !ac.signal.aborted) {
    scrollToBottom();

    // Try clicking LinkedIn "Show more results" button if present
    const showMore = document.querySelector('button.scaffold-finite-scroll__load-button, button[aria-label*="more results"]');
    if (showMore) { showMore.click(); await sleep(2000); }

    await sleep(5000);

    if (ac.signal.aborted) break;

    const newHeight = getScrollHeight();

    if (newHeight > prevHeight) {
      noGrowth = 0;
      prevHeight = newHeight;
    } else {
      noGrowth++;
    }

    if (noGrowth >= 15) {
      scrolling = false;
      const emails = extractEmails();
      const phones = extractPhones();
      try {
        chrome.runtime.sendMessage({
          type: "SCROLL_DONE",
          emails,
          phones,
          count: emails.length,
        });
      } catch (_) {}
      return;
    }
  }
}

function messageHandler(msg, sender, sendResponse) {
  if (msg.type === "START_SCROLL") {
    humanScroll();
    sendResponse({ status: "scrolling" });
  } else if (msg.type === "STOP_SCROLL") {
    stopScrolling();
    const emails = extractEmails();
    const phones = extractPhones();
    sendResponse({ status: "stopped", emails, phones, count: emails.length });
  } else if (msg.type === "GET_EMAILS") {
    const emails = extractEmails();
    const phones = extractPhones();
    sendResponse({ emails, phones, count: emails.length });
  }
  return true;
}

window.__emailScraperListener = messageHandler;
chrome.runtime.onMessage.addListener(messageHandler);

})();
