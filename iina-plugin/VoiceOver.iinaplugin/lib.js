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
  var base = null;
  var gen = 0;
  var recent = []; // values we set ourselves, to ignore echoes

  function set(v) {
    recent.push(v);
    if (recent.length > 16) recent.shift();
    setVolume(v);
  }

  function rampTo(target) {
    var myGen = ++gen;
    var start = getVolume();
    function step(i) {
      if (gen !== myGen) return;
      set(round1(start + ((target - start) * i) / steps));
      if (i < steps) schedule(function () { step(i + 1); }, stepMs);
    }
    step(1);
  }

  return {
    update: function (speaking) {
      if (speaking) {
        if (ducked) return;
        base = getVolume();
        ducked = true;
        rampTo(round1(base * ratio));
      } else {
        if (!ducked) return;
        ducked = false;
        rampTo(base);
      }
    },
    restore: function () {
      if (!ducked) return;
      ducked = false;
      gen++;
      set(base);
    },
    onUserVolume: function (v) {
      for (var i = 0; i < recent.length; i++) {
        if (Math.abs(v - recent[i]) <= 0.5) return;
      }
      if (ducked) {
        base = v;
        gen++; // user took over; stop any ramp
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
