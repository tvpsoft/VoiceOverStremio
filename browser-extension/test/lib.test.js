const test = require("node:test");
const assert = require("node:assert");
const lib = require("../src/lib.js");

const T = (languageCode, kind, extra) => Object.assign({ languageCode, kind: kind || undefined, name: { simpleText: languageCode }, isTranslatable: true }, extra);
const VI = [{ languageCode: "vi" }];

test("prefers a human Vietnamese track", () => {
  const c = lib.pickTrack([T("en"), T("vi", "asr"), T("vi")], VI);
  assert.strictEqual(JSON.stringify(c), JSON.stringify({ lang: "vi", kind: "", tlang: "", from: "vi" }));
});

test("then Vietnamese auto-generated", () => {
  assert.strictEqual(lib.pickTrack([T("en", "asr"), T("vi", "asr")], VI).kind, "asr");
});

test("then a human track translated to Vietnamese, English first", () => {
  const c = lib.pickTrack([T("fr"), T("en", "asr"), T("en")], VI);
  assert.strictEqual(JSON.stringify(c), JSON.stringify({ lang: "en", kind: "", tlang: "vi", from: "en" }));
});

test("then the spoken-language auto track, translated", () => {
  const c = lib.pickTrack([T("ja", "asr")], VI);
  assert.strictEqual(JSON.stringify(c), JSON.stringify({ lang: "ja", kind: "asr", tlang: "vi", from: "ja" }));
});

test("no track, or no Vietnamese translation, gives null", () => {
  assert.strictEqual(lib.pickTrack([], VI), null);
  assert.strictEqual(lib.pickTrack([T("en")], [{ languageCode: "fr" }]), null);
  assert.strictEqual(lib.pickTrack([T("en", "", { isTranslatable: false })], VI), null);
});

test("timedtext URL keeps the player's token and swaps language", () => {
  const captured = "https://www.youtube.com/api/timedtext?v=abc&pot=TOKEN&lang=en&kind=asr&fmt=srv3&tlang=fr&signature=s";
  const u = new URL(lib.timedtextUrl(captured, { lang: "vi", kind: "", tlang: "" }));
  assert.strictEqual(u.searchParams.get("pot"), "TOKEN");
  assert.strictEqual(u.searchParams.get("signature"), "s");
  assert.strictEqual(u.searchParams.get("lang"), "vi");
  assert.strictEqual(u.searchParams.get("fmt"), "json3");
  assert.strictEqual(u.searchParams.has("kind"), false);
  assert.strictEqual(u.searchParams.has("tlang"), false);
  const t = new URL(lib.timedtextUrl(captured, { lang: "en", kind: "asr", tlang: "vi" }));
  assert.strictEqual(t.searchParams.get("kind"), "asr");
  assert.strictEqual(t.searchParams.get("tlang"), "vi");
});

test("videoIdOf reads v from timedtext URLs", () => {
  assert.strictEqual(lib.videoIdOf("https://www.youtube.com/api/timedtext?v=abc&lang=en"), "abc");
  assert.strictEqual(lib.videoIdOf("/api/timedtext?v=xyz"), "xyz");
  assert.strictEqual(lib.videoIdOf("not a url at all ::"), "");
});

test("json3 events become cues; blank events dropped; overlaps clipped", () => {
  const j = { events: [
    { tStartMs: 0, dDurationMs: 1000 },
    { tStartMs: 1000, dDurationMs: 5000, segs: [{ utf8: "Hồi" }, { utf8: " đại học" }] },
    { tStartMs: 2000, dDurationMs: 1000, segs: [{ utf8: "\n" }] },
    { tStartMs: 3000, dDurationMs: 2000, segs: [{ utf8: " câu  hai\n" }, { utf8: "dòng hai " }] },
    { tStartMs: 9000, segs: [{ utf8: "cuối" }] },
  ] };
  assert.strictEqual(JSON.stringify(lib.json3ToCues(j)), JSON.stringify([
    { start: 1, end: 3, text: "Hồi đại học" },
    { start: 3, end: 5, text: "câu hai\ndòng hai" },
    { start: 9, end: 11, text: "cuối" },
  ]));
  assert.strictEqual(lib.json3ToCues({}).length, 0);
});

test("source label says where the subtitle came from", () => {
  assert.strictEqual(lib.sourceLabel({ lang: "vi", kind: "", tlang: "", from: "vi" }), "YouTube · tiếng Việt");
  assert.strictEqual(lib.sourceLabel({ lang: "vi", kind: "asr", tlang: "", from: "vi" }), "YouTube · tiếng Việt (tự động)");
  assert.strictEqual(lib.sourceLabel({ lang: "en", kind: "", tlang: "vi", from: "en" }), "YouTube · tự dịch từ en");
  assert.strictEqual(lib.sourceLabel({ lang: "ja", kind: "asr", tlang: "vi", from: "ja" }), "YouTube · tự dịch từ ja (tự động)");
});

test("displayTrack asks the player for the same subtitle", () => {
  assert.strictEqual(JSON.stringify(lib.displayTrack({ lang: "en", kind: "", tlang: "vi" })),
    JSON.stringify({ languageCode: "en", translationLanguage: { languageCode: "vi", languageName: "Tiếng Việt" } }));
  assert.strictEqual(JSON.stringify(lib.displayTrack({ lang: "vi", kind: "asr", tlang: "" })),
    JSON.stringify({ languageCode: "vi", kind: "asr" }));
});

test("betterCapture keeps a URL with the player's token over one without", () => {
  const plain = "https://www.youtube.com/api/timedtext?v=a&lang=en";
  const tok = "https://www.youtube.com/api/timedtext?v=a&lang=en&pot=XYZ";
  assert.strictEqual(lib.betterCapture(undefined, plain), plain);
  assert.strictEqual(lib.betterCapture(plain, tok), tok);
  assert.strictEqual(lib.betterCapture(tok, plain), tok);
  const tok2 = tok.replace("XYZ", "NEW");
  assert.strictEqual(lib.betterCapture(tok, tok2), tok2); // newest token wins
});

test("isTimedtextUrl only accepts YouTube's subtitle endpoint", () => {
  assert.ok(lib.isTimedtextUrl("https://www.youtube.com/api/timedtext?v=a&lang=en&fmt=json3"));
  assert.ok(!lib.isTimedtextUrl("https://evil.example/api/timedtext?v=a"));
  assert.ok(!lib.isTimedtextUrl("https://www.youtube.com/youtubei/v1/player"));
  assert.ok(!lib.isTimedtextUrl("http://www.youtube.com/api/timedtext?v=a"));
  assert.ok(!lib.isTimedtextUrl("not a url"));
});

test("parseJson3 turns a non-subtitle answer into no cues instead of throwing", () => {
  assert.deepStrictEqual(lib.parseJson3("<html>sorry</html>"), []);
  assert.deepStrictEqual(lib.parseJson3(""), []);
  assert.strictEqual(lib.parseJson3(JSON.stringify({ events: [{ tStartMs: 0, dDurationMs: 1000, segs: [{ utf8: "Xin chào" }] }] })).length, 1);
});
