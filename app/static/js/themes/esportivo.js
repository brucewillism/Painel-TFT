/* Esportivo: anel vermelho, ponteiro branco, marcas de competição. O carbono fica no CSS. */
(function () {
  "use strict";
  var START = Math.PI * 0.75;
  var END = Math.PI * 2.25;
  var SWEEP = END - START;

  LancerThemes.register("esportivo", {
    palette: {
      accent: "#e10600",
      text: "#fff4f2",
      bg: "#070707",
      glow: "0 0 12px rgba(225,6,0,0.45)"
    },
    draw: function (box, frac, opts, api) {
      var c = box.c, w = box.w, h = box.h;
      c.clearRect(0, 0, w, h);
      var cx = w / 2, cy = h * 0.54;
      var r = Math.min(w * 0.40, h * 0.46);
      c.beginPath();
      c.arc(cx, cy, r + 10, START, END);
      c.strokeStyle = "#2a2a2a";
      c.lineWidth = 16;
      c.stroke();
      c.beginPath();
      c.arc(cx, cy, r + 10, START, END);
      c.strokeStyle = "#e10600";
      c.lineWidth = 4;
      c.stroke();
      c.beginPath();
      c.arc(cx, cy, r - 4, START, END);
      c.strokeStyle = "rgba(255,255,255,0.18)";
      c.lineWidth = 1.5;
      c.stroke();
      var majors = opts.ticks || 6;
      var i;
      for (i = 0; i <= majors * 4; i++) {
        var major = i % 4 === 0;
        var ang = START + (i / (majors * 4)) * SWEEP;
        var a = api.polar(cx, cy, r - (major ? 20 : 12), ang);
        var b = api.polar(cx, cy, r - 2, ang);
        c.beginPath();
        c.moveTo(a[0], a[1]);
        c.lineTo(b[0], b[1]);
        c.strokeStyle = major ? "#fff4f2" : "rgba(255,255,255,0.35)";
        c.lineWidth = major ? 2.5 : 1;
        c.stroke();
      }
      if (opts.red != null) {
        c.beginPath();
        c.arc(cx, cy, r + 10, START + opts.red * SWEEP, END);
        c.strokeStyle = "#ff4a2a";
        c.lineWidth = 4;
        c.stroke();
      }
      c.fillStyle = "#fff4f2";
      c.font = "700 14px Rajdhani, sans-serif";
      c.textAlign = "center";
      c.textBaseline = "middle";
      for (i = 0; i <= majors; i++) {
        var t = i / majors;
        var p = api.polar(cx, cy, r - 38, START + t * SWEEP);
        c.fillText(opts.label(t), p[0], p[1]);
      }
      var angV = START + frac * SWEEP;
      var tip = api.polar(cx, cy, r - 18, angV);
      var left = api.polar(cx, cy, 5, angV + Math.PI / 2);
      var right = api.polar(cx, cy, 5, angV - Math.PI / 2);
      c.beginPath();
      c.moveTo(tip[0], tip[1]);
      c.lineTo(left[0], left[1]);
      c.lineTo(right[0], right[1]);
      c.closePath();
      c.fillStyle = "#fff4f2";
      c.fill();
      c.beginPath();
      c.arc(cx, cy, 7, 0, Math.PI * 2);
      c.fillStyle = "#e10600";
      c.fill();
    }
  });
})();
