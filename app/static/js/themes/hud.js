/* HUD wireframe ciano — o visual padrão do cluster. */
(function () {
  "use strict";
  var START = Math.PI * 0.78;
  var END = Math.PI * 2.22;
  var SWEEP = END - START;

  function accent() {
    var v = getComputedStyle(document.body).getPropertyValue("--accent").trim();
    return v || "#00D8FF";
  }

  LancerThemes.register("hud", {
    palette: {
      accent: "#00D8FF",
      text: "#f7feff",
      bg: "#00060a",
      glow: "0 0 14px rgba(0,216,255,0.55), 0 0 28px rgba(0,216,255,0.28)"
    },
    draw: function (box, frac, opts, api) {
      var c = box.c, w = box.w, h = box.h;
      var color = accent();
      c.clearRect(0, 0, w, h);
      var cx = w / 2, cy = h * 0.56;
      var r = Math.min(w * 0.40, h * 0.46);
      var endV = START + frac * SWEEP;
      c.lineCap = "butt";
      c.beginPath();
      c.arc(cx, cy, r, START, END);
      c.strokeStyle = "rgba(0, 216, 255, 0.22)";
      c.lineWidth = 12;
      c.stroke();
      if (opts.red != null) {
        c.beginPath();
        c.arc(cx, cy, r, START + opts.red * SWEEP, END);
        c.strokeStyle = "rgba(255, 58, 58, 0.9)";
        c.lineWidth = 12;
        c.stroke();
      }
      if (opts.yellow != null && opts.red != null) {
        c.beginPath();
        c.arc(cx, cy, r, START + opts.yellow * SWEEP, START + opts.red * SWEEP);
        c.strokeStyle = "rgba(255, 176, 0, 0.85)";
        c.lineWidth = 12;
        c.stroke();
      }
      var ink = color;
      if (opts.red != null && frac >= opts.red) ink = "#ff3a3a";
      else if (opts.yellow != null && frac >= opts.yellow) ink = "#ffb000";
      if (!api.dim) { c.shadowColor = ink; c.shadowBlur = 14; }
      c.beginPath();
      c.arc(cx, cy, r, START, endV);
      c.strokeStyle = ink;
      c.lineWidth = 12;
      c.stroke();
      c.shadowBlur = 0;
      var steps = (opts.ticks || 6) * 4;
      var i;
      for (i = 0; i <= steps; i++) {
        var major = i % 4 === 0;
        var ang = START + (i / steps) * SWEEP;
        var a = api.polar(cx, cy, r - (major ? 18 : 10), ang);
        var b = api.polar(cx, cy, r + 2, ang);
        c.beginPath();
        c.moveTo(a[0], a[1]);
        c.lineTo(b[0], b[1]);
        c.strokeStyle = major ? "#d7f7ff" : "rgba(0, 216, 255, 0.45)";
        c.lineWidth = major ? 2 : 1;
        c.stroke();
      }
      c.fillStyle = "#b7ecf8";
      c.font = "12px Orbitron, sans-serif";
      c.textAlign = "center";
      c.textBaseline = "middle";
      var majors = opts.ticks || 6;
      for (i = 0; i <= majors; i++) {
        var t = i / majors;
        var p = api.polar(cx, cy, r - 34, START + t * SWEEP);
        c.fillText(opts.label(t), p[0], p[1]);
      }
      var tip = api.polar(cx, cy, r - 22, endV);
      c.beginPath();
      c.moveTo(cx, cy);
      c.lineTo(tip[0], tip[1]);
      c.strokeStyle = "#f7feff";
      c.lineWidth = 2.5;
      c.stroke();
      c.beginPath();
      c.arc(cx, cy, 6, 0, Math.PI * 2);
      c.fillStyle = color;
      c.fill();
      c.beginPath();
      c.arc(cx, cy, 2.5, 0, Math.PI * 2);
      c.fillStyle = "#f7feff";
      c.fill();
    }
  });
})();
