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
})();
