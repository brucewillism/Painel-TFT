/* Visor glTF/GLB do cluster: PBR, reflexo de ambiente, sombra suave,
   cor de pintura, teto de 30 fps e quadro parado se o Pi 4 não aguentar. */
(function (global) {
  "use strict";

  var FALLBACK = "/static/models/innerscene/sedan.glb";
  var CUSTOM = "/static/models/uploads/car.glb";
  var THEME = {
    hud: { key: 0xfff4ea, rim: 0x00d8ff, amb: 0x1a1c22, sky: "#1a2430", ground: "#07080c", exp: 1.0, keyI: 1.35, rimI: 0.35 },
    classic: { key: 0xffe2b0, rim: 0xff9a2e, amb: 0x2a221c, sky: "#2a2018", ground: "#100c08", exp: 0.95, keyI: 1.45, rimI: 0.28 },
    moderno: { key: 0xffffff, rim: 0xd7dde6, amb: 0x1c1e24, sky: "#1a1e26", ground: "#07080b", exp: 1.0, keyI: 1.5, rimI: 0.22 },
    gamer: { key: 0xfff0ff, rim: 0xff2bd6, amb: 0x221828, sky: "#241430", ground: "#07010f", exp: 1.0, keyI: 1.25, rimI: 0.45 },
    esportivo: { key: 0xffffff, rim: 0xe10600, amb: 0x241818, sky: "#241414", ground: "#070707", exp: 1.0, keyI: 1.35, rimI: 0.32 },
    retro: { key: 0xffd6f2, rim: 0x01cdfe, amb: 0x241820, sky: "#281420", ground: "#14081c", exp: 1.0, keyI: 1.2, rimI: 0.4 },
    noite: { key: 0xffb25a, rim: 0x6a4018, amb: 0x14110e, sky: "#16120e", ground: "#050403", exp: 0.7, keyI: 0.7, rimI: 0.12 }
  };

  var renderer, scene, camera, root, keyLight, rimLight, ambLight, pmrem, stage;
  var paintMeshes = [];
  var raf = 0;
  var running = false;
  var frozen = false;
  var last = 0;
  var samples = [];
  var spin = 0;
  var framed = false;
  var framedScale = null;
  var loadedUrl = "";
  var pendingUrl = "";
  var generation = 0;
  var appliedSkin = "";
  var appliedColor = "";
  var appliedPaint = true;
  var loading = null;
  var opts = { color: "#b1121a", skin: "hud", animate: true, model: "lancer", yaw: 0.55, scale: 1, paint: true, credit: "", url: "" };

  function supported() {
    return !!(global.THREE && THREE.WebGLRenderer && THREE.MeshStandardMaterial);
  }

  function hexColor(hex) {
    var c = new THREE.Color();
    try { c.set(hex || "#b1121a"); } catch (e) { c.set("#b1121a"); }
    return c;
  }

  function accessorArray(json, bin, idx) {
    var acc = json.accessors[idx];
    var bv = json.bufferViews[acc.bufferView];
    var off = (bv.byteOffset || 0) + (acc.byteOffset || 0);
    var elems = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[acc.type];
    var cb = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 }[acc.componentType];
    var stride = bv.byteStride || elems * cb;
    var count = acc.count;
    var view = new DataView(bin, off);
    var i, j;
    if (acc.componentType === 5126) {
      if (stride === elems * 4 && (off % 4) === 0) return new Float32Array(bin, off, count * elems);
      var f = new Float32Array(count * elems);
      for (i = 0; i < count; i++) for (j = 0; j < elems; j++) f[i * elems + j] = view.getFloat32(i * stride + j * 4, true);
      return f;
    }
    if (acc.componentType === 5123) {
      if (stride === 2 && (off % 2) === 0) return new Uint16Array(bin, off, count);
      var u = new Uint16Array(count);
      for (i = 0; i < count; i++) u[i] = view.getUint16(i * stride, true);
      return u;
    }
    if (acc.componentType === 5125) {
      var u32 = new Uint32Array(count);
      for (i = 0; i < count; i++) u32[i] = view.getUint32(i * stride, true);
      return u32;
    }
    if (acc.componentType === 5121) {
      return new Uint8Array(bin, off, count * elems);
    }
    throw new Error("accessor " + acc.componentType);
  }

  function isPaint(nodeName, matName) {
    var n = ((nodeName || "") + " " + (matName || "")).toLowerCase();
    if (/glass|tire|tyre|wheel|rim|spoke|hub|brake|lamp|light|grille|wiper|underbody|registration|chrome|rubber|steel|handle|seam|interior|leather|carpet|plastic/.test(n)) return false;
    return /paint|coach|cab|roof|mirror shell|exterior|body|blue|carpaint|lataria|carroceria/.test(n);
  }

  function makeMaterial(def) {
    var pbr = (def && def.pbrMetallicRoughness) || {};
    var base = pbr.baseColorFactor || [1, 1, 1, 1];
    var name = ((def && def.name) || "").toLowerCase();
    var mat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(base[0], base[1], base[2]),
      metalness: pbr.metallicFactor != null ? pbr.metallicFactor : 0.0,
      roughness: pbr.roughnessFactor != null ? pbr.roughnessFactor : 0.45,
      envMapIntensity: 1.15
    });
    mat.name = name;
    if (name === "glass") {
      mat.transparent = true;
      mat.opacity = 0.38;
      mat.roughness = 0.04;
      mat.metalness = 0.05;
      mat.depthWrite = false;
    } else if (name === "lamp") {
      mat.emissive = new THREE.Color(0xf7fbff);
      mat.emissiveIntensity = 2.2;
    } else if (name === "tail") {
      mat.emissive = new THREE.Color(0xff2430);
      mat.emissiveIntensity = 1.4;
      mat.color.set("#3a0508");
    } else if (name === "chrome" || name === "steel") {
      mat.metalness = Math.max(mat.metalness, 0.85);
      mat.roughness = Math.min(mat.roughness, 0.28);
    } else if (name === "rubber") {
      mat.roughness = Math.max(mat.roughness, 0.7);
    }
    return mat;
  }

  function parseGLB(buffer) {
    var dv = new DataView(buffer);
    if (dv.getUint32(0, true) !== 0x46546C67) throw new Error("não é GLB");
    var jsonLen = dv.getUint32(12, true);
    var json = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 20, jsonLen)));
    var binOff = 20 + jsonLen;
    var binLen = dv.getUint32(binOff, true);
    var bin = buffer.slice(binOff + 8, binOff + 8 + binLen);
    var materials = (json.materials || []).map(makeMaterial);
    var group = new THREE.Group();
    var texJobs = [];
    paintMeshes = [];

    function addMesh(node, parent) {
      var g = new THREE.Group();
      g.name = node.name || "";
      if (node.translation) g.position.fromArray(node.translation);
      if (node.rotation) g.quaternion.fromArray(node.rotation);
      if (node.scale) g.scale.fromArray(node.scale);
      if (node.matrix) {
        var m = new THREE.Matrix4().fromArray(node.matrix);
        m.decompose(g.position, g.quaternion, g.scale);
      }
      if (node.mesh != null) {
        var meshDef = json.meshes[node.mesh];
        (meshDef.primitives || []).forEach(function (prim) {
          if (prim.mode != null && prim.mode !== 4) return;
          var geo = new THREE.BufferGeometry();
          var pos = accessorArray(json, bin, prim.attributes.POSITION);
          geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
          if (prim.attributes.NORMAL != null) {
            geo.setAttribute("normal", new THREE.BufferAttribute(accessorArray(json, bin, prim.attributes.NORMAL), 3));
          }
          if (prim.indices != null) geo.setIndex(new THREE.BufferAttribute(accessorArray(json, bin, prim.indices), 1));
          if (!geo.getAttribute("normal")) geo.computeVertexNormals();
          var mat = materials[prim.material] ? materials[prim.material].clone() : new THREE.MeshStandardMaterial({ color: 0x888888, metalness: 0.4, roughness: 0.45 });
          var mesh = new THREE.Mesh(geo, mat);
          mesh.castShadow = mat.name !== "glass";
          mesh.receiveShadow = true;
          var matName = (json.materials && json.materials[prim.material] && json.materials[prim.material].name) || mat.name;
          mesh.userData.matKey = matName || ("mat-" + prim.material);
          mesh.userData.area = surfaceArea(geo);
          mesh.userData.baseColor = mat.color.clone();
          if (isPaint(node.name, matName)) {
            mesh.userData.paint = true;
            paintMeshes.push(mesh);
          }
          var srcMat = (json.materials || [])[prim.material] || {};
          var pbrTex = (srcMat.pbrMetallicRoughness || {}).baseColorTexture;
          if (pbrTex && pbrTex.index != null) texJobs.push({ mat: mat, index: pbrTex.index });
          g.add(mesh);
        });
      }
      parent.add(g);
      (node.children || []).forEach(function (ci) { addMesh(json.nodes[ci], g); });
    }

    var sceneIndex = (json.scenes && json.scenes[json.scene || 0]) || { nodes: [] };
    (sceneIndex.nodes || []).forEach(function (ni) { addMesh(json.nodes[ni], group); });
    if (!group.children.length) json.nodes.forEach(function (n) { addMesh(n, group); });
    if (!paintMeshes.length) {
      var areas = {};
      group.traverse(function (o) {
        if (!o.isMesh) return;
        var key = o.userData.matKey || "";
        areas[key] = (areas[key] || 0) + (o.userData.area || 0);
      });
      var best = "", bestArea = 0;
      Object.keys(areas).forEach(function (key) {
        if (areas[key] > bestArea) { bestArea = areas[key]; best = key; }
      });
      if (best) {
        group.traverse(function (o) {
          if (o.isMesh && o.userData.matKey === best) {
            o.userData.paint = true;
            paintMeshes.push(o);
          }
        });
      }
    }
    attachTextures(json, bin, texJobs);
    var meshes = 0;
    group.traverse(function (o) { if (o.isMesh) meshes += 1; });
    if (!meshes) throw new Error("sem malha");
    return group;
  }

  function surfaceArea(geo) {
    var pos = geo.getAttribute("position");
    if (!pos) return 0;
    var idx = geo.getIndex();
    var count = idx ? idx.count : pos.count;
    var tris = Math.floor(count / 3);
    var step = Math.max(1, Math.floor(tris / 6000));
    var area = 0;
    function at(i) {
      var vi = idx ? idx.getX(i) : i;
      return [pos.getX(vi), pos.getY(vi), pos.getZ(vi)];
    }
    for (var i = 0; i + 2 < count; i += 3 * step) {
      var a = at(i), b = at(i + 1), c = at(i + 2);
      var ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2];
      var vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2];
      var cx = uy * vz - uz * vy, cy = uz * vx - ux * vz, cz = ux * vy - uy * vx;
      area += Math.sqrt(cx * cx + cy * cy + cz * cz) * step;
    }
    return area * 0.5;
  }

  function attachTextures(json, bin, jobs) {
    if (!jobs.length) return;
    var images = json.images || [];
    var textures = json.textures || [];
    jobs.forEach(function (job) {
      var tex = textures[job.index];
      if (!tex) return;
      var image = images[tex.source];
      if (!image || image.bufferView == null) return;
      var view = json.bufferViews[image.bufferView];
      if (!view) return;
      var start = view.byteOffset || 0;
      var bytes = bin.slice(start, start + (view.byteLength || 0));
      var blob = new Blob([bytes], { type: image.mimeType || "image/png" });
      var url = URL.createObjectURL(blob);
      var el = new Image();
      el.onload = function () {
        var map = new THREE.Texture(el);
        map.needsUpdate = true;
        if (THREE.SRGBColorSpace) map.colorSpace = THREE.SRGBColorSpace;
        job.mat.map = map;
        job.mat.needsUpdate = true;
        URL.revokeObjectURL(url);
      };
      el.src = url;
    });
  }

  function fitModel(obj) {
    obj.updateMatrixWorld(true);
    var box = new THREE.Box3().setFromObject(obj);
    var size = box.getSize(new THREE.Vector3());
    if (size.y > size.x * 1.15 && size.y > size.z * 1.15) {
      var lay = new THREE.Group();
      lay.rotation.x = -Math.PI / 2;
      lay.add(obj);
      obj = lay;
      obj.updateMatrixWorld(true);
      box = new THREE.Box3().setFromObject(obj);
      size = box.getSize(new THREE.Vector3());
    }
    var center = box.getCenter(new THREE.Vector3());
    var holder = new THREE.Group();
    obj.position.set(-center.x, -box.min.y, -center.z);
    holder.add(obj);
    var longest = Math.max(size.x, size.z, 0.001);
    var fit = 3.6 / longest;
    holder.scale.setScalar(fit);
    holder.userData.fitScale = fit;
    return holder;
  }

  function skyCanvas(top, bottom) {
    var c = document.createElement("canvas");
    c.width = c.height = 64;
    var g = c.getContext("2d");
    var grd = g.createLinearGradient(0, 0, 0, 64);
    grd.addColorStop(0, top);
    grd.addColorStop(1, bottom);
    g.fillStyle = grd;
    g.fillRect(0, 0, 64, 64);
    return c;
  }

  function applyTheme(skin) {
    var t = THEME[skin] || THEME.hud;
    if (!scene) return;
    ambLight.color.setHex(t.amb);
    ambLight.intensity = skin === "noite" ? 0.35 : 0.55;
    keyLight.color.setHex(t.key);
    keyLight.intensity = t.keyI;
    rimLight.color.setHex(t.rim);
    rimLight.intensity = t.rimI;
    if (renderer.toneMappingExposure != null) renderer.toneMappingExposure = t.exp;
    var top = t.sky, bot = t.ground;
    var faces = [skyCanvas(top, bot), skyCanvas(top, bot), skyCanvas(top, top), skyCanvas(bot, bot), skyCanvas(top, bot), skyCanvas(top, bot)];
    var cube = new THREE.CubeTexture(faces);
    cube.needsUpdate = true;
    if (pmrem) {
      var prev = scene.environment;
      var target = pmrem.fromCubemap(cube);
      scene.environment = target.texture;
      if (prev && prev.dispose) prev.dispose();
    }
    cube.dispose();
  }

  function applyColor(hex) {
    var col = hexColor(hex);
    paintMeshes.forEach(function (mesh) {
      var prev = mesh.material;
      if (!prev) return;
      if (opts.paint === false) {
        if (mesh.userData.baseColor) prev.color.copy(mesh.userData.baseColor);
        return;
      }
      if (THREE.MeshPhysicalMaterial && !(prev instanceof THREE.MeshPhysicalMaterial)) {
        mesh.material = new THREE.MeshPhysicalMaterial({
          color: col,
          metalness: 0.22,
          roughness: 0.38,
          clearcoat: 0.45,
          clearcoatRoughness: 0.22,
          envMapIntensity: 0.28,
          map: prev.map || null
        });
        if (prev && prev.dispose) prev.dispose();
        return;
      }
      prev.color.copy(col);
      prev.metalness = 0.22;
      prev.roughness = 0.38;
      if (prev.clearcoat != null) {
        prev.clearcoat = 0.45;
        prev.clearcoatRoughness = 0.22;
      }
      prev.envMapIntensity = 0.28;
    });
  }

  function ensure(el) {
    if (renderer) {
      if (renderer.domElement.parentNode !== el) el.appendChild(renderer.domElement);
      return;
    }
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
    renderer.setPixelRatio(Math.min(global.devicePixelRatio || 1, 1.25));
    if (THREE.SRGBColorSpace) renderer.outputColorSpace = THREE.SRGBColorSpace;
    if (THREE.ACESFilmicToneMapping) renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    el.appendChild(renderer.domElement);
    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(28, 1, 0.05, 80);
    camera.position.set(2.4, 1.05, 2.1);
    ambLight = new THREE.AmbientLight(0x204060, 0.55);
    scene.add(ambLight);
    keyLight = new THREE.DirectionalLight(0xffffff, 2.4);
    keyLight.position.set(3.2, 2.4, 4.6);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(512, 512);
    keyLight.shadow.camera.near = 0.5;
    keyLight.shadow.camera.far = 24;
    keyLight.shadow.camera.left = keyLight.shadow.camera.bottom = -5;
    keyLight.shadow.camera.right = keyLight.shadow.camera.top = 5;
    scene.add(keyLight);
    rimLight = new THREE.DirectionalLight(0x00d8ff, 1.4);
    rimLight.position.set(-3.2, 1.1, -4.2);
    scene.add(rimLight);
    var ground = new THREE.Mesh(new THREE.CircleGeometry(4.8, 48), new THREE.ShadowMaterial({ opacity: 0.42 }));
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = 0.01;
    ground.receiveShadow = true;
    scene.add(ground);
    pmrem = new THREE.PMREMGenerator(renderer);
  }

  function resize() {
    if (!renderer || !stage) return;
    var w = stage.clientWidth, h = stage.clientHeight;
    if (w < 20 || h < 20) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }

  function frameCamera() {
    root.updateMatrixWorld(true);
    var box = new THREE.Box3().setFromObject(root);
    if (box.isEmpty()) return;
    var sphere = box.getBoundingSphere(new THREE.Sphere());
    if (!sphere.radius) return;
    var aspect = Math.max(camera.aspect || 1.2, 0.6);
    var vFov = (camera.fov * Math.PI) / 180;
    var hFov = 2 * Math.atan(Math.tan(vFov / 2) * aspect);
    var dist = Math.min(
      sphere.radius / Math.sin(vFov / 2),
      sphere.radius / Math.sin(hFov / 2)
    ) * 0.88;
    var dir = new THREE.Vector3(1.05, 0.42, 0.86).normalize();
    camera.position.copy(sphere.center).addScaledVector(dir, dist);
    camera.near = Math.max(0.01, dist * 0.01);
    camera.far = dist + sphere.radius * 8;
    camera.lookAt(sphere.center);
    camera.updateProjectionMatrix();
  }

  function paint() {
    if (!renderer || !root) return;
    resize();
    var base = Number(opts.yaw);
    if (!isFinite(base)) base = 0.55;
    root.rotation.y = base + spin;
    var sc = Number(opts.scale);
    if (!isFinite(sc) || sc <= 0) sc = 1;
    if (root.userData.fitScale) root.scale.setScalar(root.userData.fitScale * sc);
    if (!framed && stage && stage.clientWidth > 20 && stage.clientHeight > 20) {
      frameCamera();
      framed = true;
    }
    renderer.render(scene, camera);
  }

  function loop(t) {
    raf = 0;
    if (!running || frozen) return;
    if (t - last < 33) {
      raf = global.requestAnimationFrame(loop);
      return;
    }
    var dt = t - last || 33;
    last = t;
    samples.push(1000 / dt);
    if (samples.length > 24) samples.shift();
    if (samples.length >= 24) {
      var avg = samples.reduce(function (a, b) { return a + b; }, 0) / samples.length;
      if (avg < 14) {
        frozen = true;
        paint();
        var cap = document.getElementById("cluster-car-name");
        if (cap && cap.textContent.indexOf("estático") < 0) cap.textContent += " · estático";
        return;
      }
    }
    if (opts.animate) spin += 0.012;
    paint();
    raf = global.requestAnimationFrame(loop);
  }

  function setCaption() {
    var cap = document.getElementById("cluster-car-name");
    if (!cap) return;
    var text = opts.credit || (opts.model === "custom" ? "GLB ENVIADO" : "SEDÃ CC0 · INSTALE O LANCER");
    cap.textContent = text;
    cap.classList.toggle("long", text.length > 42);
  }

  function load(url, gen) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error("modelo " + r.status);
      return r.arrayBuffer();
    }).then(function (buf) {
      if (gen != null && gen !== generation) return;
      if (root) {
        scene.remove(root);
        root.traverse(function (o) {
          if (o.geometry) o.geometry.dispose();
          if (o.material && o.material.dispose) o.material.dispose();
        });
      }
      var parsed = parseGLB(buf);
      root = fitModel(parsed);
      scene.add(root);
      loadedUrl = url;
      spin = 0;
      framed = false;
      applyColor(opts.color);
      appliedColor = opts.color;
      appliedPaint = opts.paint !== false;
      applyTheme(opts.skin);
      paint();
    });
  }

  function resolveUrl(model, explicit) {
    if (explicit) return explicit;
    if (model === "custom") return CUSTOM;
    if (model && String(model).indexOf("sf:") === 0) return "/static/models/uploads/" + String(model).slice(3) + ".glb";
    return FALLBACK;
  }

  function show(next) {
    opts = Object.assign({ yaw: 0.55, scale: 1, paint: true, credit: "", url: "" }, opts, next || {});
    stage = document.getElementById("cluster-car-stage");
    if (!stage || !supported()) return Promise.reject(new Error("sem webgl"));
    var flat = document.getElementById("cluster-car");
    if (flat) flat.hidden = true;
    ensure(stage);
    setCaption();
    var sc = Number(opts.scale);
    if (!isFinite(sc) || sc <= 0) sc = 1;
    if (sc !== framedScale) { framed = false; framedScale = sc; }
    running = true;
    if (!raf) raf = global.requestAnimationFrame(loop);
    var url = resolveUrl(opts.model, opts.url);
    if (url !== loadedUrl && pendingUrl !== url) {
      pendingUrl = url;
      var gen = ++generation;
      loading = load(url, gen).finally(function () {
        if (pendingUrl === url) loading = null;
      });
    }
    var job = loading || Promise.resolve();
    return job.then(function () {
      if (opts.color !== appliedColor || opts.paint !== appliedPaint) {
        applyColor(opts.color);
        appliedColor = opts.color;
        appliedPaint = opts.paint !== false;
      }
      if (opts.skin !== appliedSkin) {
        applyTheme(opts.skin);
        appliedSkin = opts.skin;
      }
      paint();
    }).catch(function () {
      if (opts.model && opts.model !== "lancer") {
        opts.model = "lancer";
        opts.url = "";
        opts.credit = "";
        setCaption();
        pendingUrl = FALLBACK;
        return load(FALLBACK, ++generation);
      }
      throw new Error("glb");
    });
  }

  function hide() {
    running = false;
    if (raf) {
      global.cancelAnimationFrame(raf);
      raf = 0;
    }
  }

  function setYaw(v) { opts.yaw = v; framed = false; paint(); }

  global.LancerCar3D = {
    supported: supported,
    show: show,
    hide: hide,
    setYaw: setYaw,
    paint: paint,
    fallbackUrl: FALLBACK,
    customUrl: CUSTOM
  };
})(window);
