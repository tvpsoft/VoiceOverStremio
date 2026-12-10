// IINA entry. Concatenated after lib.js by scripts/build-plugin.sh, so
// createDucker / findExternalSubFile / buildStatePayload / createReporter are globals.
const { core, mpv, event, http, utils, menu, console, preferences } = iina;

(function () {
  var PORT = 47811;
  var TICK_MS = 250;
  var WATCHDOG_MS = 2000;
  var STOP_WAIT_MS = 1000;
  var enabled = true;
  var APP_NAME = "VoiceOver Stremio";
  var lastVoice = null; // voice the companion last reported; null until the first /state reply
  var timer = null;
  var inFlight = false;
  var reqSeq = 0;
  var sessionOk = false;
  var claim = false; // after a pause: resuming takes the voice-over back from a browser tab
  var sessionPending = false;
  var startSettled = false;
  var loadGen = 0;
  var stopping = null; // in-flight /stop; the next /session waits for it (capped)

  function safe(fn) {
    try { return fn(); } catch (e) { try { console.log("voiceover: " + e); } catch (_) {} }
  }

  function base() {
    var p = safe(function () { return preferences.get("port"); }) || PORT;
    return "http://127.0.0.1:" + p;
  }

  // IINA's http hands options.data to Just, which JSON-encodes the object only when the
  // header is exactly "content-type: application/json" (no charset); otherwise it is form-encoded.
  function postJson(path, body) {
    return http.post(base() + path, { headers: { "Content-Type": "application/json" }, data: body });
  }

  // Duck through a labelled mpv audio filter, not the "volume" property: IINA shows a
  // volume OSD on every property change, and the user's own volume stays untouched.
  // Gain is in percent (100 = unchanged) so the ducker's rounding keeps its precision.
  var DUCK_LABEL = "vo_duck";
  var gain = 100;
  function ensureDuckFilter() {
    var af = safe(function () { return mpv.getNative("af"); });
    var has = false;
    if (Array.isArray(af)) {
      for (var i = 0; i < af.length; i++) if (af[i] && af[i].label === DUCK_LABEL) has = true;
    }
    if (!has) safe(function () { mpv.command("af", ["add", "@" + DUCK_LABEL + ":volume=volume=1"]); });
    gain = 100;
    safe(function () { mpv.command("af-command", [DUCK_LABEL, "volume", "1"]); });
  }
  var ducker = createDucker({
    getVolume: function () { return gain; },
    setVolume: function (v) {
      gain = v;
      mpv.command("af-command", [DUCK_LABEL, "volume", String(v / 100)]);
    },
    schedule: function (fn, ms) { return setTimeout(fn, ms); },
  });
  var reporter = createReporter({ osd: function (m) { safe(function () { core.osd(m); }); } });

  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  function healthy() {
    return http.get(base() + "/health").then(function (r) {
      if (r.statusCode !== 200) return false;
      var d = r.data || {};
      safe(function () { ducker.setRatio(d.duck_ratio); });
      return true;
    }, function () { return false; });
  }

  function postSession() {
    var s = core.status;
    return postJson("/session", { url: s.url, title: s.title })
      .then(function (r) { return r.statusCode === 200; }, function () { return false; });
  }

  async function ensureCompanion(myGen) {
    if (await healthy()) return true;
    safe(function () {
      function startCli() {
        var path = utils.resolvePath(preferences.get("companionPath"));
        utils.exec(path, ["serve"]).catch(function (e) { console.log("voiceover: exec failed " + e); });
      }
      // Prefer the menu bar app (icon, log file); fall back to the bare CLI when it is not installed.
      utils.exec("/usr/bin/open", ["-g", "-a", APP_NAME]).then(function (r) {
        if (!r || r.status !== 0) startCli();
      }, startCli); // not awaited
    });
    for (var i = 0; i < 20; i++) {
      await sleep(500);
      if (myGen !== loadGen) return false;
      if (await healthy()) return true;
    }
    return false;
  }

  async function startSession() {
    var myGen = ++loadGen;
    sessionOk = false;
    sessionPending = true;
    startSettled = false;
    try {
      if (stopping !== null) {
        var pendingStop = stopping;
        stopping = null;
        await Promise.race([pendingStop, sleep(STOP_WAIT_MS)]);
        if (myGen !== loadGen) return;
      }
      var up = await ensureCompanion(myGen);
      if (myGen !== loadGen) return;
      if (up && (await postSession())) { sessionOk = true; reporter.ok(); }
      else reporter.fail();
    } finally {
      if (myGen === loadGen) { sessionPending = false; startSettled = true; }
    }
  }

  function isNum(x) { return typeof x === "number" && isFinite(x); }

  // The voice is shared with the menu bar app: send ours only when the user changed it here,
  // never before we know the companion's (a stale preference must not undo a menu choice).
  function voiceToSend() {
    var pref = safe(function () { return preferences.get("voice"); });
    if (lastVoice === null || typeof pref !== "string" || !pref || pref === lastVoice) return "";
    return pref;
  }

  function mirrorCompanion(d) {
    if (typeof d.voice === "string" && d.voice && d.voice !== lastVoice) {
      lastVoice = d.voice;
      safe(function () { preferences.set("voice", d.voice); });
    }
    if (typeof d.enabled === "boolean") enabled = d.enabled; // toggled from the menu bar
  }

  function tick() {
    if (inFlight || !startSettled) return;
    var payload;
    try {
      var s = core.status;
      payload = buildStatePayload({
        position: s.position,
        paused: s.paused,
        speed: s.speed,
        subDelay: mpv.getNumber("sub-delay"),
        subFile: findExternalSubFile(mpv.getNative("track-list")),
        enabled: enabled,
        voice: voiceToSend(),
      });
    } catch (e) { return; }
    if (!isNum(payload.position) || !isNum(payload.speed) || typeof payload.paused !== "boolean") return;
    if (!isNum(payload.sub_delay)) payload.sub_delay = 0;
    if (payload.paused) claim = true;
    inFlight = true;
    var gen = loadGen;
    var seq = ++reqSeq;
    function stale() { return gen !== loadGen || seq !== reqSeq; }
    setTimeout(function () {
      if (stale() || !inFlight) return;
      inFlight = false;
      reqSeq++; // ignore the hung reply if it ever arrives
      safe(function () { ducker.restore(); });
      reporter.fail();
    }, WATCHDOG_MS);
    postJson("/state", payload).then(function (r) {
      if (stale()) return;
      if (r.statusCode !== 200) throw new Error("status " + r.statusCode);
      var d = r.data || {};
      reporter.ok();
      if (d.inactive) {
        // A browser tab opened its own session since: stay quiet until the user resumes here.
        safe(function () { ducker.restore(); });
        if (!payload.paused && claim && !sessionPending) {
          claim = false;
          sessionPending = true;
          postSession().then(function (ok) { sessionOk = ok; sessionPending = false; });
        }
        return;
      }
      safe(function () { mirrorCompanion(d); });
      safe(function () { ducker.update(!!d.speaking); });
      var osd = d.osd || [];
      for (var i = 0; i < osd.length; i++) (function (m) { safe(function () { core.osd(m); }); })(osd[i]);
      if (typeof d.sub_add === "string" && d.sub_add) {
        // Show the downloaded Vietnamese subtitle in IINA too (selected as the active track).
        safe(function () { mpv.command("sub-add", [d.sub_add, "select", "Tiếng Việt"]); });
      }
      if (!sessionOk && !sessionPending) {
        sessionPending = true; // re-POST /session once after a failed start
        postSession().then(function (ok) { sessionOk = ok; sessionPending = false; });
      }
    }).catch(function () {
      if (stale()) return;
      safe(function () { ducker.restore(); });
      reporter.fail();
    }).then(function () { if (seq === reqSeq) inFlight = false; });
  }

  function stopAll() {
    safe(function () { ducker.restore(); });
    safe(function () { if (timer !== null) { clearInterval(timer); timer = null; } });
    loadGen++;
    inFlight = false;
    startSettled = false;
    stopping = safe(function () { return postJson("/stop", {}).catch(function () {}); }) || null;
  }

  safe(function () {
    event.on("iina.file-loaded", function () {
      safe(function () {
        ensureDuckFilter();
        if (timer === null) timer = setInterval(function () { safe(tick); }, TICK_MS);
        startSession().catch(function () { reporter.fail(); });
      });
    });
    event.on("mpv.end-file", stopAll);
    event.on("iina.window-will-close", stopAll);

    function nudge(delta) {
      safe(function () {
        postJson("/offset", { delta_ms: delta }).then(function (r) {
          if (r.statusCode !== 200) throw new Error("status " + r.statusCode);
          var d = r.data || {};
          core.osd("Độ lệch " + d.device + ": " + d.offset_ms + " ms");
        }).catch(function () { reporter.fail(); });
      });
    }
    menu.addItem(menu.item("Bật/tắt thuyết minh", function () { enabled = !enabled; }, { keyBinding: "Ctrl+Alt+v" }));
    menu.addItem(menu.item("Giọng đọc sớm hơn 50 ms", function () { nudge(-50); }, { keyBinding: "Ctrl+Alt+[" }));
    menu.addItem(menu.item("Giọng đọc muộn hơn 50 ms", function () { nudge(50); }, { keyBinding: "Ctrl+Alt+]" }));
  });
})();
