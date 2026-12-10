const test = require("node:test");
const assert = require("node:assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const lib = fs.readFileSync(path.join(__dirname, "../VoiceOver.iinaplugin/lib.js"), "utf8");
const main = fs.readFileSync(path.join(__dirname, "../src/main.src.js"), "utf8");
const flush = () => new Promise((r) => setImmediate(r));

function setup(opts = {}) {
  const posts = [], osd = [], handlers = {}, timers = [], sets = [], commands = [];
  let healthOk = opts.healthOk !== false;
  let volume = 100;
  const status = { position: 1, paused: false, speed: 1, url: "http://x/a.mkv", title: "A" };
  const pending = [], stopPending = [];
  const respond = opts.respond || ((p) => (p === "/state" ? { statusCode: 200, data: { speaking: false, osd: [] } } : { statusCode: 200, data: {} }));
  const iina = {
    core: { osd: (m) => osd.push(m), status },
    mpv: {
      getNumber: (k) => (k === "volume" ? volume : 0),
      getNative: () => [],
      set: (k, v) => { if (k === "volume") { volume = v; sets.push(v); } },
      command: (name, args) => {
        commands.push([name, args]);
        if (name === "af-command" && args[0] === "vo_duck" && args[1] === "volume") {
          volume = Math.round(Number(args[2]) * 1000) / 10; sets.push(volume);
        }
      },
    },
    event: { on: (n, f) => { handlers[n] = f; } },
    http: {
      get: () => (healthOk ? Promise.resolve({ statusCode: 200, data: opts.health || {} }) : Promise.reject(new Error("down"))),
      post: (url, o) => {
        const p = url.replace(/^http:\/\/127.0.0.1:\d+/, "");
        posts.push({ path: p, options: o });
        if (opts.hold && p === "/state") return new Promise((res) => pending.push(() => res(respond(p))));
        if (opts.holdStop && p === "/stop") return new Promise((res) => stopPending.push(() => res(respond(p))));
        return Promise.resolve(respond(p));
      },
    },
    utils: { exec: () => Promise.resolve(), resolvePath: (x) => x },
    menu: { addItem() {}, item: () => ({}) },
    console: { log() {} },
    preferences: { get: (k) => (k === "port" ? 47811 : k === "voice" ? opts.voice : "~/x") },
  };
  const ctx = {
    iina, module: undefined,
    setTimeout: (fn, ms) => { timers.push({ fn, ms, on: true }); return timers.length; },
    setInterval: (fn, ms) => { timers.push({ fn, ms, on: true, iv: true }); return timers.length; },
    clearInterval: (id) => { timers[id - 1].on = false; },
  };
  vm.createContext(ctx);
  vm.runInContext(lib + "\n" + main, ctx);
  const interval = () => timers.find((t) => t.iv && t.on);
  return {
    posts, osd, handlers, timers, status, sets, pending, stopPending, commands,
    volume: () => volume, setHealth: (v) => { healthOk = v; },
    tick: () => interval().fn(),
    hasInterval: () => !!interval(),
  };
}

test("all POSTs use exact JSON header and object body", async () => {
  const t = setup();
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  t.tick(); await flush();
  t.handlers["mpv.end-file"](); await flush();
  assert.ok(t.posts.length >= 3);
  for (const p of t.posts) {
    assert.strictEqual(JSON.stringify(p.options.headers), JSON.stringify({ "Content-Type": "application/json" }));
    assert.strictEqual(typeof p.options.data, "object");
  }
});

test("late /state reply after window close does not change volume", async () => {
  const t = setup({ hold: true, respond: (p) => ({ statusCode: 200, data: { speaking: true, osd: [] } }) });
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  t.tick(); await flush();
  assert.strictEqual(t.pending.length, 1);
  t.handlers["iina.window-will-close"]();
  t.pending[0](); for (let i = 0; i < 6; i++) await flush();
  assert.ok(t.sets.every((v) => v === 100));
  assert.strictEqual(t.volume(), 100);
});

test("ducking uses the vo_duck audio filter, never the volume property", async () => {
  const t = setup({ respond: (p) => (p === "/state" ? { statusCode: 200, data: { speaking: true, osd: [] } } : { statusCode: 200, data: {} }) });
  let propSets = 0;
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  t.tick(); await flush();
  for (let i = 0; i < 10; i++) {
    const ramp = t.timers.filter((x) => x.ms === 40 && x.on);
    for (const r of ramp) { r.on = false; r.fn(); }
  }
  const adds = t.commands.filter((c) => c[0] === "af");
  assert.strictEqual(JSON.stringify(adds), JSON.stringify([["af", ["add", "@vo_duck:volume=volume=1"]]]));
  assert.strictEqual(t.volume(), 30);
  assert.strictEqual(t.handlers["mpv.volume.changed"], undefined);
});

test("no fail OSD while startup health polling unsettled", async () => {
  const t = setup({ healthOk: false });
  t.handlers["iina.file-loaded"]();
  await flush();
  t.tick(); t.tick(); await flush();
  assert.strictEqual(t.posts.filter((p) => p.path === "/state").length, 0);
  assert.strictEqual(t.osd.length, 0);
});

test("NaN position tick sends nothing", async () => {
  const t = setup();
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  t.status.position = NaN;
  t.tick(); await flush();
  assert.strictEqual(t.posts.filter((p) => p.path === "/state").length, 0);
  assert.strictEqual(t.osd.length, 0);
});

test("hung /state triggers watchdog: restore + fail OSD", async () => {
  const t = setup({ hold: true });
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  t.tick(); await flush();
  const wd = t.timers.filter((x) => x.ms === 2000).pop();
  wd.fn(); await flush();
  assert.strictEqual(JSON.stringify(t.osd), JSON.stringify(["Không kết nối được chương trình thuyết minh"]));
  t.tick(); await flush();
  assert.strictEqual(t.posts.filter((p) => p.path === "/state").length, 2);
});

test("duck_ratio from /health sets the duck level", async () => {
  const t = setup({ health: { ok: true, engine: "x", duck_ratio: 0.5 },
    respond: (p) => (p === "/state" ? { statusCode: 200, data: { speaking: true, osd: [] } } : { statusCode: 200, data: {} }) });
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  t.tick(); await flush();
  for (let i = 0; i < 10; i++) {
    const ramp = t.timers.filter((x) => x.ms === 40 && x.on);
    for (const r of ramp) { r.on = false; r.fn(); }
  }
  assert.strictEqual(t.volume(), 50);
});

test("/stop resolves before the next /session is posted", async () => {
  const t = setup({ holdStop: true });
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  t.handlers["mpv.end-file"]();
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  const paths = () => t.posts.map((p) => p.path);
  assert.deepStrictEqual(paths(), ["/session", "/stop"]);
  t.stopPending[0]();
  for (let i = 0; i < 6; i++) await flush();
  assert.deepStrictEqual(paths(), ["/session", "/stop", "/session"]);
});

test("hung /stop delays the next /session by at most ~1 s", async () => {
  const t = setup({ holdStop: true });
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  t.handlers["mpv.end-file"]();
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  assert.strictEqual(t.posts.filter((p) => p.path === "/session").length, 1);
  const cap = t.timers.filter((x) => x.ms === 1000 && x.on).pop();
  cap.fn();
  for (let i = 0; i < 6; i++) await flush();
  assert.strictEqual(t.posts.filter((p) => p.path === "/session").length, 2);
});

test("sub_add in /state reply loads and selects the subtitle in IINA", async () => {
  const t = setup({ respond: (p) => (p === "/state"
    ? { statusCode: 200, data: { speaking: false, osd: [], sub_add: "/c/subs/a.srt" } }
    : { statusCode: 200, data: {} }) });
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  t.tick(); await flush(); await flush();
  assert.strictEqual(JSON.stringify(t.commands.filter((c) => c[0] === "sub-add")), JSON.stringify([["sub-add", ["/c/subs/a.srt", "select", "Tiếng Việt"]]]));
});

test("voice preference is sent with every /state", async () => {
  const t = setup({ voice: "Mai Anh" });
  t.handlers["iina.file-loaded"]();
  for (let i = 0; i < 6; i++) await flush();
  t.tick(); await flush();
  const st = t.posts.filter((p) => p.path === "/state");
  assert.strictEqual(st.length, 1);
  assert.strictEqual(st[0].options.data.voice, "Mai Anh");
});
