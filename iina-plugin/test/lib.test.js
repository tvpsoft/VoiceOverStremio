const test = require("node:test");
const assert = require("node:assert");
const lib = require("../VoiceOver.iinaplugin/lib.js");

function makeVol(initial) {
  const s = { v: initial, sets: [] };
  s.getVolume = () => s.v;
  s.setVolume = (x) => { s.v = x; s.sets.push(x); };
  return s;
}
const sync = (fn) => fn();

test("ducks to 30% and restores", () => {
  const s = makeVol(80);
  const d = lib.createDucker({ getVolume: s.getVolume, setVolume: s.setVolume, schedule: sync });
  d.update(true);
  assert.strictEqual(s.v, 24);
  d.update(true);
  assert.strictEqual(s.sets.length, 5);
  d.update(false);
  assert.strictEqual(s.v, 80);
});

test("ramps in steps", () => {
  const s = makeVol(100);
  const d = lib.createDucker({ getVolume: s.getVolume, setVolume: s.setVolume, schedule: sync });
  d.update(true);
  assert.deepStrictEqual(s.sets, [86, 72, 58, 44, 30]);
});

test("user volume change while ducked becomes new base", () => {
  const s = makeVol(80);
  const d = lib.createDucker({ getVolume: s.getVolume, setVolume: s.setVolume, schedule: sync });
  d.update(true);
  assert.strictEqual(s.v, 24);
  s.v = 50;
  d.onUserVolume(50);
  d.update(false);
  assert.strictEqual(s.v, 50);
});

test("restores volume when companion unreachable", () => {
  const s = makeVol(80);
  const d = lib.createDucker({ getVolume: s.getVolume, setVolume: s.setVolume, schedule: sync });
  d.update(true);
  const n = s.sets.length;
  d.restore();
  assert.strictEqual(s.v, 80);
  assert.strictEqual(s.sets.length, n + 1);
  d.restore();
  assert.strictEqual(s.sets.length, n + 1);
});

test("ignores own setVolume in onUserVolume", () => {
  const s = makeVol(80);
  const d = lib.createDucker({ getVolume: s.getVolume, setVolume: s.setVolume, schedule: sync });
  d.update(true);
  for (const v of s.sets) d.onUserVolume(v);
  d.update(false);
  assert.strictEqual(s.v, 80);
});

test("newer target supersedes ramp in progress", () => {
  const s = makeVol(100);
  const queue = [];
  const d = lib.createDucker({ getVolume: s.getVolume, setVolume: s.setVolume, schedule: (fn) => queue.push(fn) });
  d.update(true);
  queue.shift()();
  d.update(false);
  while (queue.length) queue.shift()();
  assert.strictEqual(s.v, 100);
});

test("findExternalSubFile picks selected external", () => {
  const tl = [
    { id: 1, type: "sub", selected: false, external: true, "external-filename": "/p/b.srt" },
    { id: 2, type: "sub", selected: true, external: true, "external-filename": "/p/a.srt" },
    { id: 1, type: "audio", selected: true },
  ];
  assert.strictEqual(lib.findExternalSubFile(tl), "/p/a.srt");
});

test("findExternalSubFile null for embedded", () => {
  assert.strictEqual(lib.findExternalSubFile([{ id: 1, type: "sub", selected: true, external: false }]), null);
  assert.strictEqual(lib.findExternalSubFile(null), null);
});

test("buildStatePayload maps to snake_case schema", () => {
  assert.deepStrictEqual(
    lib.buildStatePayload({ position: 1.5, paused: false, speed: 1, subDelay: 0.2, subFile: null, enabled: true }),
    { position: 1.5, paused: false, speed: 1, sub_delay: 0.2, sub_file: null, enabled: true, voice: "" }
  );
  assert.strictEqual(lib.buildStatePayload({ voice: "Mai Anh" }).voice, "Mai Anh");
  assert.strictEqual(lib.buildStatePayload({ voice: undefined }).voice, "");
});

test("reporter shows osd once", () => {
  const msgs = [];
  const r = lib.createReporter({ osd: (m) => msgs.push(m) });
  r.fail(); r.fail();
  assert.deepStrictEqual(msgs, ["Không kết nối được chương trình thuyết minh"]);
  r.ok(); r.fail();
  assert.strictEqual(msgs.length, 2);
});

function queued(s) {
  const queue = [];
  const d = lib.createDucker({ getVolume: s.getVolume, setVolume: s.setVolume, schedule: (fn) => queue.push(fn) });
  return { d, queue, drain: () => { while (queue.length) queue.shift()(); } };
}

test("re-duck during un-duck ramp keeps original base", () => {
  const s = makeVol(80);
  const { d, queue, drain } = queued(s);
  d.update(true); drain();
  d.update(false);
  queue.shift()();
  d.update(true); drain();
  d.update(false); drain();
  assert.strictEqual(s.v, 80);
});

test("non-finite volume never reaches setVolume", () => {
  const sets = [];
  const d = lib.createDucker({ getVolume: () => undefined, setVolume: (v) => sets.push(v), schedule: sync });
  d.update(true); d.update(false); d.restore();
  assert.deepStrictEqual(sets, []);
});

test("restore mid duck ramp sets base, no further sets", () => {
  const s = makeVol(80);
  const { d, queue, drain } = queued(s);
  d.update(true);
  queue.shift()();
  d.restore();
  const n = s.sets.length;
  drain();
  assert.strictEqual(s.v, 80);
  assert.strictEqual(s.sets.length, n);
});

test("restore mid un-duck ramp sets base", () => {
  const s = makeVol(80);
  const { d, queue, drain } = queued(s);
  d.update(true); drain();
  d.update(false);
  queue.shift()();
  d.restore();
  const n = s.sets.length;
  drain();
  assert.strictEqual(s.v, 80);
  assert.strictEqual(s.sets.length, n);
});

test("user volume change during un-duck ramp is honored", () => {
  const s = makeVol(80);
  const { d, queue, drain } = queued(s);
  d.update(true); drain();
  d.update(false);
  queue.shift()();
  s.v = 37;
  d.onUserVolume(37);
  const n = s.sets.length;
  drain();
  assert.strictEqual(s.v, 37);
  assert.strictEqual(s.sets.length, n);
  d.update(true); drain();
  assert.strictEqual(s.v, 11.1);
  d.update(false); drain();
  assert.strictEqual(s.v, 37);
});

test("setRatio clamps, ignores non-finite, applies on next duck", () => {
  const s = makeVol(80);
  const d = lib.createDucker({ getVolume: s.getVolume, setVolume: s.setVolume, schedule: sync });
  d.setRatio(0.5);
  d.update(true);
  assert.strictEqual(s.v, 40);
  d.setRatio(0.25); // already ducked: no change until the next duck
  assert.strictEqual(s.v, 40);
  d.update(false);
  assert.strictEqual(s.v, 80);
  d.update(true);
  assert.strictEqual(s.v, 20);
  d.update(false);
  d.setRatio(NaN); d.setRatio(undefined); d.setRatio("0.9");
  d.update(true);
  assert.strictEqual(s.v, 20);
  d.update(false);
  d.setRatio(2);
  d.update(true);
  assert.strictEqual(s.v, 80);
  d.update(false);
  d.setRatio(-1);
  d.update(true);
  assert.strictEqual(s.v, 0);
});
