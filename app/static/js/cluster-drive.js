/* Vistas do cluster: carro, gráficos, falhas, viagem, temas, fundo e abertura. */
(function (global) {
  "use strict";

  var VIEWS = ["info", "car", "graphs", "diag", "trip", "themes", "media"];
  var VIEW_LABEL = {
    info: "INFO", car: "CARRO", graphs: "GRÁFICOS",
    diag: "FALHAS", trip: "VIAGEM", themes: "TEMAS", media: "MÍDIA"
  };
  var WIDGETS = {
    fuel: ["Combustível", "fuel_level", "%", 0],
    coolant: ["Temperatura", "coolant_temp", "°C", 0],
    volt: ["Tensão", "battery_voltage", "V", 1],
    trip: ["Viagem", "trip_distance", "km", 1],
    kml: ["km/L", "instant_kml", "km/l", 1],
    avgkml: ["Média", "avg_kml", "km/l", 1],
    throttle: ["Acelerador", "throttle", "%", 0],
    load: ["Carga", "engine_load", "%", 0],
    intake: ["Admissão", "intake_temp", "°C", 0],
    map: ["MAP", "map", "kPa", 0],
    boost: ["Boost", "boost_kpa", "kPa", 0],
    afr: ["AFR", "afr", "", 1],
    oilp: ["Óleo", "oil_pressure_kpa", "kPa", 0],
    fuelp: ["Combustível", "fuel_pressure_kpa", "kPa", 0],
    egt: ["EGT", "egt_c", "°C", 0]
  };
  var MODELS = {
    lancer: ["LANCER 2008–2017", 0.30, 0.46, 0.22, 0.36, false],
    hatch: ["HATCH", 0.34, 0.40, 0.18, 0.38, false],
    suv: ["SUV", 0.32, 0.36, 0.16, 0.50, false],
    pickup: ["PICAPE", 0.30, 0.34, 0.14, 0.44, true],
    coupe: ["CUPÊ", 0.26, 0.42, 0.28, 0.32, false],
    wagon: ["PERUA", 0.32, 0.34, 0.12, 0.40, false]
  };
  var THEME_SWATCH = {
    hud: ["#00060a", "#00d8ff", "HUD"],
    classic: ["#100c08", "#ff9a2e", "CLÁSSICO"],
    moderno: ["#07080b", "#d7dde6", "MODERNO"],
    gamer: ["#07010f", "#ff2bd6", "GAMER"],
    esportivo: ["#070707", "#e10600", "ESPORTIVO"],
    retro: ["#14081c", "#ff71ce", "RETRÔ"],
    noite: ["#050403", "#ffb25a", "NOITE"],
    premium: ["#100e0c", "#d7c4a3", "PREMIUM"],
    virtual: ["#05070c", "#9fd0ff", "VIRTUAL"],
    corrida: ["#140800", "#ffd23f", "CORRIDA"],
    pista: ["#050505", "#d0d0d0", "PISTA"],
    vidro: ["#070b12", "#7ee0ff", "VIDRO"],
    showroom: ["#050505", "#f2f2f2", "SHOWROOM"]
  };
  var GRAPHS = [
    ["rpm", "RPM", 8000, "#ffb000"],
    ["speed", "km/h", 180, "#f7feff"],
    ["coolant_temp", "Água °C", 130, "#ff6a3a"],
    ["throttle", "Acelerador %", 100, "#39ff14"],
    ["boost_kpa", "Boost kPa", 200, "#ff4d6a"],
    ["afr", "AFR", 18, "#7CFF6B"]
  ];
  var series = {};
  GRAPHS.forEach(function (g) { series[g[0]] = []; });
  ["intake_temp", "map", "battery_voltage", "engine_load"].forEach(function (k) { series[k] = []; });
  var lastPush = 0;
  var view = "info";
  var wheel = 0;
  var widgetsKey = "";

  function $(id) { return document.getElementById(id); }
  function val(snap, key) {
    var s = snap && snap.signals && snap.signals[key];
    return s && s.value != null ? s.value : null;
  }
  function num(n, d) {
    if (n == null || Number.isNaN(Number(n))) return "—";
    return Number(n).toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });
  }

  function show(name) {
    if (VIEWS.indexOf(name) < 0) name = "info";
    view = name;
    document.querySelectorAll(".cview").forEach(function (el) {
      el.classList.toggle("on", el.getAttribute("data-view") === name);
    });
    var label = $("cluster-view-label");
    if (label) label.textContent = VIEW_LABEL[name] || name;
    if (name === "info" && global.LancerCluster && LancerCluster.invalidateMap) LancerCluster.invalidateMap();
    if (name === "themes") paintThemes();
  }

  function cycle(step) {
    var i = VIEWS.indexOf(view);
    if (i < 0) i = 0;
    var nxt = VIEWS[(i + (step || 1) + VIEWS.length) % VIEWS.length];
    show(nxt);
    fetch("/api/cluster/view", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ view: nxt })
    }).catch(function () {});
  }

  function applyFx(ui, skin) {
    var mode = (ui && ui.cluster_fx) || "auto";
    var on = mode === "on" || (mode === "auto" && skin !== "noite");
    document.documentElement.classList.toggle("fx-on", !!on);
  }

  function renderWidgets(list) {
    var key = (list || []).join(",");
    if (key === widgetsKey) return;
    widgetsKey = key;
    var box = $("cluster-stats");
    if (!box) return;
    box.innerHTML = list.map(function (id) {
      var spec = WIDGETS[id] || WIDGETS.fuel;
      var bar = id === "fuel" ? '<div class="stat-track"><i id="cluster-fuel-fill"></i></div>' : "";
      var sub = id === "trip" ? '<span class="sub" id="cluster-trip-time"></span>' : '<span class="sub" id="sub-' + id + '"></span>';
      var bid = { fuel: "cluster-fuel", coolant: "cluster-coolant", volt: "cluster-volt", trip: "cluster-trip" }[id] || ("w-" + id);
      return '<div class="stat" id="stat-' + id + '"><span class="k">' + spec[0] + '</span><b id="' + bid + '">—</b>' + sub + bar + "</div>";
    }).join("");
  }

  function fillWidgets(snap, list) {
    list.forEach(function (id) {
      var spec = WIDGETS[id];
      if (!spec) return;
      var bid = { fuel: "cluster-fuel", coolant: "cluster-coolant", volt: "cluster-volt", trip: "cluster-trip" }[id] || ("w-" + id);
      var el = $(bid);
      var raw = val(snap, spec[1]);
      if (el) el.textContent = raw == null ? "—" : num(raw, spec[3]) + (spec[2] ? " " + spec[2] : "");
      if (id === "fuel") {
        var fill = $("cluster-fuel-fill");
        if (fill) fill.style.width = (raw == null ? 0 : Math.max(0, Math.min(100, raw))) + "%";
        var range = val(snap, "fuel_range_km");
        var sub = $("sub-fuel") || $("cluster-range");
        if (sub) sub.textContent = range == null ? "" : num(range, 0) + " km";
      }
    });
  }

  function fit(canvas) {
    if (!canvas) return null;
    var w = canvas.clientWidth, h = canvas.clientHeight;
    if (w < 20 || h < 20) return null;
    var dpr = Math.min(global.devicePixelRatio || 1, 2);
    var W = Math.round(w * dpr), H = Math.round(h * dpr);
    if (canvas.width !== W || canvas.height !== H) {
      canvas.width = W;
      canvas.height = H;
    }
    var c = canvas.getContext("2d");
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { c: c, w: w, h: h };
  }

  var SHAPES = {
    lancer: [[0.06,0.02],[0.10,0.16],[0.28,0.20],[0.40,0.22],[0.48,0.46],[0.70,0.48],[0.80,0.24],[0.94,0.20],[0.97,0.06],[0.97,0.02]],
    hatch: [[0.07,0.02],[0.11,0.18],[0.30,0.22],[0.40,0.24],[0.48,0.50],[0.68,0.52],[0.82,0.22],[0.94,0.16],[0.96,0.02]],
    suv: [[0.06,0.04],[0.10,0.28],[0.28,0.32],[0.38,0.34],[0.46,0.62],[0.70,0.64],[0.82,0.34],[0.94,0.30],[0.97,0.08],[0.97,0.04]],
    pickup: [[0.06,0.04],[0.12,0.26],[0.30,0.30],[0.40,0.32],[0.48,0.56],[0.64,0.56],[0.66,0.30],[0.94,0.28],[0.97,0.08],[0.97,0.04]],
    coupe: [[0.06,0.02],[0.12,0.14],[0.34,0.18],[0.46,0.20],[0.54,0.40],[0.74,0.38],[0.86,0.16],[0.96,0.12],[0.97,0.02]],
    wagon: [[0.06,0.02],[0.10,0.18],[0.26,0.22],[0.36,0.24],[0.44,0.50],[0.78,0.52],[0.90,0.24],[0.96,0.18],[0.97,0.02]]
  };

  function drawCar(model, color, speed, animate) {
    var box = fit($("cluster-car"));
    if (!box) return;
    var spec = MODELS[model] || MODELS.lancer;
    var shape = SHAPES[model] || SHAPES.lancer;
    var c = box.c, w = box.w, h = box.h;
    c.clearRect(0, 0, w, h);
    var ground = h * 0.78 + (animate ? Math.sin(Date.now() / 700) * 1.5 : 0);
    var scale = Math.min(w * 0.86, h * 1.15);
    var left = (w - scale) / 2;
    function X(t) { return left + t * scale; }
    function Y(t) { return ground - t * scale * 0.42; }
    c.beginPath();
    shape.forEach(function (p, i) {
      if (i === 0) c.moveTo(X(p[0]), Y(p[1]));
      else c.lineTo(X(p[0]), Y(p[1]));
    });
    c.closePath();
    c.fillStyle = color || "#b1121a";
    c.fill();
    c.strokeStyle = "rgba(255,255,255,0.7)";
    c.lineWidth = 2;
    c.stroke();
    c.beginPath();
    c.moveTo(X(shape[3][0]), Y(shape[3][1]));
    c.lineTo(X(shape[4][0] + 0.02), Y(shape[4][1] - 0.04));
    c.lineTo(X(shape[5][0] - 0.02), Y(shape[5][1] - 0.04));
    c.lineTo(X(shape[6][0]), Y(shape[6][1]));
    c.closePath();
    c.fillStyle = "rgba(6, 16, 28, 0.88)";
    c.fill();
    c.fillStyle = "rgba(255,255,255,0.85)";
    c.fillRect(X(0.08), Y(0.12), 8, 4);
    c.fillStyle = "#ffb000";
    c.fillRect(X(0.90), Y(0.12), 10, 4);
    wheel += (animate ? (speed || 0) : 0) * 0.004;
    [0.28, 0.78].forEach(function (tx) {
      var wx = X(tx), wy = ground;
      var rad = scale * 0.055;
      c.beginPath();
      c.arc(wx, wy, rad, 0, Math.PI * 2);
      c.fillStyle = "#101114";
      c.fill();
      c.lineWidth = 3;
      c.strokeStyle = "#e8e8e8";
      c.stroke();
      c.beginPath();
      c.moveTo(wx, wy);
      c.lineTo(wx + Math.cos(wheel) * rad * 0.7, wy + Math.sin(wheel) * rad * 0.7);
      c.strokeStyle = "#f7feff";
      c.lineWidth = 2;
      c.stroke();
    });
    var cap = $("cluster-car-name");
    if (cap) cap.textContent = spec[0];
  }

  function drawBootCar() {
    var canvas = $("boot-car");
    if (!canvas) return;
    var c = canvas.getContext("2d");
    var w = canvas.width, h = canvas.height;
    c.clearRect(0, 0, w, h);
    c.strokeStyle = getComputedStyle(document.body).getPropertyValue("--accent").trim() || "#00d8ff";
    c.lineWidth = 2.2;
    c.lineJoin = "round";
    c.beginPath();
    c.moveTo(36, 108);
    c.lineTo(58, 96);
    c.lineTo(150, 90);
    c.lineTo(196, 58);
    c.lineTo(318, 52);
    c.lineTo(368, 78);
    c.lineTo(456, 82);
    c.lineTo(486, 96);
    c.lineTo(492, 108);
    c.closePath();
    c.stroke();
    c.beginPath();
    c.moveTo(168, 90);
    c.lineTo(206, 64);
    c.lineTo(312, 60);
    c.lineTo(356, 86);
    c.stroke();
    [132, 400].forEach(function (x) {
      c.beginPath();
      c.arc(x, 108, 18, 0, Math.PI * 2);
      c.stroke();
      c.beginPath();
      c.arc(x, 108, 7, 0, Math.PI * 2);
      c.stroke();
    });
  }

  function pushSeries(snap) {
    var now = Date.now();
    if (now - lastPush < 200) return;
    lastPush = now;
    Object.keys(series).forEach(function (k) {
      var v = val(snap, k);
      series[k].push(v == null ? null : Number(v));
      if (series[k].length > 90) series[k].shift();
    });
  }

  function drawGraphs() {
    var box = fit($("cluster-graphs"));
    if (!box) return;
    var c = box.c, w = box.w, h = box.h;
    c.clearRect(0, 0, w, h);
    var rows = GRAPHS.length;
    var gap = 8;
    var rh = (h - gap * (rows - 1)) / rows;
    GRAPHS.forEach(function (g, i) {
      var y = i * (rh + gap);
      var data = series[g[0]];
      c.fillStyle = "rgba(0,0,0,0.25)";
      c.fillRect(0, y, w, rh);
      c.strokeStyle = "rgba(255,255,255,0.12)";
      c.strokeRect(0.5, y + 0.5, w - 1, rh - 1);
      c.fillStyle = g[3];
      c.font = "12px Orbitron, sans-serif";
      c.textAlign = "left";
      c.fillText(g[1], 8, y + 16);
      if (!data.length) return;
      c.beginPath();
      var started = false;
      data.forEach(function (v, idx) {
        if (v == null) return;
        var x = (idx / Math.max(1, data.length - 1)) * (w - 16) + 8;
        var yy = y + rh - 8 - (Math.max(0, Math.min(g[2], v)) / g[2]) * (rh - 28);
        if (!started) { c.moveTo(x, yy); started = true; }
        else c.lineTo(x, yy);
      });
      c.strokeStyle = g[3];
      c.lineWidth = 2;
      c.stroke();
    });
  }

  function paintDiag(snap) {
    var list = $("diag-list");
    if (!list) return;
    var dtcs = (snap.meta && snap.meta.dtcs) || [];
    var count = $("diag-count");
    if (count) count.textContent = String(dtcs.length);
    if (!dtcs.length) {
      list.innerHTML = '<li class="diag-empty">Nenhum código guardado.</li>';
      return;
    }
    list.innerHTML = dtcs.map(function (d) {
      var st = (d.status === "pending") ? "PENDENTE" : "GRAVADO";
      return "<li><span class=\"code\">" + (d.code || "") + "</span><span class=\"st\">" + st + "</span><span>" +
        (d.description || "") + "</span></li>";
    }).join("");
  }

  function paintTrip(snap) {
    var kml = val(snap, "instant_kml");
    var avg = val(snap, "avg_kml");
    var dist = val(snap, "trip_distance");
    var fuel = val(snap, "trip_fuel");
    var spd = val(snap, "avg_speed");
    var secs = val(snap, "trip_time_s");
    var big = $("trip-kml");
    if (big) big.textContent = kml == null ? "—" : num(kml, 1);
    var a = $("trip-avg-kml");
    if (a) a.textContent = avg == null ? "—" : num(avg, 1) + " km/l";
    var d = $("trip-km");
    if (d) d.textContent = dist == null ? "—" : num(dist, 1) + " km";
    var f = $("trip-fuel-used");
    if (f) f.textContent = fuel == null ? "—" : num(fuel, 2) + " L";
    var s = $("trip-avg-spd");
    if (s) s.textContent = spd == null ? "—" : num(spd, 0) + " km/h";
    var t = $("trip-time");
    if (t) {
      if (secs == null) t.textContent = "—";
      else {
        secs = Math.max(0, Math.floor(secs));
        var hh = String(Math.floor(secs / 3600)).padStart(2, "0");
        var mm = String(Math.floor((secs % 3600) / 60)).padStart(2, "0");
        t.textContent = hh + ":" + mm;
      }
    }
    var m = $("trip-method");
    if (m) {
      var method = (snap.meta && snap.meta.fuel_method) || "";
      m.textContent = method === "map" ? "MAP" : (method ? "MAF" : "—");
    }
  }

  function paintThemes() {
    var box = $("theme-grid");
    if (!box || box.dataset.ready === "1") {
      var skin = document.documentElement.getAttribute("data-skin") || "hud";
      if (box) Array.prototype.forEach.call(box.children, function (card) {
        card.classList.toggle("on", card.getAttribute("data-skin") === skin);
      });
      return;
    }
    var order = global.LancerThemes ? LancerThemes.order() : Object.keys(THEME_SWATCH);
    box.innerHTML = order.map(function (id) {
      var sw = THEME_SWATCH[id] || ["#000", "#fff", id];
      return '<div class="theme-card" data-skin="' + id + '"><i style="background:' + sw[0] + ';border-bottom:4px solid ' + sw[1] + '"></i><b>' + sw[2] + "</b></div>";
    }).join("");
    box.dataset.ready = "1";
    paintThemes();
  }

  function boot() {
    return new Promise(function (resolve) {
      var el = $("cluster-boot");
      if (!el) { resolve(); return; }
      var vid = $("boot-video");
      function finish() {
        if (vid) { try { vid.pause(); } catch (e) {} vid.hidden = true; }
        el.hidden = true;
        el.onclick = null;
        resolve();
      }
      if (vid && vid.getAttribute("data-ready") === "1") {
        el.hidden = false;
        vid.hidden = false;
        vid.play().catch(function () {});
        vid.onended = finish;
        el.onclick = finish;
        setTimeout(finish, 12000);
        if (global.LancerCluster) LancerCluster.startSweep(1700);
        return;
      }
      el.hidden = false;
      drawBootCar();
      if (global.LancerCluster) LancerCluster.startSweep(1700);
      setTimeout(finish, 1900);
    });
  }

  function update(snap, ctx) {
    ctx = ctx || {};
    var ui = ctx.ui || {};
    applyFx(ui, ctx.skin || "hud");
    var widgets = (ui.cluster_widgets && ui.cluster_widgets.length) ? ui.cluster_widgets : ["fuel", "coolant", "volt", "kml"];
    renderWidgets(widgets);
    if (snap) {
      fillWidgets(snap, widgets);
      pushSeries(snap);
      if (view === "diag") paintDiag(snap);
      if (view === "trip") paintTrip(snap);
    }
    var creditEl = $("cluster-model-credit");
    if (creditEl) creditEl.textContent = ui.car_credit || "";
    if (view === "car" && global.LancerCar3D && LancerCar3D.supported()) {
      LancerCar3D.show({
        model: ui.car_model || "lancer",
        url: ui.car_url || "",
        color: ui.car_color || "#b1121a",
        skin: ctx.skin || document.documentElement.getAttribute("data-skin") || "hud",
        animate: ui.cluster_car !== false,
        yaw: ui.car_yaw != null ? ui.car_yaw : 0.55,
        scale: ui.car_scale != null ? ui.car_scale : 1,
        paint: ui.car_paint !== false,
        credit: ui.car_credit || ""
      }).catch(function () {
        drawCar(ui.car_model || "lancer", ui.car_color || "#b1121a", val(snap, "speed") || 0, ui.cluster_car !== false);
      });
    } else if (view === "car") {
      if (global.LancerCar3D) LancerCar3D.hide();
      drawCar(ui.car_model || "lancer", ui.car_color || "#b1121a", val(snap, "speed") || 0, ui.cluster_car !== false);
    } else {
      if (global.LancerCar3D) LancerCar3D.hide();
    }
    if (view === "media" && snap) {
      if (val(snap, "reverse_lamp") || val(snap, "airbag")) show("info");
    }
    var lap = $("lap-time");
    if (lap && snap) {
      var secs = val(snap, "trip_time_s");
      if (secs == null) lap.textContent = "VOLTA —";
      else {
        secs = Math.max(0, Math.floor(secs));
        var mm = String(Math.floor(secs / 60)).padStart(2, "0");
        var ss = String(secs % 60).padStart(2, "0");
        lap.textContent = "VOLTA " + mm + ":" + ss;
      }
      var delta = $("lap-delta");
      if (delta) delta.textContent = "Δ —";
    }
    if (view === "graphs") {
      drawGraphs();
    } else if (view === "themes") {
      paintThemes();
    }
  }

  global.LancerDrive = {
    boot: boot,
    update: update,
    show: function (name) { update._user = true; show(name); },
    cycle: function (step) { update._user = true; cycle(step); },
    current: function () { return view; }
  };
})(window);
