if (window.__emailScraperLoaded && chrome.runtime?.id) {
  /* already injected and extension context still alive */
} else {
window.__emailScraperLoaded = true;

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

  // 1. All visible text on the page
  collect(document.body.innerText || document.body.textContent || "");

  // 2. Input and textarea values (temp mail sites put email in input fields)
  document.querySelectorAll("input, textarea").forEach((el) => {
    collect(el.value);
    collect(el.placeholder);
  });

  // 3. mailto: links
  document.querySelectorAll('a[href^="mailto:"]').forEach((el) => {
    collect(el.href.replace("mailto:", "").split("?")[0]);
  });

  // 4. Attributes that may contain emails
  document.querySelectorAll("[title], [alt], [data-email], [data-clipboard-text], [email], [data-hovercard-id]").forEach((el) => {
    collect(el.getAttribute("title"));
    collect(el.getAttribute("alt"));
    collect(el.getAttribute("data-email"));
    collect(el.getAttribute("data-clipboard-text"));
    collect(el.getAttribute("email"));
    collect(el.getAttribute("data-hovercard-id"));
  });

  // 5. Same-origin iframes (Gmail renders email bodies in iframes)
  document.querySelectorAll("iframe").forEach((iframe) => {
    try {
      const iDoc = iframe.contentDocument || iframe.contentWindow?.document;
      if (iDoc && iDoc.body) {
        collect(iDoc.body.innerText || iDoc.body.textContent || "");
        iDoc.querySelectorAll("input, textarea").forEach((el) => collect(el.value));
      }
    } catch (_) {
      // cross-origin iframe, skip
    }
  });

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

function scrollToBottom() {
  const h = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
  window.scrollTo(0, h);
  document.documentElement.scrollTop = h;
  document.body.scrollTop = h;
}

async function humanScroll() {
  scrolling = true;
  const ac = new AbortController();
  scrollAbort = ac;

  let noGrowth = 0;
  let prevHeight = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);

  while (scrolling && !ac.signal.aborted) {
    scrollToBottom();
    await sleep(5000);

    if (ac.signal.aborted) break;

    const newHeight = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);

    if (newHeight > prevHeight) {
      noGrowth = 0;
      prevHeight = newHeight;
    } else {
      noGrowth++;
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

} // end guard
