// Pure helpers shared by the page script and the tests (no browser APIs here).
(function (root) {
  "use strict";

  var VI = "vi";

  function isVi(code) { return typeof code === "string" && (code === VI || code.indexOf(VI + "-") === 0); }
  function isAsr(t) { return t.kind === "asr"; }

  function choice(t, tlang) {
    return { lang: t.languageCode, kind: isAsr(t) ? "asr" : "", tlang: tlang, from: t.languageCode };
  }

  // Which YouTube caption track to read: Vietnamese if there is one (human first), else a
  // track YouTube can translate to Vietnamese (human first, English first, then the
  // auto-generated track of the spoken language). null when there is nothing usable.
  function pickTrack(tracks, translationLanguages) {
    tracks = Array.isArray(tracks) ? tracks : [];
    var viHuman = tracks.filter(function (t) { return isVi(t.languageCode) && !isAsr(t); });
    if (viHuman.length) return choice(viHuman[0], "");
    var viAuto = tracks.filter(function (t) { return isVi(t.languageCode); });
    if (viAuto.length) return choice(viAuto[0], "");
    var canVi = (translationLanguages || []).some(function (l) { return isVi(l.languageCode); });
    if (!canVi) return null;
    var translatable = tracks.filter(function (t) { return t.isTranslatable !== false; });
    var human = translatable.filter(function (t) { return !isAsr(t); });
    var en = human.filter(function (t) { return /^en(-|$)/.test(t.languageCode); });
    if (en.length) return choice(en[0], VI);
    if (human.length) return choice(human[0], VI);
    var auto = translatable.filter(isAsr);
    if (auto.length) return choice(auto[0], VI);
    return null;
  }

  // The player's own timedtext request carries a proof-of-origin token; reuse it and change
  // only the language (lang/kind/tlang are not covered by its signature).
  function timedtextUrl(captured, c) {
    var u = new URL(captured, "https://www.youtube.com");
    u.searchParams.set("fmt", "json3");
    u.searchParams.set("lang", c.lang);
    if (c.kind) u.searchParams.set("kind", c.kind); else u.searchParams.delete("kind");
    if (c.tlang) u.searchParams.set("tlang", c.tlang); else u.searchParams.delete("tlang");
    return u.toString();
  }

  function videoIdOf(url) {
    try { return new URL(url, "https://www.youtube.com").searchParams.get("v") || ""; } catch (e) { return ""; }
  }

  function hasToken(url) {
    try { return !!new URL(url, "https://www.youtube.com").searchParams.get("pot"); } catch (e) { return false; }
  }

  // Which captured timedtext URL to keep: one carrying the player's token (pot) beats one
  // without, which YouTube answers with an empty body.
  function betterCapture(old, url) {
    if (!old) return url;
    return hasToken(url) || !hasToken(old) ? url : old;
  }

  // The only URL the background page will fetch for the page script.
  function isTimedtextUrl(url) {
    try {
      var u = new URL(url);
      return u.protocol === "https:" && u.host === "www.youtube.com" && u.pathname === "/api/timedtext";
    } catch (e) { return false; }
  }

  // Cues from a json3 body; anything else (an HTML error page, an empty answer) gives none.
  function parseJson3(body) {
    if (!body) return [];
    try { return json3ToCues(JSON.parse(body)); } catch (e) { return []; }
  }

  var DEFAULT_MS = 2000;

  // YouTube json3 -> [{start, end, text}] in seconds, sorted, without overlaps.
  function json3ToCues(j) {
    var out = [];
    var events = (j && Array.isArray(j.events)) ? j.events : [];
    for (var i = 0; i < events.length; i++) {
      var e = events[i];
      if (!e || !Array.isArray(e.segs) || typeof e.tStartMs !== "number") continue;
      var text = e.segs.map(function (s) { return (s && s.utf8) || ""; }).join("")
        .split("\n").map(function (l) { return l.replace(/\s+/g, " ").trim(); }).filter(Boolean).join("\n");
      if (!text) continue;
      var dur = typeof e.dDurationMs === "number" && e.dDurationMs > 0 ? e.dDurationMs : DEFAULT_MS;
      out.push({ start: e.tStartMs / 1000, end: (e.tStartMs + dur) / 1000, text: text });
    }
    out.sort(function (a, b) { return a.start - b.start; });
    for (var k = 0; k + 1 < out.length; k++) {
      if (out[k].end > out[k + 1].start) out[k].end = Math.max(out[k].start, out[k + 1].start);
    }
    return out;
  }

  function sourceLabel(c) {
    var auto = c.kind === "asr" ? " (tự động)" : "";
    if (!c.tlang) return "YouTube · tiếng Việt" + auto;
    return "YouTube · tự dịch từ " + c.from + auto;
  }

  // Argument for player.setOption("captions", "track", ...) showing the same subtitle.
  function displayTrack(c) {
    var t = { languageCode: c.lang };
    if (c.kind) t.kind = c.kind;
    if (c.tlang) t.translationLanguage = { languageCode: c.tlang, languageName: "Tiếng Việt" };
    return t;
  }

  var api = {
    pickTrack: pickTrack, isTimedtextUrl: isTimedtextUrl, betterCapture: betterCapture, timedtextUrl: timedtextUrl, videoIdOf: videoIdOf,
    json3ToCues: json3ToCues, parseJson3: parseJson3, sourceLabel: sourceLabel, displayTrack: displayTrack,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.VoiceOverLib = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
