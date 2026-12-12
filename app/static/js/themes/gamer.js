/* Gamer: tacômetro em segmentos, shift light, cantos vivos e néon. */
(function () {
  "use strict";
  var START = Math.PI * 0.82;
  var END = Math.PI * 2.18;
  var SWEEP = END - START;

  LancerThemes.register("gamer", {
    palette: {
      accent: "#ff2bd6",
      text: "#f4fff8",
      bg: "#07010f",
      glow: "0 0 16px rgba(255,43,214,0.65)"
    },
    draw: function (box, frac, opts, api) {
      var c = box.c, w = box.w, h = box.h;
      c.clearRect(0, 0, w, h);
      var cx = w / 2, cy = h * 0.58;
      var r = Math.min(w * 0.40, h * 0.44);
      var segs = opts.kind === "rpm" ? 28 : 24;
      var i;
      for (i = 0; i < segs; i++) {
        var t0 = i / segs;
        var t1 = (i + 0.72) / segs;
        var on = frac >= (i + 0.35) / segs;
        var hot = opts.red != null && t0 >= opts.red;
        var warm = opts.yellow != null && t0 >= opts.yellow && !hot;
        var col = on ? (hot ? "#ff2a4a" : (warm ? "#ffe14a" : (i % 3 === 0 ? "#39ff14" : (i % 3 === 1 ? "#7a5cff" : "#ff2bd6")))) : "rgba(255,255,255,0.08)";
        c.beginPath();
        c.arc(cx, cy, r, START + t0 * SWEEP, START + t1 * SWEEP);
        c.strokeStyle = col;
        c.lineWidth = 14;
        c.lineCap = "butt";
        if (on && !api.dim) { c.shadowColor = col; c.shadowBlur = 10; }
        c.stroke();
        c.shadowBlur = 0;
      }
      if (opts.kind === "rpm") {
        var lights = 9;
        var gap = 8;
        var lw = Math.min(28, (w - 40 - gap * (lights - 1)) / lights);
        var x0 = (w - (lw * lights + gap * (lights - 1))) / 2;
        for (i = 0; i < lights; i++) {
          var lit = frac >= (i + 1) / (lights + 1);
          c.fillStyle = lit ? (i < 5 ? "#39ff14" : (i < 7 ? "#ffe14a" : "#ff2a4a")) : "rgba(255,255,255,0.08)";
          if (lit && !api.dim) { c.shadowColor = c.fillStyle; c.shadowBlur = 12; }
          c.fillRect(x0 + i * (lw + gap), 10, lw, 12);
          c.shadowBlur = 0;
        }
      }
      var ang = START + frac * SWEEP;
      var tip = api.polar(cx, cy, r - 26, ang);
      c.beginPath();
      c.moveTo(cx, cy);
      c.lineTo(tip[0], tip[1]);
      c.strokeStyle = "#f4fff8";
      c.lineWidth = 3;
      c.stroke();
      c.beginPath();
      c.arc(cx, cy, 5, 0, Math.PI * 2);
      c.fillStyle = "#ff2bd6";
      c.fill();
      c.fillStyle = "#d8ffe8";
      c.font = "700 12px Orbitron, sans-serif";
      c.textAlign = "center";
      c.textBaseline = "middle";
      var majors = opts.ticks || 6;
      for (i = 0; i <= majors; i++) {
        var t = i / majors;
        var p = api.polar(cx, cy, r - 32, START + t * SWEEP);
        c.fillText(opts.label(t), p[0], p[1]);
      }
    }
  });
})();
