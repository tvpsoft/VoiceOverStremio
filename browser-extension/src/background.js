// Background (service worker in Chrome, event page in Firefox): the only part that talks to
// the companion on 127.0.0.1. One tab at a time owns the voice-over session.
"use strict";

// Chrome's service worker loads lib.js here; Firefox lists it before this file in the manifest.
if (typeof VoiceOverLib === "undefined" && typeof importScripts === "function") importScripts("lib.js");
var lib = VoiceOverLib;

var BASE = "http://127.0.0.1:47811";
var TIMEOUT_MS = 2500;
var activeTab = null;

async function call(path, body) {
  if (body !== undefined) body = Object.assign({ client: "browser" }, body);
  var ctl = new AbortController();
  var timer = setTimeout(function () { ctl.abort(); }, TIMEOUT_MS);
  try {
    var r = await fetch(BASE + path, body === undefined ? { signal: ctl.signal } : {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: ctl.signal,
    });
    var data = await r.json().catch(function () { return {}; });
    return r.ok ? { ok: true, data: data } : { ok: false, error: "http " + r.status, data: data };
  } catch (e) {
    console.warn("[VoiceOver] %s %s failed: %s", body === undefined ? "GET" : "POST", path, e && e.message);
    return { ok: false, error: "offline" };
  } finally {
    clearTimeout(timer);
  }
}

async function handle(msg, sender) {
  var tab = sender.tab ? sender.tab.id : null;
  switch (msg && msg.kind) {
    case "session": {
      var r = await call("/session", msg.body);
      if (!r.ok) return r;
      activeTab = tab;
      var h = await call("/health");
      return { ok: true, duck_ratio: h.ok ? h.data.duck_ratio : undefined };
    }
    case "state":
      if (tab !== activeTab) {
        // Another tab owns the voice; a tab that starts playing takes it over.
        return msg.body && msg.body.paused ? { ok: false, inactive: true } : { ok: false, needSession: true };
      }
      return call("/state", msg.body);
    case "stop":
      if (tab !== activeTab) return { ok: true };
      activeTab = null;
      return call("/stop", {});
    case "health":
      return call("/health");
    case "timedtext": {
      // Second way to the subtitle: a blocker in the page (e.g. AdGuard rules) may block or
      // rewrite the page's own request, but not this one from the extension.
      if (!lib.isTimedtextUrl(msg.url)) return { ok: false, error: "bad url" };
      try {
        var res = await fetch(msg.url, { credentials: "include", cache: "no-store" });
        return { ok: res.ok, status: res.status, body: res.ok ? await res.text() : "" };
      } catch (e) {
        return { ok: false, error: String(e && e.message) };
      }
    }
    default:
      return { ok: false, error: "unknown" };
  }
}

chrome.runtime.onMessage.addListener(function (msg, sender, reply) {
  handle(msg, sender).then(reply, function (e) { reply({ ok: false, error: String(e) }); });
  return true; // reply asynchronously
});

chrome.tabs.onRemoved.addListener(function (tabId) {
  if (tabId === activeTab) {
    activeTab = null;
    call("/stop", {});
  }
});

// Startup self-check, visible in the extension's console (about:debugging → Inspect).
chrome.permissions.contains({ origins: ["http://127.0.0.1:47811/*", "https://www.youtube.com/*"] }).then(function (has) {
  call("/health").then(function (r) {
    console.info("[VoiceOver] site access %s; companion %s", has ? "granted" : "MISSING", r.ok ? "reachable" : "unreachable (" + r.error + ")");
  });
});
