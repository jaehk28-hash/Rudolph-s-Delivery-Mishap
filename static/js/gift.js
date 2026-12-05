(function () {
  "use strict";
  var root = document.getElementById("gift");
  if (!root) return;
  var reduce = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var stages = {};
  [].forEach.call(root.querySelectorAll("[data-stage]"), function (el) { stages[el.getAttribute("data-stage")] = el; });
  function show(name) {
    Object.keys(stages).forEach(function (k) { stages[k].hidden = k !== name; });
    window.scrollTo(0, 0);
  }

  var scene = document.getElementById("tree-scene");
  var claimForm = document.getElementById("claim-form");
  var hint = document.getElementById("tree-hint");

  function setOpen() {
    scene.classList.remove("is-unlocking");
    scene.classList.add("is-open");
    if (hint) hint.hidden = true;
    claimForm.hidden = false;
  }

  // ---------- 1. 인트로 (타이핑) ----------
  var bubbleText = document.getElementById("bubble-text");
  var tapHint = document.getElementById("tap-hint");
  var full = bubbleText.getAttribute("data-lines");
  var typing = false, timer = null, introDone = false;
  function typeIn() {
    if (reduce) { bubbleText.textContent = full; introDone = true; tapHint.hidden = false; return; }
    typing = true; tapHint.hidden = true; bubbleText.textContent = "";
    var i = 0;
    timer = setInterval(function () {
      i++;
      bubbleText.textContent = full.slice(0, i);
      if (i >= full.length) finishTyping();
    }, 38);
  }
  function finishTyping() {
    clearInterval(timer); typing = false; introDone = true;
    bubbleText.textContent = full; tapHint.hidden = false;
  }
  document.getElementById("bubble").addEventListener("click", function () {
    if (typing) { finishTyping(); return; }
    show("tree");
    if (!reduce) scene.classList.add("drop-in");
  });

  // 오늘 잠긴 퀴즈면 곧바로 안내가 있는 퀴즈 화면, 이미 풀어 둔 자물쇠(유효 30분)면 회수 화면
  if (root.getAttribute("data-day-locked") === "1") {
    show("puzzle");
  } else if (root.getAttribute("data-unlocked") === "1") {
    show("tree"); setOpen();
  } else {
    typeIn();
  }

  // ---------- 2. 상자 탭 -> 퍼즐 ----------
  document.getElementById("parcel").addEventListener("click", function () {
    if (scene.classList.contains("is-open") || scene.classList.contains("is-unlocking")) return;
    show("puzzle");
    var f = document.getElementById("answer");
    if (f) f.focus({ preventScroll: true });
  });
  document.getElementById("back-to-tree").addEventListener("click", function () { show("tree"); });

  // ---------- 3. 퍼즐 제출 ----------
  var form = document.getElementById("solve-form");
  var submitBtn = document.getElementById("submit-btn");
  var feedback = document.getElementById("feedback");
  var msg = document.getElementById("feedback-msg");
  var paper = document.getElementById("paper");
  var ptype = root.getAttribute("data-ptype");
  var csrf = document.querySelector('meta[name="csrf-token"]').content;
  var cdTimer = null;

  function say(text, bad) {
    feedback.hidden = false; msg.textContent = text;
    feedback.classList.toggle("bad", !!bad);
    if (bad && !reduce) { paper.classList.remove("shake"); void paper.offsetWidth; paper.classList.add("shake"); }
  }
  function countdown(sec) {
    clearInterval(cdTimer);
    var left = sec;
    submitBtn.disabled = true;
    function tick() {
      if (left <= 0) { clearInterval(cdTimer); submitBtn.disabled = false; submitBtn.textContent = "제출"; say("다시 도전해 보세요!", false); return; }
      submitBtn.textContent = "대기 " + left + "초";
      say(root.getAttribute("data-locked-msg") + " (" + left + "초)", true);
      left--;
    }
    tick(); cdTimer = setInterval(tick, 1000);
  }
  // 객관식 하루 잠금 (판정은 서버, 여기서는 표시만)
  function lockForToday(text, remain) {
    [].forEach.call(form.elements, function (el) { el.disabled = true; });
    feedback.hidden = true;
    var box = document.getElementById("day-lock");
    document.getElementById("day-lock-msg").textContent = text;
    document.getElementById("day-lock-remain").textContent = remain;
    box.hidden = false;
    box.scrollIntoView({ block: "center" });
  }

  var wait = parseInt(root.getAttribute("data-wait") || "0", 10);
  if (wait > 0) countdown(wait);

  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    if (submitBtn.disabled) return;
    var body = {};
    if (ptype === "multi") {
      body.answers = [].map.call(form.querySelectorAll('input[name="answers"]:checked'), function (c) { return c.value; });
      if (!body.answers.length) { say("하나 이상 골라 주세요.", true); return; }
    } else if (ptype === "choice") {
      var r = form.querySelector('input[name="answer"]:checked');
      if (!r) { say("보기를 골라 주세요.", true); return; }
      body.answer = r.value;
    } else {
      body.answer = form.elements.answer.value;
    }
    submitBtn.disabled = true;
    fetch(root.getAttribute("data-solve-url"), {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: JSON.stringify(body)
    }).then(function (res) { return res.json().then(function (d) { return { s: res.status, d: d }; }); })
      .then(function (o) {
        var d = o.d;
        if (d.ok) { unlocked(); return; }
        if (d.state && d.state !== "open") { location.reload(); return; }
        if (d.day_locked) { lockForToday(d.message, d.remain); return; }
        if (d.retry_after) { countdown(d.retry_after); return; }
        submitBtn.disabled = false;
        say(d.message || root.getAttribute("data-wrong-msg"), true);
      })
      .catch(function () { submitBtn.disabled = false; say("연결이 불안정해요. 다시 시도해 주세요.", true); });
  });

  // ---------- 4. 정답: 열쇠 -> 자물쇠 -> 상자 열림 ----------
  function unlocked() {
    show("tree");
    if (hint) hint.hidden = true;
    if (reduce) { setOpen(); return; }
    scene.classList.add("is-unlocking");
    setTimeout(setOpen, 2100);
  }
})();
