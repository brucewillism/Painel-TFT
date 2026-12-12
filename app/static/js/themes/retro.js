/* Retrô: segmentos de LCD, rosa e ciano, clima de painel dos anos 80. */
(function () {
  "use strict";
  var START = Math.PI * 0.8;
  var END = Math.PI * 2.2;
  var SWEEP = END - START;

  LancerThemes.register("retro", {
    palette: {
      accent: "#ff71ce",
      text: "#fff0fb",
      bg: "#14081c",
      glow: "0 0 12px rgba(255,113,206,0.45)"
    },
    draw: function (box, frac, opts, api) {
      var c = box.c, w = box.w, h = box.h;
      c.clearRect(0, 0, w, h);
      var cx = w / 2, cy = h * 0.56;
      var r = Math.min(w * 0.40, h * 0.44);
      var step = 14;
      var y;
      c.strokeStyle = "rgba(1, 205, 254, 0.08)";
      c.lineWidth = 1;
      for (y = 0; y < h; y += step) {
        c.beginPath();
        c.moveTo(0, y);
        c.lineTo(w, y);
        c.stroke();
      }
      var segs = 20;
      var i;
      for (i = 0; i < segs; i++) {
        var t0 = i / segs;
        var t1 = (i + 0.62) / segs;
        var on = frac + 0.001 >= (i + 0.5) / segs;
        c.beginPath();
        c.arc(cx, cy, r, START + t0 * SWEEP, START + t1 * SWEEP);
        c.strokeStyle = on ? (i % 2 ? "#01cdfe" : "#ff71ce") : "rgba(255,113,206,0.16)";
        c.lineWidth = 16;
        c.lineCap = "butt";
        c.stroke();
      }
      c.fillStyle = "#fff0fb";
      c.font = "700 13px 'Courier New', ui-monospace, monospace";
      c.textAlign = "center";
      c.textBaseline = "middle";
      var majors = Math.min(opts.ticks || 6, 6);
      for (i = 0; i <= majors; i++) {
        var t = i / majors;
        var p = api.polar(cx, cy, r - 30, START + t * SWEEP);
        c.fillText(opts.label(t), p[0], p[1]);
      }
      var ang = START + frac * SWEEP;
      var tip = api.polar(cx, cy, r - 8, ang);
      c.fillStyle = "#fff0fb";
      c.fillRect(tip[0] - 4, tip[1] - 4, 8, 8);
    }
  });
})();
