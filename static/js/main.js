(function () {
  "use strict";

  // 전화번호 칸: 숫자만 남긴다 (하이픈·공백 자동 정리). 형식 검증은 서버가 한다.
  [].forEach.call(document.querySelectorAll("input[data-phone]"), function (input) {
    input.addEventListener("input", function () {
      var digits = input.value.replace(/[^0-9]/g, "").slice(0, 11);
      if (digits !== input.value) input.value = digits;
    });
  });

  // 눈 내리는 효과 (canvas). 동작 줄이기 설정이면 끄고, 탭이 숨겨지면 멈춘다.
  var canvas = document.getElementById("snow");
  if (!canvas || !canvas.getContext) return;
  var ctx = canvas.getContext("2d");
  var motion = window.matchMedia ? matchMedia("(prefers-reduced-motion: reduce)") : null;
  var color = getComputedStyle(canvas).getPropertyValue("--snow").trim() || "white";
  var flakes = [], width = 0, height = 0, frame = null, last = 0;

  function flake(y) {
    var depth = Math.random(); // 멀수록 작고 느리고 흐리게
    return { x: Math.random() * width, y: y, r: 0.7 + depth * 1.6, speed: 14 + depth * 26,
      alpha: 0.25 + depth * 0.35, phase: Math.random() * 6.283, sway: 4 + Math.random() * 10 };
  }

  function resize() {
    var ratio = Math.min(window.devicePixelRatio || 1, 2);
    width = canvas.clientWidth; height = canvas.clientHeight;
    canvas.width = width * ratio; canvas.height = height * ratio;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    var count = Math.min(width < 600 ? 30 : 80, Math.round(width * height / 14000)); // 화면 크기에 비례
    while (flakes.length < count) flakes.push(flake(Math.random() * height));
    flakes.length = count;
  }

  function draw(time) {
    var dt = last ? Math.min((time - last) / 1000, 0.05) : 0;
    last = time;
    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = color;
    for (var i = 0; i < flakes.length; i++) {
      var f = flakes[i];
      f.y += f.speed * dt;
      f.phase += dt * 0.8;
      if (f.y > height + 4) { f = flakes[i] = flake(-4); }
      ctx.globalAlpha = f.alpha;
      ctx.beginPath();
      ctx.arc(f.x + Math.sin(f.phase) * f.sway, f.y, f.r, 0, 6.283);
      ctx.fill();
    }
    frame = requestAnimationFrame(draw);
  }

  function stop() { if (frame) cancelAnimationFrame(frame); frame = null; last = 0; }

  function update() {
    stop();
    if (motion && motion.matches) { ctx.clearRect(0, 0, width, height); return; }
    resize();
    if (!document.hidden) frame = requestAnimationFrame(draw);
  }

  window.addEventListener("resize", resize);
  document.addEventListener("visibilitychange", update);
  if (motion && motion.addEventListener) motion.addEventListener("change", update);
  update();
})();
