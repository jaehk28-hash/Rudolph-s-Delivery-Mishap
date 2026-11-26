// 순위 목록을 20초마다 다시 그린다. 탭이 숨겨지면 멈추고, 실패하면 다음 주기에 재시도.
(function () {
  "use strict";
  var list = document.querySelector("[data-ranking]");
  if (!list) return;
  var INTERVAL = 20000;
  var limit = Number(list.dataset.limit), winners = Number(list.dataset.winners);
  var total = list.dataset.total, me = list.dataset.me;
  var showTime = list.hasAttribute("data-show-time");
  var timer = null, busy = false;

  function span(cls, text) {
    var el = document.createElement("span");
    el.className = cls;
    el.textContent = text; // 닉네임은 항상 textContent 로만 넣는다
    return el;
  }

  function render(rows) {
    var shown = rows.slice(0, limit);
    var size = Math.max(shown.length, Math.min(limit, winners));
    var frag = document.createDocumentFragment();
    for (var i = 0; i < size; i++) {
      var r = shown[i], li = document.createElement("li");
      if (i < winners) li.classList.add("winner");
      li.appendChild(span("rank-no", i + 1));
      if (!r) {
        li.classList.add("empty");
        li.appendChild(span("nick", "아직 없음"));
      } else {
        var nick = span("nick", r.nickname);
        if (me && r.nickname === me) {
          li.classList.add("me");
          nick.append(" ", span("tag", "나"));
        }
        li.append(nick, span("cnt", r.count + " / " + total));
        if (showTime) li.appendChild(span("when", r.time));
      }
      frag.appendChild(li);
    }
    list.replaceChildren(frag);
  }

  function refresh() {
    if (busy) return;
    busy = true;
    fetch(list.dataset.url, { cache: "no-store", credentials: "same-origin" })
      .then(function (res) { return res.ok ? res.json() : null; })
      .then(function (data) { if (data) render(data.rows); })
      .catch(function () {})
      .then(function () { busy = false; });
  }

  function start() { if (!timer) timer = setInterval(refresh, INTERVAL); }
  function stop() { clearInterval(timer); timer = null; }

  document.addEventListener("visibilitychange", function () {
    if (document.hidden) { stop(); } else { refresh(); start(); }
  });
  if (!document.hidden) start();
})();
