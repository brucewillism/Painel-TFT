/* Registro dos temas visuais do cluster.
   Um tema novo: arquivo JS que chama LancerThemes.register + um CSS
   em app/static/themes/<id>.css. A lista e os apelidos espelham app/theme.py. */
(function (global) {
  "use strict";

  var ORDER = ["hud", "classic", "moderno", "gamer", "esportivo", "retro", "noite", "premium", "virtual", "corrida", "pista", "vidro", "showroom"];
  var LABELS = {
    hud: "HUD",
    classic: "CLÁSSICO",
    moderno: "MODERNO",
    gamer: "GAMER",
    esportivo: "ESPORTIVO",
    retro: "RETRÔ",
    noite: "NOITE",
    premium: "PREMIUM",
    virtual: "VIRTUAL",
    corrida: "CORRIDA",
    pista: "PISTA",
    vidro: "VIDRO",
    showroom: "SHOWROOM"
  };
  var ALIASES = {
    classico: "classic",
    "clássico": "classic",
    analog: "classic",
    analogico: "classic",
    "analógico": "classic",
    wireframe: "hud",
    reactor: "hud",
    modern: "moderno",
    minimal: "moderno",
    ev: "moderno",
    racing: "gamer",
    game: "gamer",
    sport: "esportivo",
    carbon: "esportivo",
    vaporwave: "retro",
    "retrô": "retro",
    lcd: "retro",
    night: "noite",
    dim: "noite",
    cockpit: "virtual",
    race: "corrida",
    datalog: "pista",
    glass: "vidro",
    studio: "showroom"
  };
  var reg = {};

  function polar(cx, cy, r, a) {
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  }
  function clamp01(v) { return Math.max(0, Math.min(1, v || 0)); }
  function dimOn() {
    return document.documentElement.getAttribute("data-dim") === "1" || document.body.classList.contains("perf");
  }

  function normalize(raw) {
    if (raw == null || raw === "") return "";
    var v = String(raw).trim().toLowerCase();
    v = ALIASES[v] || v;
    return ORDER.indexOf(v) >= 0 ? v : "";
  }

  function register(id, spec) {
    reg[id] = spec;
  }

  function palette(id) {
    var spec = reg[id] || reg.hud;
    return (spec && spec.palette) || {};
  }

  function draw(id, box, frac, opts) {
    var spec = reg[id] || reg.hud;
    if (!spec || !box) return;
    spec.draw(box, clamp01(frac), opts || {}, { polar: polar, dim: dimOn() });
  }

  global.LancerThemes = {
    register: register,
    normalize: normalize,
    palette: palette,
    draw: draw,
    order: function () { return ORDER.slice(); },
    label: function (id) { return LABELS[id] || id; }
  };
})(window);
