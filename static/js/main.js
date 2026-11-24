(function () {
  "use strict";
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  // 눈 내리는 효과
  var snow = document.getElementById("snow");
  if (snow && !reduce) {
    for (var i = 0; i < 36; i++) {
      var s = document.createElement("i");
      s.style.left = Math.random() * 100 + "%";
      s.style.setProperty("--d", 8 + Math.random() * 10 + "s");
      s.style.setProperty("--delay", -Math.random() * 14 + "s");
      s.style.setProperty("--sz", 2 + Math.random() * 4 + "px");
      s.style.setProperty("--dx", (Math.random() * 60 - 30) + "px");
      snow.appendChild(s);
    }
  }

  // 소리 토글 (🔔/🔕)
  var btn = document.getElementById("sound-toggle");
  function paint() {
    if (!btn) return;
    btn.textContent = window.Sound.enabled ? "🔔" : "🔕";
    btn.setAttribute("aria-pressed", window.Sound.enabled ? "true" : "false");
  }
  if (btn) {
    btn.addEventListener("click", function () { window.Sound.toggle(); paint(); });
    paint();
  }

  // 결과/상태 화면 소리
  var card = document.querySelector(".status-card[data-play]");
  if (card) {
    var kind = card.getAttribute("data-play");
    if (kind === "success") {
      var flag = null;
      try { flag = sessionStorage.getItem("rudolph_claim_sound"); sessionStorage.removeItem("rudolph_claim_sound"); } catch (e) {}
      if (flag) window.Sound.play("success");
    } else if (kind === "limit") {
      // 사용자가 화면을 처음 탭했을 때 한 번만
      var once = function () { window.Sound.play("limit"); document.removeEventListener("pointerdown", once); };
      document.addEventListener("pointerdown", once);
    }
  }
})();
