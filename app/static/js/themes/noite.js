/* Noite: âmbar baixo, sem brilho, para não ofuscar. Os números continuam claros. */
(function () {
  "use strict";
  var START = Math.PI * 0.8;
  var END = Math.PI * 2.2;
  var SWEEP = END - START;

  LancerThemes.register("noite", {
    palette: {
      accent: "#ffb25a",
      text: "#ffe7c2",
      bg: "#050403",
      glow: "none"
    },
    draw: function (box, frac, opts, api) {
      var c = box.c, w = box.w, h = box.h;
      c.clearRect(0, 0, w, h);
      var cx = w / 2, cy = h * 0.56;
      var r = Math.min(w * 0.40, h * 0.46);
      c.lineCap = "butt";
      c.beginPath();
      c.arc(cx, cy, r, START, END);
      c.strokeStyle = "rgba(255, 178, 90, 0.18)";
      c.lineWidth = 6;
      c.stroke();
      if (opts.red != null) {
        c.beginPath();
        c.arc(cx, cy, r, START + opts.red * SWEEP, END);
        c.strokeStyle = "rgba(255, 120, 70, 0.7)";
        c.lineWidth = 6;
        c.stroke();
      }
      var endV = START + frac * SWEEP;
      c.beginPath();
      c.arc(cx, cy, r, START, endV);
      c.strokeStyle = "#ffb25a";
      c.lineWidth = 6;
      c.stroke();
      var majors = opts.ticks || 6;
      var i;
      for (i = 0; i <= majors; i++) {
        var ang = START + (i / majors) * SWEEP;
        var a = api.polar(cx, cy, r - 14, ang);
        var b = api.polar(cx, cy, r + 2, ang);
        c.beginPath();
        c.moveTo(a[0], a[1]);
        c.lineTo(b[0], b[1]);
        c.strokeStyle = "#ffe7c2";
        c.lineWidth = 1.5;
        c.stroke();
        var p = api.polar(cx, cy, r - 28, ang);
        c.fillStyle = "#ffe7c2";
        c.font = "600 12px Rajdhani, sans-serif";
        c.textAlign = "center";
        c.textBaseline = "middle";
        c.fillText(opts.label(i / majors), p[0], p[1]);
      }
      var tip = api.polar(cx, cy, r - 16, endV);
      c.beginPath();
      c.moveTo(cx, cy);
      c.lineTo(tip[0], tip[1]);
      c.strokeStyle = "#ffe7c2";
      c.lineWidth = 2;
      c.stroke();
      c.beginPath();
      c.arc(cx, cy, 3, 0, Math.PI * 2);
      c.fillStyle = "#ffb25a";
      c.fill();
    }
  });
})();
