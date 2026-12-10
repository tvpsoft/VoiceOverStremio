// Pure logic for the VoiceOver IINA plugin. No dependencies, no host APIs.
function round1(x) {
  return Math.round(x * 10) / 10;
}

function createDucker(opts) {
  var getVolume = opts.getVolume;
  var setVolume = opts.setVolume;
  var ratio = opts.ratio === undefined ? 0.3 : opts.ratio;
  var steps = opts.steps === undefined ? 5 : opts.steps;
  var stepMs = opts.stepMs === undefined ? 40 : opts.stepMs;
  var schedule = opts.schedule || function (fn, ms) { return setTimeout(fn, ms); };

  var ducked = false;
  var restoring = false;
  var base = null;
  var gen = 0;
  var recent = []; // values we set ourselves, to ignore echoes

  function set(v) {
    recent.push(v);
    if (recent.length > 16) recent.shift();
    setVolume(v);
  }

  function finite(x) {
    return typeof x === "number" && isFinite(x);
  }

  // restoring: an un-duck ramp is still pending; base must be retained.
  function rampTo(target, isRestore) {
    var myGen = ++gen;
    var start = getVolume();
    if (!finite(start)) start = target;
    function step(i) {
      if (gen !== myGen) return;
      set(round1(start + ((target - start) * i) / steps));
      if (i < steps) schedule(function () { step(i + 1); }, stepMs);
      else if (isRestore) restoring = false;
    }
    step(1);
  }

  return {
    update: function (speaking) {
      if (speaking) {
        if (ducked) return;
        if (!restoring) {
          var v = getVolume();
          if (!finite(v)) return;
          base = v;
        }
        restoring = false;
        ducked = true;
        rampTo(round1(base * ratio), false);
      } else {
        if (!ducked) return;
        ducked = false;
        restoring = true;
        rampTo(base, true);
      }
    },
    restore: function () {
      if (!ducked && !restoring) return;
      ducked = false;
      restoring = false;
      gen++;
      if (finite(base)) set(base);
    },
    // Takes effect on the next duck; out-of-range clamps to 0..1, non-numbers are ignored.
    setRatio: function (r) {
      if (!finite(r)) return;
      ratio = Math.min(1, Math.max(0, r));
    },
    onUserVolume: function (v) {
      for (var i = 0; i < recent.length; i++) {
        if (Math.abs(v - recent[i]) <= 0.5) return;
      }
      if (ducked || restoring) {
        base = v;
        gen++; // user took over; stop any ramp
        restoring = false;
      }
    },
  };
}

function findExternalSubFile(trackList) {
  if (!Array.isArray(trackList)) return null;
  for (var i = 0; i < trackList.length; i++) {
    var t = trackList[i];
    if (t && t.type === "sub" && t.selected && t.external && t["external-filename"]) {
      return t["external-filename"];
    }
  }
  return null;
}

function buildStatePayload(s) {
  return {
    position: s.position,
    paused: s.paused,
    speed: s.speed,
    sub_delay: s.subDelay,
    sub_file: s.subFile === undefined ? null : s.subFile,
    enabled: s.enabled,
    voice: typeof s.voice === "string" ? s.voice : "",
  };
}

function createReporter(opts) {
  var shown = false;
  return {
    fail: function () {
      if (shown) return;
      shown = true;
      opts.osd("Không kết nối được chương trình thuyết minh");
    },
    ok: function () {
      shown = false;
    },
  };
}

if (typeof module !== "undefined") {
  module.exports = { createDucker: createDucker, findExternalSubFile: findExternalSubFile, buildStatePayload: buildStatePayload, createReporter: createReporter };
}
