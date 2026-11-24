/* Web Audio 로 합성하는 효과음. 기본 음소거, 사용자 클릭 이후에만 재생. */
(function () {
  var KEY = "rudolph_sound";
  var ctx = null;
  function store(get, val) {
    try { return get ? localStorage.getItem(KEY) : localStorage.setItem(KEY, val); } catch (e) { return null; }
  }
  var Sound = {
    enabled: store(true) === "on",
    _ctx: function () {
      if (!ctx) {
        var AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return null;
        try { ctx = new AC(); } catch (e) { return null; }
      }
      if (ctx.state === "suspended" && ctx.resume) { try { ctx.resume(); } catch (e) {} }
      return ctx;
    },
    toggle: function () {
      this.enabled = !this.enabled;
      store(false, this.enabled ? "on" : "off");
      if (this.enabled) this._ctx(); // 클릭 시점에 컨텍스트 준비
      return this.enabled;
    },
    _tone: function (c, freq, start, dur, type, gain) {
      var o = c.createOscillator(), g = c.createGain();
      o.type = type || "sine"; o.frequency.value = freq;
      g.gain.setValueAtTime(0.0001, c.currentTime + start);
      g.gain.exponentialRampToValueAtTime(gain || 0.18, c.currentTime + start + 0.01);
      g.gain.exponentialRampToValueAtTime(0.0001, c.currentTime + start + dur);
      o.connect(g); g.connect(c.destination);
      o.start(c.currentTime + start); o.stop(c.currentTime + start + dur + 0.05);
    },
    play: function (name) {
      if (!this.enabled) return;
      var c = this._ctx(); if (!c) return;
      try {
        if (name === "unlock") {        // 열쇠: 짧은 금속음 2번
          this._tone(c, 1320, 0, 0.09, "square", 0.08);
          this._tone(c, 880, 0.1, 0.18, "triangle", 0.12);
        } else if (name === "success") { // 종소리 상승 3음
          [784, 988, 1319].forEach(function (f, i) { Sound._tone(c, f, i * 0.16, 0.9, "sine", 0.2); });
        } else if (name === "limit") {   // 낮은 종소리 1음
          this._tone(c, 262, 0, 1.2, "sine", 0.22);
        }
      } catch (e) {}
    }
  };
  window.Sound = Sound;
})();
