// Runs in YouTube's own page (world: MAIN) so it can use the player API and see the player's
// caption requests. It finds the Vietnamese (or translated-to-Vietnamese) subtitle of the
// current video and hands it to content.js with window.postMessage. No network beyond
// youtube.com from here.
(function () {
  "use strict";
  if (window.__voiceOverPage) return;
  window.__voiceOverPage = true;
  document.documentElement.setAttribute("data-voiceover-page", "1");

  var lib = window.VoiceOverLib;
  var TAG = "voiceover-stremio";
  var captured = {}; // videoId -> latest timedtext URL the player requested (has its token)

  function note(url) {
    try {
      var s = String(url);
      if (s.indexOf("/api/timedtext") === -1) return;
      var v = lib.videoIdOf(s);
      if (v) captured[v] = lib.betterCapture(captured[v], new URL(s, location.href).toString());
    } catch (e) { /* ignore */ }
  }

  // The player loads captions with XHR (and sometimes fetch): remember those URLs.
  var open = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (method, url) {
    note(url);
    return open.apply(this, arguments);
  };
  var origFetch = window.fetch;
  window.fetch = function (input) {
    note(input && input.url ? input.url : input);
    return origFetch.apply(this, arguments);
  };

  function send(msg) {
    console.info("[VoiceOver] subtitles for %s: %d lines %s", msg.videoId, msg.cues.length, msg.error || msg.label || "");
    msg.source = TAG;
    window.postMessage(msg, location.origin);
  }

  // Fetch through the extension (content.js -> background.js), out of reach of in-page blockers.
  var pending = {}, nextId = 1;
  function extFetch(url) {
    var id = nextId++;
    return new Promise(function (resolve) {
      pending[id] = resolve;
      window.postMessage({ source: TAG, type: "fetch", id: id, url: url }, location.origin);
      setTimeout(function () { if (pending[id]) { delete pending[id]; resolve({ body: "", error: "timeout" }); } }, 10000);
    });
  }

  async function fetchText(url) {
    var body = "", status = 0;
    try {
      var r = await origFetch(url, { credentials: "include" });
      status = r.status;
      body = r.ok ? await r.text() : "";
    } catch (e) { status = String(e); }
    if (body) return { body: body, how: "page " + status };
    var x = await extFetch(url);
    return { body: x.body || "", how: "page " + status + " -> extension " + (x.status || x.error) };
  }

  function player() { return document.getElementById("movie_player"); }
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  function isAd(p) { return !!(p && p.classList && p.classList.contains("ad-showing")); }

  async function waitFor(fn, timeoutMs, stepMs) {
    var end = Date.now() + timeoutMs;
    for (;;) {
      var v = fn();
      if (v) return v;
      if (Date.now() > end) return null;
      await sleep(stepMs || 250);
    }
  }

  var showCaptions = true; // set by content.js from the extension's settings
  var loading = ""; // video id being loaded
  var done = ""; // video id already handed over
  var failed = {}; // video id -> {at, n}: retried later instead of given up on
  var ATTEMPTS = 3;

  async function load(videoId) {
    if (!videoId || loading === videoId || done === videoId) return;
    loading = videoId;
    var t0 = Date.now();
    function step(what) { console.info("[VoiceOver] %s +%dms %s", videoId, Date.now() - t0, what); }
    step("load");
    try {
      var p = await waitFor(function () {
        var q = player();
        return q && q.getPlayerResponse && !isAd(q) && q.getVideoData && q.getVideoData().video_id === videoId ? q : null;
      }, 120000, 500);
      step(p ? "player ready" : "player not ready");
      if (!p || currentId() !== videoId) return;
      var pr = p.getPlayerResponse() || {};
      var title = (pr.videoDetails && pr.videoDetails.title) || document.title.replace(/ - YouTube$/, "");
      var list = (pr.captions && pr.captions.playerCaptionsTracklistRenderer) || {};
      var c = lib.pickTrack(list.captionTracks, list.translationLanguages);
      if (!c) {
        step("no usable track");
        giveUpLater(videoId, title, "none");
        return;
      }
      step("track " + JSON.stringify(c) + " captured-already=" + !!captured[videoId]);
      var before = p.getOption && p.getOption("captions", "track");
      var wasOn = !!(before && before.languageCode);
      // Asking the player for the subtitle makes it request it with its token, which we reuse.
      if (p.loadModule) p.loadModule("captions");
      var cues = [], error = "blocked";
      for (var attempt = 0; attempt < ATTEMPTS && !cues.length; attempt++) {
        if (attempt > 0) {
          // The URL we had gave nothing (e.g. no token yet): make the player fetch again.
          delete captured[videoId];
          p.setOption("captions", "track", {});
          await sleep(300);
        }
        p.setOption("captions", "track", lib.displayTrack(c));
        var url = await waitFor(function () { return captured[videoId]; }, 10000, 200);
        step(url ? "url captured" + (url.indexOf("pot=") === -1 ? " (no token)" : "") : "no timedtext request seen");
        if (!url) continue;
        var got = await fetchText(lib.timedtextUrl(url, c));
        var body = got.body;
        cues = lib.parseJson3(body);
        error = "empty";
        step("fetch " + got.how + " bytes=" + body.length + " cues=" + cues.length);
        if (currentId() !== videoId) return;
      }
      if (!cues.length) {
        giveUpLater(videoId, title, error);
        return;
      }
      if (!showCaptions && !wasOn) p.setOption("captions", "track", {});
      if (currentId() !== videoId) return;
      done = videoId;
      delete failed[videoId];
      send({ type: "subs", videoId: videoId, title: title, url: location.href, cues: cues,
             label: lib.sourceLabel(c), error: "" });
    } catch (e) {
      step("error " + e);
      giveUpLater(videoId, "", "blocked"); // never retry faster than the 20 s pause
    } finally {
      if (loading === videoId) loading = "";
    }
  }

  // Retry a failed video a little later; tell the user only once we really give up.
  function giveUpLater(videoId, title, error) {
    var f = failed[videoId] || { n: 0 };
    failed[videoId] = { at: Date.now(), n: f.n + 1 };
    if (f.n + 1 >= ATTEMPTS) {
      done = videoId;
      send({ type: "subs", videoId: videoId, title: title, url: location.href, cues: [], error: error });
    }
  }

  function currentId() {
    if (location.pathname === "/watch") return new URLSearchParams(location.search).get("v") || "";
    var m = location.pathname.match(/^\/(?:shorts|live)\/([\w-]{6,})/);
    return m ? m[1] : "";
  }

  function check() {
    var id = currentId();
    var f = failed[id];
    if (f && Date.now() - f.at < 20000) return; // retry a failed video after a pause
    if (id !== done && id !== loading) {
      if (!id) done = "";
      if (id) load(id);
    }
  }

  window.addEventListener("message", function (ev) {
    if (ev.source !== window || !ev.data || ev.data.source !== TAG + "-content") return;
    if (ev.data.type === "settings") showCaptions = ev.data.showCaptions !== false;
    if (ev.data.type === "reload") { done = ""; failed = {}; check(); }
    if (ev.data.type === "fetched" && pending[ev.data.id]) {
      var resolve = pending[ev.data.id];
      delete pending[ev.data.id];
      resolve(ev.data);
    }
  });
  console.info("[VoiceOver] page script ready");
  document.addEventListener("yt-navigate-finish", check);
  setInterval(check, 1000);
})();
