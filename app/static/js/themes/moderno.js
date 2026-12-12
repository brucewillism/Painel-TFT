/* Moderno: arco fino, quase sem escala, espaço vazio. O número grande faz o trabalho. */
(function () {
  "use strict";
  var START = Math.PI * 0.95;
  var END = Math.PI * 2.05;
  var SWEEP = END - START;

  LancerThemes.register("moderno", {
    palette: {
      accent: "#d7dde6",
      text: "#f4f7fb",
      bg: "#07080b",
      glow: "none"
    },
    draw: function (box, frac, opts, api) {
      var c = box.c, w = box.w, h = box.h;
      c.clearRect(0, 0, w, h);
      var cx = w / 2, cy = h * 0.62;
      var r = Math.min(w * 0.38, h * 0.42);
      c.lineCap = "round";
      c.beginPath();
      c.arc(cx, cy, r, START, END);
      c.strokeStyle = "rgba(255,255,255,0.14)";
      c.lineWidth = 3;
      c.stroke();
      if (opts.red != null) {
        c.beginPath();
        c.arc(cx, cy, r, START + opts.red * SWEEP, END);
        c.strokeStyle = "rgba(255, 90, 70, 0.85)";
        c.lineWidth = 3;
        c.stroke();
      }
      var endV = START + frac * SWEEP;
      c.beginPath();
      c.arc(cx, cy, r, START, endV);
      c.strokeStyle = (opts.red != null && frac >= opts.red) ? "#ff5a46" : "#f4f7fb";
      c.lineWidth = 3;
      c.stroke();
      var tip = api.polar(cx, cy, r, endV);
      c.beginPath();
      c.arc(tip[0], tip[1], 5, 0, Math.PI * 2);
      c.fillStyle = "#f4f7fb";
      c.fill();
      c.fillStyle = "rgba(244,247,251,0.55)";
      c.font = "600 13px Rajdhani, sans-serif";
      c.textAlign = "center";
      c.textBaseline = "middle";
      [0, 0.5, 1].forEach(function (t) {
        var p = api.polar(cx, cy, r - 22, START + t * SWEEP);
        c.fillText(opts.label(t), p[0], p[1]);
      });
    }
  });
})();
