/* Clássico: mostrador analógico, aro cromado, ponteiro laranja, números em serifa. */
(function () {
  "use strict";
  var START = Math.PI * 0.72;
  var END = Math.PI * 2.28;
  var SWEEP = END - START;

  LancerThemes.register("classic", {
    palette: {
      accent: "#ff9a2e",
      text: "#fff6e8",
      bg: "#100c08",
      glow: "0 0 10px rgba(255, 154, 46, 0.35)"
    },
    draw: function (box, frac, opts, api) {
      var c = box.c, w = box.w, h = box.h;
      c.clearRect(0, 0, w, h);
      var cx = w / 2, cy = h * 0.52;
      var r = Math.min(w * 0.42, h * 0.48);
      var g = c.createLinearGradient(cx - r, cy - r, cx + r, cy + r);
      g.addColorStop(0, "#f4f1ea");
      g.addColorStop(0.45, "#9a958c");
      g.addColorStop(1, "#f7f4ee");
      c.beginPath();
      c.arc(cx, cy, r + 16, 0, Math.PI * 2);
      c.strokeStyle = g;
      c.lineWidth = 10;
      c.stroke();
      c.beginPath();
      c.arc(cx, cy, r + 8, 0, Math.PI * 2);
      c.strokeStyle = "#3a342c";
      c.lineWidth = 4;
      c.stroke();
      c.beginPath();
      c.arc(cx, cy, r, 0, Math.PI * 2);
      c.fillStyle = "#16110c";
      c.fill();
      var face = c.createRadialGradient(cx, cy - 20, r * 0.1, cx, cy, r);
      face.addColorStop(0, "rgba(255, 170, 70, 0.18)");
      face.addColorStop(1, "rgba(0, 0, 0, 0)");
      c.fillStyle = face;
      c.fill();
      c.beginPath();
      c.arc(cx, cy, r - 6, START, END);
      c.strokeStyle = "rgba(255, 236, 210, 0.35)";
      c.lineWidth = 2;
      c.stroke();
      var majors = opts.ticks || 6;
      var i;
      for (i = 0; i <= majors * 5; i++) {
        var major = i % 5 === 0;
        var ang = START + (i / (majors * 5)) * SWEEP;
        var a = api.polar(cx, cy, r - (major ? 22 : 12), ang);
        var b = api.polar(cx, cy, r - 4, ang);
        c.beginPath();
        c.moveTo(a[0], a[1]);
        c.lineTo(b[0], b[1]);
        c.strokeStyle = major ? "#fff4e4" : "rgba(255, 228, 190, 0.55)";
        c.lineWidth = major ? 2.4 : 1;
        c.stroke();
      }
      c.fillStyle = "#fff6e8";
      c.font = "700 15px 'Liberation Serif', 'Times New Roman', Georgia, serif";
      c.textAlign = "center";
      c.textBaseline = "middle";
      for (i = 0; i <= majors; i++) {
        var t = i / majors;
        var p = api.polar(cx, cy, r - 40, START + t * SWEEP);
        c.fillText(opts.label(t), p[0], p[1]);
      }
      if (opts.red != null) {
        c.beginPath();
        c.arc(cx, cy, r - 6, START + opts.red * SWEEP, END);
        c.strokeStyle = "#ff4a2a";
        c.lineWidth = 4;
        c.stroke();
      }
      var angV = START + frac * SWEEP;
      var tip = api.polar(cx, cy, r - 28, angV);
      var left = api.polar(cx, cy, 7, angV + Math.PI / 2);
      var right = api.polar(cx, cy, 7, angV - Math.PI / 2);
      var tail = api.polar(cx, cy, 18, angV + Math.PI);
      c.beginPath();
      c.moveTo(tip[0], tip[1]);
      c.lineTo(left[0], left[1]);
      c.lineTo(tail[0], tail[1]);
      c.lineTo(right[0], right[1]);
      c.closePath();
      c.fillStyle = "#ff9a2e";
      c.fill();
      c.beginPath();
      c.arc(cx, cy, 9, 0, Math.PI * 2);
      c.fillStyle = "#d9d3c7";
      c.fill();
      c.beginPath();
      c.arc(cx, cy, 4, 0, Math.PI * 2);
      c.fillStyle = "#2a241c";
      c.fill();
    }
  });
})();
