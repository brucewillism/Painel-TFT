/* Temas originais: premium, virtual, corrida, pista, vidro, showroom.
   Cada um muda o desenho do medidor. O CSS em themes/skins.css muda
   tipo, moldura, fundo e a disposição. */
(function () {
  "use strict";

  function arc(c, cx, cy, r, a0, a1) {
    c.beginPath();
    c.arc(cx, cy, r, a0, a1);
  }

  function base(box) {
    var c = box.c;
    c.clearRect(0, 0, box.w, box.h);
    return { c: c, w: box.w, h: box.h, cx: box.w / 2, cy: box.h * 0.58 };
  }

  LancerThemes.register("premium", {
    palette: { accent: "#d7c4a3", text: "#f6f1e8", bg: "#100e0c", glow: "none" },
    draw: function (box, frac, opts, api) {
      var g = base(box), c = g.c;
      var r = Math.min(g.w * 0.4, g.h * 0.46);
      var a0 = Math.PI * 0.78, sweep = Math.PI * 1.44;
      c.lineCap = "butt";
      arc(c, g.cx, g.cy, r + 10, a0, a0 + sweep);
      c.strokeStyle = "rgba(215,196,163,0.35)";
      c.lineWidth = 10;
      c.stroke();
      arc(c, g.cx, g.cy, r, a0, a0 + sweep);
      c.strokeStyle = "rgba(255,255,255,0.18)";
      c.lineWidth = 2;
      c.stroke();
      arc(c, g.cx, g.cy, r, a0, a0 + frac * sweep);
      c.strokeStyle = frac >= (opts.red || 1) ? "#e10600" : "#f3ead8";
      c.lineWidth = 4;
      c.stroke();
      var tip = api.polar(g.cx, g.cy, r - 28, a0 + frac * sweep);
      c.strokeStyle = "#c4552a";
      c.lineWidth = 3;
      c.beginPath();
      c.moveTo(g.cx, g.cy);
      c.lineTo(tip[0], tip[1]);
      c.stroke();
      c.fillStyle = "rgba(243,234,216,0.7)";
      c.font = "600 12px Georgia, serif";
      c.textAlign = "center";
      for (var i = 0; i <= 8; i++) {
        var p = api.polar(g.cx, g.cy, r - 18, a0 + (i / 8) * sweep);
        if (i % 2 === 0) c.fillText(opts.label(i / 8), p[0], p[1]);
      }
    }
  });

  LancerThemes.register("virtual", {
    palette: { accent: "#9fd0ff", text: "#eef6ff", bg: "#05070c", glow: "none" },
    draw: function (box, frac, opts, api) {
      var g = base(box), c = g.c;
      var r = Math.min(g.w * 0.34, g.h * 0.4);
      var a0 = Math.PI * 0.85, sweep = Math.PI * 1.3;
      c.lineCap = "butt";
      for (var i = 0; i <= 40; i++) {
        var a = a0 + (i / 40) * sweep;
        var inner = api.polar(g.cx, g.cy, r - (i % 5 === 0 ? 14 : 7), a);
        var outer = api.polar(g.cx, g.cy, r, a);
        c.strokeStyle = i / 40 < frac ? "#eef6ff" : "rgba(159,208,255,0.28)";
        c.lineWidth = i % 5 === 0 ? 2 : 1;
        c.beginPath();
        c.moveTo(inner[0], inner[1]);
        c.lineTo(outer[0], outer[1]);
        c.stroke();
      }
      if (opts.red != null) {
        var redA = a0 + opts.red * sweep;
        var p = api.polar(g.cx, g.cy, r + 8, redA);
        c.fillStyle = "#ff4d4d";
        c.fillRect(p[0] - 2, p[1] - 2, 4, 4);
      }
    }
  });

  LancerThemes.register("corrida", {
    palette: { accent: "#ffd23f", text: "#fff8e8", bg: "#120800", glow: "none" },
    draw: function (box, frac, opts) {
      var g = base(box), c = g.c;
      var y = g.h * 0.62, x0 = 28, x1 = g.w - 28;
      var cut = opts.red == null ? 0.86 : opts.red;
      c.fillStyle = "rgba(255,255,255,0.08)";
      c.fillRect(x0, y - 14, x1 - x0, 28);
      c.fillStyle = "#ffd23f";
      c.fillRect(x0, y - 14, (x1 - x0) * Math.min(frac, cut), 28);
      if (frac > cut) {
        c.fillStyle = frac > 0.97 ? "#ff2a2a" : "#ff7a18";
        c.fillRect(x0 + (x1 - x0) * cut, y - 14, (x1 - x0) * (frac - cut), 28);
      }
      c.fillStyle = "rgba(255,248,232,0.75)";
      c.font = "700 11px Impact, sans-serif";
      c.textAlign = "center";
      for (var i = 0; i <= 4; i++) {
        c.fillText(opts.label(i / 4), x0 + (x1 - x0) * (i / 4), y - 22);
      }
    }
  });

  LancerThemes.register("pista", {
    palette: { accent: "#d0d0d0", text: "#f2f2f2", bg: "#070707", glow: "none" },
    draw: function (box, frac, opts) {
      var g = base(box), c = g.c;
      var n = 20, y = g.h * 0.6, x0 = 18, gap = 3;
      var w = (g.w - 36 - gap * (n - 1)) / n;
      var hot = opts.red == null ? 0.9 : opts.red;
      for (var i = 0; i < n; i++) {
        var on = (i + 1) / n <= frac + 0.001;
        c.fillStyle = !on ? "rgba(255,255,255,0.08)" : (i / n >= hot ? "#ff2a2a" : "#e8e8e8");
        c.fillRect(x0 + i * (w + gap), y - 16, w, 32);
      }
      c.fillStyle = "rgba(242,242,242,0.55)";
      c.font = "12px ui-monospace, monospace";
      c.textAlign = "left";
      c.fillText(opts.kind === "rpm" ? "RPM" : "KM/H", 18, y - 28);
    }
  });

  LancerThemes.register("vidro", {
    palette: { accent: "#7ee0ff", text: "#f4fbff", bg: "#070b12", glow: "none" },
    draw: function (box, frac, opts, api) {
      var g = base(box), c = g.c;
      var r = Math.min(g.w * 0.36, g.h * 0.42);
      var a0 = Math.PI * 0.9, sweep = Math.PI * 1.2;
      c.lineCap = "round";
      arc(c, g.cx, g.cy, r, a0, a0 + sweep);
      c.strokeStyle = "rgba(255,255,255,0.16)";
      c.lineWidth = 8;
      c.stroke();
      arc(c, g.cx, g.cy, r, a0, a0 + frac * sweep);
      c.strokeStyle = frac >= (opts.red || 1) ? "#ff5d73" : "#7ee0ff";
      c.lineWidth = 8;
      c.stroke();
      var tip = api.polar(g.cx, g.cy, r, a0 + frac * sweep);
      c.fillStyle = "#f4fbff";
      c.beginPath();
      c.arc(tip[0], tip[1], 6, 0, Math.PI * 2);
      c.fill();
    }
  });

  LancerThemes.register("showroom", {
    palette: { accent: "#f0f0f0", text: "#ffffff", bg: "#050505", glow: "none" },
    draw: function (box, frac, opts) {
      var g = base(box), c = g.c;
      var grd = c.createRadialGradient(g.cx, g.cy, 10, g.cx, g.cy, Math.min(g.w, g.h) * 0.55);
      grd.addColorStop(0, "rgba(255,255,255,0.16)");
      grd.addColorStop(1, "rgba(255,255,255,0)");
      c.fillStyle = grd;
      c.fillRect(0, 0, g.w, g.h);
      var y = g.h * 0.78;
      c.strokeStyle = "rgba(255,255,255,0.35)";
      c.lineWidth = 2;
      c.beginPath();
      c.moveTo(36, y);
      c.lineTo(36 + (g.w - 72) * frac, y);
      c.stroke();
      c.strokeStyle = "rgba(255,255,255,0.12)";
      c.beginPath();
      c.moveTo(36, y);
      c.lineTo(g.w - 36, y);
      c.stroke();
      if (opts.red != null) {
        c.fillStyle = "#ff3b30";
        c.fillRect(36 + (g.w - 72) * opts.red, y - 6, 2, 12);
      }
    }
  });
})();
