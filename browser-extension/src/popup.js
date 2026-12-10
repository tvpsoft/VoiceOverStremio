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
chrome.runtime.sendMessage({ kind: "health" }, function (r) {
  if (chrome.runtime.lastError || !r || !r.ok) {
    statusEl.className = "off";
    statusEl.textContent = "Chưa chạy — hãy mở app VoiceOver Stremio trên Mac";
    return;
  }
  statusEl.className = "ok";
  statusEl.textContent = r.data.engine === "loading" ? "Đang nạp giọng đọc…" : "Sẵn sàng · " + r.data.engine.replace(/^vieneu-[^-]+-/, "");
});
