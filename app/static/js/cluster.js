/* Cluster 1920×720: arcos de velocidade e RPM, centro com marcha, viagem e mapa.
   Usa o mesmo snapshot do WebSocket. Não substitui o HUD 7". */
(function (global) {
  "use strict";

  var TELLTALES = [
    "low_beam", "high_beam", "parking_lights", "turn_left", "turn_right",
    "parking_brake", "brake", "check_engine", "door_open", "seatbelt",
    "abs", "oil", "battery_lamp", "airbag", "reverse_lamp"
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

  function draw(canvas, frac, opts) {
    var box = ctx2d(canvas);
    if (!box || !global.LancerThemes) return;
    var skin = document.documentElement.getAttribute("data-skin") || "hud";
    LancerThemes.draw(skin, box, frac, opts);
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

  var sweepUntil = 0;

  function startSweep(ms) {
    sweepUntil = Date.now() + (ms || 1700);
    speed.display = 0;
    rpm.display = 0;
  }

  function tick() {
    raf = global.requestAnimationFrame(tick);
    if (!active) return;
    if (Date.now() < sweepUntil) {
      var left = (sweepUntil - Date.now()) / 1700;
      var tri = left > 0.5 ? (1 - left) * 2 : left * 2;
      speed.display = tri * speed.max;
      rpm.display = tri * rpm.max;
    } else {
      speed.display += (speed.target - speed.display) * 0.22;
      rpm.display += (rpm.target - rpm.display) * 0.22;
      if (Math.abs(speed.display - speed.target) < 0.05) speed.display = speed.target;
      if (Math.abs(rpm.display - rpm.target) < 0.5) rpm.display = rpm.target;
    }
    var redF = redline / rpm.max;
    draw($("cluster-speed-canvas"), speed.display / speed.max, {
      ticks: 6,
      kind: "speed",
      label: function (t) { return String(Math.round(t * speed.max)); }
    });
    var rpmFrac = rpm.display / rpm.max;
    draw($("cluster-rpm-canvas"), rpmFrac, {
      ticks: 8,
      kind: "rpm",
      yellow: 0.7,
      red: redF,
      label: function (t) { return String(Math.round(t * 8)); }
    });
    paintShift(rpmFrac, redF);
    paintNumbers();
  }

  function paintShift(frac, red) {
    var bar = $("shift-lights");
    if (!bar) return;
    var skin = document.documentElement.getAttribute("data-skin") || "";
    var show = skin === "corrida" || skin === "pista";
    bar.hidden = !show;
    if (!show) return;
    if (!bar.childElementCount) {
      for (var i = 0; i < 12; i++) bar.appendChild(document.createElement("i"));
    }
    var n = Math.round(Math.max(0, Math.min(1, frac)) * 12);
    Array.prototype.forEach.call(bar.children, function (el, i) {
      el.className = i < n ? (i >= 9 ? "hot" : "on") : "";
    });
    bar.classList.toggle("cut", red != null && frac >= red);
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
    var link = meta.vehicle_link || (meta.vehicle_connected ? "connected" : "waiting");
    if (obd) {
      obd.dataset.ok = meta.vehicle_connected ? "1" : (link === "reconnecting" ? "wait" : "0");
      obd.textContent = meta.vehicle_connected ? "OBD" : (link === "reconnecting" ? "LIGANDO" : "SEM ECU");
    }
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
    if (document.documentElement.classList.contains("layout-cluster") || document.documentElement.classList.contains("layout-multimidia")) setActive(true);
  }

  function clock(text) { setText("cluster-clock", text); }

  function invalidateMap() {
    if (map) setTimeout(function () { map.invalidateSize(); }, 40);
  }

  global.LancerCluster = {
    update: update,
    setActive: setActive,
    mount: mount,
    clock: clock,
    startSweep: startSweep,
    invalidateMap: invalidateMap
  };
})(window);
