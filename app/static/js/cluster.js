/* Cluster 1920×720: arcos de velocidade e RPM, centro com marcha, viagem e mapa.
   Usa o mesmo snapshot do WebSocket. Não substitui o HUD 7". */
(function (global) {
  "use strict";

  var START = Math.PI * 0.78;
  var END = Math.PI * 2.22;
  var SWEEP = END - START;
  var TELLTALES = [
    "low_beam", "high_beam", "parking_lights", "turn_left", "turn_right",
    "parking_brake", "check_engine", "door_open", "seatbelt"
  ];
  var speed = { target: 0, display: 0, max: 240 };
  var rpm = { target: 0, display: 0, max: 8000 };
  var redline = 8000;
  var active = false;
  var raf = 0;
  var map = null;
  var marker = null;
  var mapCfg = null;
  var lastSpeedText = "";
  var lastRpmText = "";

  function $(id) { return document.getElementById(id); }
  function val(snap, key, def) {
    var s = snap && snap.signals && snap.signals[key];
    return s && s.value != null ? s.value : def;
  }
  function polar(cx, cy, r, a) {
    return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  }
  function clamp01(v) { return Math.max(0, Math.min(1, v || 0)); }

  function gearSlots(transmission) {
    return transmission === "manual" ? ["R", "N", "1", "2", "3", "4", "5", "6"] : ["P", "R", "N", "D", "L"];
  }

  function telltaleState(snap, key) {
    var lights = (snap.meta && snap.meta.lights) || {};
    var values = lights.values || {};
    var configured = lights.configured || [];
    var unused = lights.unused || "dim";
    var on = false;
    if (key === "check_engine") on = !!(snap.meta && snap.meta.mil) || !!values[key];
    else if (values[key] != null) on = !!values[key];
    else on = !!val(snap, key, 0);
    var conf = !configured.length || configured.indexOf(key) !== -1;
    if (key === "check_engine") conf = true;
    return { on: on, configured: conf, unused: unused };
  }

  function ctx2d(canvas) {
    if (!canvas) return null;
    var w = canvas.clientWidth;
    var h = canvas.clientHeight;
    if (w < 20 || h < 20) return null;
    var dpr = Math.min(global.devicePixelRatio || 1, 2);
    var W = Math.round(w * dpr);
    var H = Math.round(h * dpr);
    if (canvas.width !== W || canvas.height !== H) {
      canvas.width = W;
      canvas.height = H;
    }
    var c = canvas.getContext("2d");
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { c: c, w: w, h: h };
  }

  function strokeArc(c, cx, cy, r, a0, a1, color, width) {
    if (a1 <= a0 + 0.001) return;
    c.beginPath();
    c.arc(cx, cy, r, a0, a1);
    c.strokeStyle = color;
    c.lineWidth = width;
    c.lineCap = "butt";
    c.stroke();
  }

  function draw(canvas, frac, opts) {
    var box = ctx2d(canvas);
    if (!box) return;
    var c = box.c;
    var w = box.w;
    var h = box.h;
    frac = clamp01(frac);
    c.clearRect(0, 0, w, h);
    var cx = w / 2;
    var cy = h * 0.56;
    var r = Math.min(w * 0.40, h * 0.46);
    var perf = document.body.classList.contains("perf");
    strokeArc(c, cx, cy, r, START, END, "rgba(0, 216, 255, 0.22)", 12);
    if (opts.red != null) {
      strokeArc(c, cx, cy, r, START + opts.red * SWEEP, END, "rgba(255, 58, 58, 0.9)", 12);
    }
    if (opts.yellow != null && opts.red != null) {
      strokeArc(c, cx, cy, r, START + opts.yellow * SWEEP, START + opts.red * SWEEP, "rgba(255, 176, 0, 0.85)", 12);
    }
    var endV = START + frac * SWEEP;
    var color = "#00D8FF";
    if (opts.red != null && frac >= opts.red) color = "#ff3a3a";
    else if (opts.yellow != null && frac >= opts.yellow) color = "#ffb000";
    if (!perf) {
      c.shadowColor = color;
      c.shadowBlur = 14;
    }
    strokeArc(c, cx, cy, r, START, endV, color, 12);
    c.shadowBlur = 0;

    var steps = (opts.ticks || 6) * 4;
    var i;
    for (i = 0; i <= steps; i++) {
      var major = i % 4 === 0;
      var ang = START + (i / steps) * SWEEP;
      var a = polar(cx, cy, r - (major ? 18 : 10), ang);
      var b = polar(cx, cy, r + 2, ang);
      c.beginPath();
      c.moveTo(a[0], a[1]);
      c.lineTo(b[0], b[1]);
      c.strokeStyle = major ? "#d7f7ff" : "rgba(0, 216, 255, 0.45)";
      c.lineWidth = major ? 2 : 1;
      c.stroke();
    }
    var majors = opts.ticks || 6;
    c.fillStyle = "#b7ecf8";
    c.font = "12px Orbitron, sans-serif";
    c.textAlign = "center";
    c.textBaseline = "middle";
    for (i = 0; i <= majors; i++) {
      var t = i / majors;
      var p = polar(cx, cy, r - 34, START + t * SWEEP);
      c.fillText(opts.label(t), p[0], p[1]);
    }
    var tip = polar(cx, cy, r - 22, endV);
    c.beginPath();
    c.moveTo(cx, cy);
    c.lineTo(tip[0], tip[1]);
    c.strokeStyle = "#f7feff";
    c.lineWidth = 2.5;
    c.stroke();
    c.beginPath();
    c.arc(cx, cy, 6, 0, Math.PI * 2);
    c.fillStyle = "#00D8FF";
    c.fill();
    c.beginPath();
    c.arc(cx, cy, 2.5, 0, Math.PI * 2);
    c.fillStyle = "#f7feff";
    c.fill();
  }

  function setText(id, text) {
    var el = $(id);
    if (el && el.textContent !== text) el.textContent = text;
  }

  function paintNumbers() {
    var s = String(Math.round(speed.display));
    var r = Math.round(rpm.display).toLocaleString("pt-BR");
    if (s !== lastSpeedText) {
      lastSpeedText = s;
      setText("cluster-speed-value", s);
    }
    if (r !== lastRpmText) {
      lastRpmText = r;
      setText("cluster-rpm-value", r);
    }
  }

  function tick() {
    raf = global.requestAnimationFrame(tick);
    if (!active) return;
    speed.display += (speed.target - speed.display) * 0.22;
    rpm.display += (rpm.target - rpm.display) * 0.22;
    if (Math.abs(speed.display - speed.target) < 0.05) speed.display = speed.target;
    if (Math.abs(rpm.display - rpm.target) < 0.5) rpm.display = rpm.target;
    var redF = redline / rpm.max;
    draw($("cluster-speed-canvas"), speed.display / speed.max, {
      ticks: 6,
      label: function (t) { return String(Math.round(t * speed.max)); }
    });
    draw($("cluster-rpm-canvas"), rpm.display / rpm.max, {
      ticks: 8,
      yellow: 0.7,
      red: redF,
      label: function (t) { return String(Math.round(t * 8)); }
    });
    paintNumbers();
  }

  function renderGear(value, transmission) {
    var big = $("cluster-gear");
    var strip = $("cluster-gear-strip");
    var label = value == null || value === "" ? "—" : String(value).toUpperCase();
    if (label === "0") label = "N";
    if (big) big.textContent = label;
    var slots = gearSlots(transmission);
    if (!strip) return;
    if (strip.dataset.slots !== slots.join("")) {
      strip.dataset.slots = slots.join("");
      strip.innerHTML = slots.map(function (g) {
        return '<span data-g="' + g + '">' + g + "</span>";
      }).join("");
    }
    Array.prototype.forEach.call(strip.querySelectorAll("span"), function (s) {
      s.classList.toggle("on", s.getAttribute("data-g") === label);
    });
  }

  function num(n, digits) {
    if (n == null || Number.isNaN(Number(n))) return "—";
    return Number(n).toLocaleString("pt-BR", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits
    });
  }

  function setStat(id, cls) {
    var el = $(id);
    if (!el) return;
    el.classList.remove("warn", "bad");
    if (cls) el.classList.add(cls);
  }

  function ensureMap() {
    if (map || !mapCfg || !global.L) return;
    var el = $("cluster-map");
    if (!el || el.offsetWidth < 20 || el.offsetHeight < 20) return;
    var lat = mapCfg.default_lat || -23.55;
    var lon = mapCfg.default_lon || -46.63;
    map = L.map(el, {
      zoomControl: false,
      attributionControl: false,
      dragging: false,
      scrollWheelZoom: false,
      doubleClickZoom: false,
      boxZoom: false,
      keyboard: false,
      tap: false
    }).setView([lat, lon], mapCfg.default_zoom || 15);
    if (mapCfg.online_url) {
      L.tileLayer(mapCfg.online_url, { maxZoom: 19 }).addTo(map);
    }
    if (mapCfg.offline_ok && mapCfg.offline_url) {
      L.tileLayer(mapCfg.offline_url, { maxZoom: 18 }).addTo(map);
    }
    marker = L.marker([lat, lon], {
      icon: L.divIcon({
        className: "",
        html: '<div class="cluster-pin"></div>',
        iconSize: [14, 14],
        iconAnchor: [7, 7]
      })
    }).addTo(map);
    setTimeout(function () { if (map) map.invalidateSize(); }, 60);
  }

  function update(snap, ctx) {
    ctx = ctx || {};
    if (!snap) return;
    var units = ctx.units || {};
    var speedU = units.speed === "mph" ? "mph" : "km/h";
    var tempU = units.temperature === "f" ? "°F" : "°C";
    var spd = val(snap, "speed_fused", null);
    if (spd == null) spd = val(snap, "speed", 0) || 0;
    if (units.speed === "mph") {
      spd = spd * 0.621371;
      speed.max = 160;
    } else {
      speed.max = 240;
    }
    speed.target = spd;
    var rv = val(snap, "rpm", 0) || 0;
    rpm.target = rv;
    if (ctx.redline) redline = ctx.redline;
    setText("cluster-speed-unit", speedU);

    var gearMeta = snap.meta && snap.meta.gear;
    var g = (gearMeta && gearMeta.value != null) ? gearMeta.value : val(snap, "gear_label", null);
    if (g == null) g = val(snap, "gear", null);
    var trans = ctx.transmission || (snap.meta && snap.meta.transmission) || "cvt";
    renderGear(g, trans);
    setText("cluster-trans", String(trans).toUpperCase());

    TELLTALES.forEach(function (key) {
      var el = $("ct-" + key);
      if (!el) return;
      var st = telltaleState(snap, key);
      el.classList.toggle("on", !!st.on);
      el.classList.toggle("unconfigured", !st.configured);
      el.classList.toggle("hide-unused", !st.configured && st.unused === "hide");
    });

    var cool = val(snap, "coolant_temp", null);
    if (cool != null && tempU === "°F") cool = cool * 9 / 5 + 32;
    setText("cluster-coolant", cool == null ? "—" : num(cool, 0) + tempU);
    var coolMax = (ctx.coolantMax != null ? ctx.coolantMax : 105);
    if (tempU === "°F") coolMax = coolMax * 9 / 5 + 32;
    setStat("stat-coolant", cool == null ? "" : (cool >= coolMax ? "bad" : (cool >= coolMax - 8 ? "warn" : "")));

    var volt = val(snap, "battery_voltage", null);
    if (volt == null) volt = val(snap, "module_voltage", null);
    setText("cluster-volt", volt == null ? "—" : num(volt, 1) + " V");
    var vLow = ctx.voltLow != null ? ctx.voltLow : 11.8;
    var vHigh = ctx.voltHigh != null ? ctx.voltHigh : 15.2;
    var vCls = "";
    if (volt != null && (volt < vLow || volt > vHigh)) vCls = "bad";
    else if (volt != null && volt < vLow + 0.4) vCls = "warn";
    setStat("stat-volt", vCls);

    var fuel = val(snap, "fuel_level", null);
    setText("cluster-fuel", fuel == null ? "—" : num(fuel, 0) + "%");
    var fill = $("cluster-fuel-fill");
    if (fill) fill.style.width = (fuel == null ? 0 : clamp01(fuel / 100) * 100) + "%";
    setStat("stat-fuel", fuel == null ? "" : (fuel < 12 ? "bad" : (fuel < 20 ? "warn" : "")));
    var range = val(snap, "fuel_range_km", null);
    setText("cluster-range", range == null ? "" : num(range, 0) + " km");

    var dist = val(snap, "trip_distance", null);
    setText("cluster-trip", dist == null ? "—" : num(dist, 1) + " km");
    var secs = val(snap, "trip_time_s", null);
    if (secs == null) setText("cluster-trip-time", "");
    else {
      secs = Math.max(0, Math.floor(secs));
      var hh = String(Math.floor(secs / 3600)).padStart(2, "0");
      var mm = String(Math.floor((secs % 3600) / 60)).padStart(2, "0");
      var ss = String(secs % 60).padStart(2, "0");
      setText("cluster-trip-time", hh + ":" + mm + ":" + ss);
    }

    var alerts = (snap.meta && snap.meta.alerts) || [];
    var banner = $("cluster-alert");
    if (banner) {
      if (alerts.length) {
        banner.textContent = String(alerts[0].title || alerts[0].code || "AVISO").toUpperCase();
        banner.classList.add("on");
        var lvl = String(alerts[0].level || alerts[0].severity || "").toLowerCase();
        banner.classList.toggle("bad", lvl === "critical" || lvl === "high" || lvl === "bad");
      } else {
        banner.textContent = "";
        banner.classList.remove("on", "bad");
      }
    }

    var meta = snap.meta || {};
    var obd = $("cluster-obd");
    var gps = $("cluster-gps");
    if (obd) obd.dataset.ok = meta.vehicle_connected ? "1" : "0";
    if (gps) gps.dataset.ok = meta.gps_connected ? "1" : "0";
    setText("cluster-src", String(meta.source || "—").toUpperCase());

    var gpsSpd = val(snap, "gps_speed", null);
    if (gpsSpd != null && units.speed === "mph") gpsSpd *= 0.621371;
    setText("cluster-gps-speed", "GPS " + (gpsSpd == null ? "—" : Math.round(gpsSpd) + " " + speedU));
    var hdg = val(snap, "gps_heading", null);
    setText("cluster-heading", hdg == null ? "RUMO —" : "RUMO " + Math.round(hdg) + "°");
    var sats = val(snap, "gps_sats", null);
    setText("cluster-sats", "SAT " + (sats == null ? "—" : Math.round(sats)));

    var lat = val(snap, "gps_lat", null);
    var lon = val(snap, "gps_lon", null);
    if (map && marker && lat != null && lon != null) {
      var ll = [lat, lon];
      marker.setLatLng(ll);
      map.panTo(ll, { animate: false });
    }
    if (active) ensureMap();
  }

  function setActive(on) {
    active = !!on;
    if (active && !raf) raf = global.requestAnimationFrame(tick);
    if (active) ensureMap();
  }

  function mount(cfg) {
    mapCfg = cfg || mapCfg || {};
    if (document.documentElement.classList.contains("layout-cluster")) setActive(true);
  }

  function clock(text) { setText("cluster-clock", text); }

  global.LancerCluster = {
    update: update,
    setActive: setActive,
    mount: mount,
    clock: clock
  };
})(window);
