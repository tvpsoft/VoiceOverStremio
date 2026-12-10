"use strict";
// Not "status": a top-level var of that name is window.status, which is always a string.
var statusEl = document.getElementById("status");
chrome.storage.local.get({ enabled: true, showCaptions: true }, function (s) {
  ["enabled", "showCaptions"].forEach(function (k) {
    var box = document.getElementById(k);
    box.checked = s[k] !== false;
    box.addEventListener("change", function () { var o = {}; o[k] = box.checked; chrome.storage.local.set(o); });
  });
});
var ORIGINS = ["https://www.youtube.com/*", "http://127.0.0.1:47811/*"];
var grant = document.getElementById("grant");

// Firefox (and Chrome when switched off in Site access) may not grant the site access the
// extension needs; ask for it from this click.
grant.addEventListener("click", function () {
  chrome.permissions.request({ origins: ORIGINS }).then(function (ok) {
    if (ok) {
      grant.hidden = true;
      statusEl.className = "";
      statusEl.textContent = "Đã cho phép — hãy tải lại trang YouTube";
      check();
    }
  });
});

function check() {
  chrome.permissions.contains({ origins: ORIGINS }).then(function (has) {
    if (!has) {
      grant.hidden = false;
      statusEl.className = "off";
      statusEl.textContent = "Tiện ích chưa được phép truy cập YouTube và app";
      return;
    }
    health();
  });
}

function health() {
chrome.runtime.sendMessage({ kind: "health" }, function (r) {
  if (chrome.runtime.lastError || !r || !r.ok) {
    statusEl.className = "off";
    statusEl.textContent = "Chưa chạy — hãy mở app VoiceOver Stremio trên Mac";
    return;
  }
  statusEl.className = "ok";
  statusEl.textContent = r.data.engine === "loading" ? "Đang nạp giọng đọc…" : "Sẵn sàng · " + r.data.engine.replace(/^vieneu-[^-]+-/, "");
});
}

check();
