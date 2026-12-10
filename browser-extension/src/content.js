// Content script (isolated world): reports playback to the companion through background.js,
// lowers the video's sound while the voice speaks, and shows short notices on the video.
(function () {
  "use strict";
  if (window.__voiceOverContent) return;
  window.__voiceOverContent = true;
  document.documentElement.setAttribute("data-voiceover-content", "1");

  // The page script normally runs from the manifest (world: MAIN). If this browser did not
  // run it, inject it as page scripts instead.
  setTimeout(function () {
    if (document.documentElement.hasAttribute("data-voiceover-page")) return;
    console.info("[VoiceOver] injecting page script");
    ["lib.js", "page.js"].reduce(function (prev, file) {
      return prev.then(function () {
        return new Promise(function (resolve) {
          var s = document.createElement("script");
          s.src = chrome.runtime.getURL(file);
          s.onload = s.onerror = function () { s.remove(); resolve(); };
          (document.head || document.documentElement).appendChild(s);
        });
      });
    }, Promise.resolve());
  }, 1500);

  var TAG = "voiceover-stremio";
  var TICK_MS = 250;
  var DUCK_DOWN_S = 0.15;
  var DUCK_UP_S = 0.4;

  var settings = { enabled: true, showCaptions: true };
  var subs = null; // {videoId, title, url, cues, source}
  var sessionOk = false;
  var lastSessionTry = 0;
  var inFlight = false;
  var lastPos = 0;
  var offlineShown = false;
  // Another tab may own the voice-over. This tab takes it back only when the user starts
  // playback here (or loads a new video), never continuously: two playing tabs would
  // otherwise restart the session back and forth and the voice would never speak.
  var claim = true;
  document.addEventListener("play", function (ev) {
    if (ev.target && ev.target.tagName === "VIDEO") claim = true;
  }, true);

  function api(msg) {
    return new Promise(function (resolve) {
      try {
        chrome.runtime.sendMessage(msg, function (r) {
          if (chrome.runtime.lastError) resolve({ ok: false, error: "extension" });
          else resolve(r || { ok: false });
        });
      } catch (e) { resolve({ ok: false, error: "extension" }); }
    });
  }

  // -- notices on the video -------------------------------------------
  var osdEl = null, osdTimer = null;
  function osd(text) {
    var host = document.getElementById("movie_player") || document.body;
    if (!osdEl || !osdEl.isConnected) {
      osdEl = document.createElement("div");
      osdEl.setAttribute("style", [
        "position:absolute", "top:16px", "left:16px", "z-index:2147483647", "max-width:70%",
        "padding:8px 12px", "border-radius:8px", "background:rgba(0,0,0,.72)", "color:#fff",
        "font:500 15px/1.35 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif",
        "pointer-events:none", "transition:opacity .3s", "opacity:0",
      ].join(";"));
      host.appendChild(osdEl);
    }
    osdEl.textContent = "🎙 " + text;
    osdEl.style.opacity = "1";
    clearTimeout(osdTimer);
    osdTimer = setTimeout(function () { if (osdEl) osdEl.style.opacity = "0"; }, 3500);
  }

  // -- ducking: a gain node, so YouTube's own volume and its slider stay untouched --------
  var duck = { ctx: null, gain: null, el: null, ratio: 0.3, down: false, failed: false };

  function video() {
    return document.querySelector("#movie_player video.html5-main-video") || document.querySelector("#movie_player video");
  }

  function ensureGain(el) {
    if (duck.failed || !el) return null;
    if (duck.gain && duck.el === el) return duck.gain;
    if (duck.el && duck.el !== el) { duck.gain = null; }
    try {
      if (!duck.ctx) duck.ctx = new AudioContext();
      // Routing the video through Web Audio is permanent for that element; only do it when
      // the context can actually play, or the video would go silent.
      if (duck.ctx.state !== "running") { duck.ctx.resume(); return null; }
      var src = duck.ctx.createMediaElementSource(el);
      var g = duck.ctx.createGain();
      src.connect(g).connect(duck.ctx.destination);
      duck.gain = g; duck.el = el;
      return g;
    } catch (e) {
      duck.failed = true;
      return null;
    }
  }

  function setDuck(on) {
    if (on === duck.down) return;
    var el = video();
    var g = ensureGain(el);
    if (!g) {
      // Fallback: scale the element's volume (restored exactly afterwards).
      if (!el) return;
      if (on) { duck.saved = el.volume; duck.savedEl = el; el.volume = el.volume * duck.ratio; }
      else if (duck.savedEl && duck.saved !== undefined) { duck.savedEl.volume = duck.saved; duck.saved = undefined; }
      duck.down = on;
      return;
    }
    duck.down = on;
    var t = duck.ctx.currentTime;
    g.gain.cancelScheduledValues(t);
    g.gain.setValueAtTime(g.gain.value, t);
    g.gain.linearRampToValueAtTime(on ? duck.ratio : 1, t + (on ? DUCK_DOWN_S : DUCK_UP_S));
  }

  // -- talking to the companion ----------------------------------------
  function isAd() {
    var p = document.getElementById("movie_player");
    return !!(p && p.classList.contains("ad-showing"));
  }

  async function startSession() {
    if (!subs || !subs.cues.length) return;
    lastSessionTry = Date.now();
    var r = await api({ kind: "session", body: { url: subs.url, title: subs.title, cues: subs.cues, source: subs.source } });
    sessionOk = !!r.ok;
    console.info("[VoiceOver] session %s", r.ok ? "started" : "failed: " + (r.error || "?"));
    if (r.ok) {
      offlineShown = false;
      if (typeof r.duck_ratio === "number") duck.ratio = r.duck_ratio;
    } else if (!offlineShown) {
      offlineShown = true;
      osd("Chưa chạy VoiceOver Stremio — hãy mở app trên thanh menu của Mac");
    }
  }

  function mine() {
    var v = new URLSearchParams(location.search).get("v");
    var m = location.pathname.match(/^\/(?:shorts|live)\/([\w-]{6,})/);
    return subs && subs.videoId === (v || (m && m[1]) || "");
  }

  async function tick() {
    if (inFlight || !subs || !subs.cues.length) return;
    if (!mine()) { stopSession(); return; }
    if (!sessionOk) {
      if (Date.now() - lastSessionTry > 3000) await startSession();
      return;
    }
    var el = video();
    if (!el) return;
    var ad = isAd();
    if (!ad) lastPos = el.currentTime;
    var body = {
      position: lastPos,
      paused: ad || el.paused || el.ended || el.readyState < 3,
      speed: el.playbackRate > 0 ? el.playbackRate : 1,
      sub_delay: 0,
      sub_file: null,
      enabled: settings.enabled,
    };
    inFlight = true;
    try {
      var r = await api({ kind: "state", body: body });
      if (!r.ok) {
        setDuck(false);
        if (r.needSession && claim) { claim = false; await startSession(); }
        else if (r.error === "offline") sessionOk = false;
        return;
      }
      var d = r.data || {};
      if (d.inactive) {
        // IINA (or another player) opened the session since; take it back on play only.
        setDuck(false);
        if (claim) { claim = false; await startSession(); }
        return;
      }
      setDuck(!!d.speaking);
      (d.osd || []).forEach(osd);
      if (typeof d.enabled === "boolean" && d.enabled !== settings.enabled) {
        chrome.storage.local.set({ enabled: d.enabled }); // switched from the menu bar
      }
    } finally {
      inFlight = false;
    }
  }

  function stopSession() {
    setDuck(false);
    if (subs) api({ kind: "stop" });
    subs = null;
    sessionOk = false;
  }

  // -- subtitles from page.js ------------------------------------------
  var ERRORS = {
    none: "Video này không có phụ đề để thuyết minh",
    blocked: "Không tải được phụ đề YouTube",
    empty: "Phụ đề YouTube trống",
  };

  // page.js asks us to fetch a subtitle through the extension when its own request came back
  // empty or failed.
  window.addEventListener("message", function (ev) {
    if (ev.source !== window || !ev.data || ev.data.source !== TAG || ev.data.type !== "fetch") return;
    var id = ev.data.id;
    api({ kind: "timedtext", url: String(ev.data.url) }).then(function (r) {
      window.postMessage({ source: TAG + "-content", type: "fetched", id: id, body: (r && r.body) || "",
                           status: r && r.status, error: r && r.error }, location.origin);
    });
  });

  window.addEventListener("message", function (ev) {
    if (ev.source !== window || !ev.data || ev.data.source !== TAG || ev.data.type !== "subs") return;
    var m = ev.data;
    if (!Array.isArray(m.cues) || !m.cues.length) {
      if (subs) stopSession();
      osd(ERRORS[m.error] || "Không lấy được phụ đề YouTube");
      return;
    }
    subs = { videoId: m.videoId, title: m.title, url: m.url, cues: m.cues, source: m.label || "YouTube" };
    sessionOk = false;
    lastSessionTry = 0;
    claim = true;
    startSession();
  });

  function pushSettings() {
    window.postMessage({ source: TAG + "-content", type: "settings", showCaptions: settings.showCaptions }, location.origin);
  }

  chrome.storage.local.get({ enabled: true, showCaptions: true }, function (s) {
    settings = s;
    pushSettings();
  });
  chrome.storage.onChanged.addListener(function (ch, area) {
    if (area !== "local") return;
    if (ch.enabled) settings.enabled = ch.enabled.newValue !== false;
    if (ch.showCaptions) { settings.showCaptions = ch.showCaptions.newValue !== false; pushSettings(); }
  });

  console.info("[VoiceOver] content script ready");
  window.addEventListener("pagehide", stopSession);
  setInterval(tick, TICK_MS);
})();
