"use strict";
var status = document.getElementById("status");
chrome.storage.local.get({ enabled: true, showCaptions: true }, function (s) {
  ["enabled", "showCaptions"].forEach(function (k) {
    var box = document.getElementById(k);
    box.checked = s[k] !== false;
    box.addEventListener("change", function () { var o = {}; o[k] = box.checked; chrome.storage.local.set(o); });
  });
});
chrome.runtime.sendMessage({ kind: "health" }, function (r) {
  if (chrome.runtime.lastError || !r || !r.ok) {
    status.className = "off";
    status.textContent = "Chưa chạy — hãy mở app VoiceOver Stremio trên Mac";
    return;
  }
  status.className = "ok";
  status.textContent = r.data.engine === "loading" ? "Đang nạp giọng đọc…" : "Sẵn sàng · " + r.data.engine.replace(/^vieneu-[^-]+-/, "");
});
