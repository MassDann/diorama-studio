// DioramaStage v4 — HTML5 Three.js + 2D HUD Generative Explainer Engine (1080x1920 9:16)
// Combines smooth beveled 3D WebGL scenes, rich animated backgrounds, and razor-sharp 2D diagrams/HUD.
(function () {
  const DEG = Math.PI / 180;

  // Approximate world continent polygons [lon, lat] for procedural Earth texture & flat Mercator map
  const CONTINENTS = [
    // North America
    [[-165,65],[-140,70],[-105,72],[-80,65],[-60,50],[-75,35],[-82,25],[-95,18],[-85,10],[-105,20],[-122,37],[-135,55]],
    // South America
    [[-80,10],[-62,10],[-35,-6],[-42,-23],[-58,-38],[-68,-54],[-75,-45],[-72,-18],[-81,-4]],
    // Europe + Asia
    [[-10,36],[0,44],[-5,56],[12,68],[45,70],[95,74],[140,70],[170,64],[142,45],[128,36],[120,23],[104,2],[98,16],[80,8],[70,22],[55,24],[42,14],[34,30],[26,37],[14,38]],
    // Africa
    [[-17,15],[-6,35],[12,37],[32,31],[43,12],[51,11],[40,-15],[28,-33],[18,-34],[12,-18],[9,4],[-8,5]],
    // Australia
    [[114,-22],[130,-12],[143,-12],[153,-27],[146,-38],[132,-33],[115,-34]],
    // Indonesia / Maritime SE Asia islands
    [[96,5],[106,-6],[115,-8],[120,-5],[114,2],[102,2]],
    [[125,1],[138,-3],[148,-8],[138,-8],[127,-4]],
    // Greenland
    [[-52,60],[-22,64],[-18,78],[-48,82],[-58,72]],
  ];

  function drawWorldContinents(ctx, w, h, opts = {}) {
    // Rich ocean depth gradient (deeper near poles, vibrant turquoise-blue near equator)
    const og = ctx.createLinearGradient(0, 0, 0, h);
    og.addColorStop(0, opts.oceanPole || "#0c3566");
    og.addColorStop(0.25, opts.ocean || "#1560b0");
    og.addColorStop(0.5, opts.oceanMid || "#1e78c8");
    og.addColorStop(0.75, opts.ocean || "#1560b0");
    og.addColorStop(1, opts.oceanPole || "#0c3566");
    ctx.fillStyle = og;
    ctx.fillRect(0, 0, w, h);

    if (opts.grid) {
      ctx.strokeStyle = "rgba(255,255,255,0.11)";
      ctx.lineWidth = Math.max(1, w * 0.0012);
      for (let lon = -150; lon <= 180; lon += 30) {
        const x = ((lon + 180) / 360) * w;
        ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
      }
      for (let lat = -60; lat <= 60; lat += 30) {
        const y = ((90 - lat) / 180) * h;
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
      }
      ctx.strokeStyle = "rgba(250,204,21,0.40)";
      ctx.beginPath(); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke();
    }

    // Draw continents with bright coastal halo + biome gradient (lush green + warm desert/highland tint)
    const lg = ctx.createLinearGradient(0, 0, 0, h);
    lg.addColorStop(0, "#6ee7b7");
    lg.addColorStop(0.32, opts.land || "#34b876");
    lg.addColorStop(0.5, "#22a062");
    lg.addColorStop(0.72, "#46c47e");
    lg.addColorStop(1, "#a7f3d0");

    for (const poly of CONTINENTS) {
      ctx.beginPath();
      poly.forEach(([lon, lat], i) => {
        const x = ((lon + 180) / 360) * w;
        const y = ((90 - lat) / 180) * h;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.closePath();
      // Shallow turquoise coastal shelf glow
      ctx.strokeStyle = "rgba(125,211,252,0.45)";
      ctx.lineWidth = Math.max(4, w * 0.007);
      ctx.lineJoin = "round";
      ctx.stroke();
      ctx.fillStyle = lg;
      ctx.fill();
      ctx.strokeStyle = "rgba(255,255,255,0.22)";
      ctx.lineWidth = Math.max(1.5, w * 0.0018);
      ctx.stroke();
    }
    // Polar ice caps with soft edge
    ctx.fillStyle = "rgba(241,248,255,0.88)";
    ctx.fillRect(0, 0, w, h * 0.052);
    ctx.fillRect(0, h * 0.932, w, h * 0.068);
  }

  let _earthTexCache = null;
  function getEarthTexture() {
    if (_earthTexCache) return _earthTexCache;
    const c = document.createElement("canvas");
    c.width = 2048; c.height = 1024;
    const ctx = c.getContext("2d");
    drawWorldContinents(ctx, 2048, 1024, { ocean: "#1560b0", oceanMid: "#1e7ed0", land: "#38c17a", grid: true });
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    _earthTexCache = tex;
    return tex;
  }

  let _mapTexCache = null;
  function getFlatMapTexture() {
    if (_mapTexCache) return _mapTexCache;
    const c = document.createElement("canvas");
    c.width = 1536; c.height = 800;
    const ctx = c.getContext("2d");
    drawWorldContinents(ctx, 1536, 800, { ocean: "#0d294d", oceanMid: "#123866", oceanPole: "#091d38", land: "#2fa374", grid: true });
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    _mapTexCache = tex;
    return tex;
  }

  // Procedural Studio Environment Reflection Map (gives metallic/glossy PBR reflections without external HDRIs!)
  let _studioEnvCache = null;
  function getStudioEnvMap(renderer) {
    if (_studioEnvCache) return _studioEnvCache;
    const pmrem = new THREE.PMREMGenerator(renderer);
    const envScene = new THREE.Scene();
    envScene.background = new THREE.Color(0x162238);
    const panelSpecs = [
      [0, 12, 0, 18, 18, 0xffffff, 1.8],
      [12, 5, 8, 10, 10, 0xfff3d6, 2.2],
      [-12, 4, -8, 12, 10, 0x7dd3fc, 1.6],
      [0, -10, 0, 16, 16, 0x334155, 0.8],
    ];
    for (const [x, y, z, w, h, col, intensity] of panelSpecs) {
      const m = new THREE.Mesh(
        new THREE.PlaneGeometry(w, h),
        new THREE.MeshBasicMaterial({ color: new THREE.Color(col).multiplyScalar(intensity), side: THREE.DoubleSide })
      );
      m.position.set(x, y, z);
      m.lookAt(0, 0, 0);
      envScene.add(m);
    }
    _studioEnvCache = pmrem.fromScene(envScene, 0.04).texture;
    pmrem.dispose();
    return _studioEnvCache;
  }

  function latLonToVec3(lat, lon, radius) {
    const phi = (90 - lat) * DEG;
    const theta = (lon + 180) * DEG;
    return new THREE.Vector3(
      -radius * Math.sin(phi) * Math.cos(theta),
      radius * Math.cos(phi),
      radius * Math.sin(phi) * Math.sin(theta)
    );
  }

  class DioramaStage {
    constructor(width = 1080, height = 1920, opts = {}) {
      this.W = width;
      this.H = height;
      this.swMode = !!(opts && opts.swMode);
      this.shadowSize = (opts && opts.shadowSize) || (this.swMode ? 512 : 2048);

      this.bgCanvas = document.createElement("canvas");
      this.bgCanvas.width = width; this.bgCanvas.height = height;
      this.bgCtx = this.bgCanvas.getContext("2d", { willReadFrequently: true });

      this.renderer = new THREE.WebGLRenderer({ alpha: true, antialias: !this.swMode, preserveDrawingBuffer: true });
      this.renderer.setSize(width, height, false);
      this.renderer.setPixelRatio(1);
      this.renderer.shadowMap.enabled = true;
      this.renderer.shadowMap.type = this.swMode ? THREE.BasicShadowMap : THREE.PCFSoftShadowMap;
      this.renderer.outputColorSpace = THREE.SRGBColorSpace;
      this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
      this.renderer.toneMappingExposure = 1.08;

      this.hudCanvas = document.createElement("canvas");
      this.hudCanvas.width = width; this.hudCanvas.height = height;
      this.hudCtx = this.hudCanvas.getContext("2d", { willReadFrequently: true });

      this.outCanvas = document.createElement("canvas");
      this.outCanvas.width = width; this.outCanvas.height = height;
      this.outCtx = this.outCanvas.getContext("2d", { willReadFrequently: true });

      this.resetScene();
    }

    resetScene() {
      if (this.scene) {
        this.scene.traverse((o) => {
          if (o.geometry) o.geometry.dispose();
        });
      }
      this.scene = new THREE.Scene();
      // Studio PBR reflections on every glossy/metallic 3D object (skipped in CPU SwiftShader mode for ~10x speedup)
      this.scene.environment = this.swMode ? null : getStudioEnvMap(this.renderer);
      // Portrait 9:16 needs wider vertical FOV (52 deg) so globes, maps & aircraft fit cleanly with breathing room
      this.camera = new THREE.PerspectiveCamera(52, this.W / this.H, 0.1, 300);
      this.camera.position.set(0, 2.4, 9.2);
      this.camera.lookAt(0, 1.2, 0);

      this.hudCallbacks = [];
      this.callouts = [];
      this._placedBounds = [];
      this.currentEnvType = null;
      this.currentEnvOpts = {};
      this.envGroup = null;
      this.hasFloor = true;
      this.floorY = 0.0;
      this._envAnimFns = [];
      this._layoutFinalized = false;
      this.bgSpec = { top: "#0b1326", mid: "#17294a", bot: "#2a3f66", stars: false, sunGlow: null };

      // Studio-grade 3-point lighting + crisp soft shadows
      this.hemiLight = new THREE.HemisphereLight(0xf0f9ff, 0x3b4863, this.swMode ? 1.45 : 1.25);
      this.scene.add(this.hemiLight);

      this.keyLight = new THREE.DirectionalLight(0xfff7e6, this.swMode ? 2.65 : 2.45);
      this.keyLight.position.set(6, 12, 8);
      this.keyLight.castShadow = true;
      this.keyLight.shadow.mapSize.set(this.shadowSize, this.shadowSize);
      this.keyLight.shadow.camera.near = 0.5;
      this.keyLight.shadow.camera.far = 42;
      const d = 7.2;
      this.keyLight.shadow.camera.left = -d;
      this.keyLight.shadow.camera.right = d;
      this.keyLight.shadow.camera.top = d;
      this.keyLight.shadow.camera.bottom = -d;
      this.keyLight.shadow.bias = -0.0002;
      this.keyLight.shadow.normalBias = 0.016;
      this.scene.add(this.keyLight);

      this.rimLight = new THREE.DirectionalLight(0x7dd3fc, 1.05);
      this.rimLight.position.set(-6, 6, -6);
      this.scene.add(this.rimLight);

      this.fillLight = new THREE.DirectionalLight(0xfde68a, 0.50);
      this.fillLight.position.set(-4, 3, 7);
      this.scene.add(this.fillLight);
      this._animatedChars = [];
    }

    setSky(topHex, midHex, botHex, opts = {}) {
      this.bgSpec = {
        top: topHex || "#0b1326",
        mid: midHex || "#182c4e",
        bot: botHex || "#334e78",
        stars: !!opts.stars,
        sunGlow: opts.sunGlow || null,
      };
    }

    mat(color, opts = {}) {
      const isTrans = opts.opacity !== undefined && opts.opacity < 1;
      if (this.swMode) {
        return new THREE.MeshStandardMaterial({
          color: new THREE.Color(color),
          roughness: opts.roughness !== undefined ? opts.roughness : 0.38,
          metalness: opts.metalness !== undefined ? opts.metalness : 0.08,
          transparent: isTrans,
          opacity: opts.opacity !== undefined ? opts.opacity : 1,
          depthWrite: isTrans ? (opts.depthWrite !== undefined ? opts.depthWrite : false) : true,
          side: opts.side || THREE.FrontSide,
          flatShading: !!opts.flat,
        });
      }
      const MatCls = THREE.MeshPhysicalMaterial || THREE.MeshStandardMaterial;
      return new MatCls({
        color: new THREE.Color(color),
        roughness: opts.roughness !== undefined ? opts.roughness : 0.38,
        metalness: opts.metalness !== undefined ? opts.metalness : 0.08,
        clearcoat: opts.clearcoat !== undefined ? opts.clearcoat : 0.28,
        clearcoatRoughness: opts.clearcoatRoughness !== undefined ? opts.clearcoatRoughness : 0.24,
        envMapIntensity: opts.envMapIntensity !== undefined ? opts.envMapIntensity : 1.18,
        transparent: isTrans,
        opacity: opts.opacity !== undefined ? opts.opacity : 1,
        depthWrite: isTrans ? (opts.depthWrite !== undefined ? opts.depthWrite : false) : true,
        side: opts.side || THREE.FrontSide,
        flatShading: !!opts.flat,
      });
    }

    glowMat(color, intensity = 1.4, opacity = 1.0) {
      const c = new THREE.Color(color);
      return new THREE.MeshStandardMaterial({
        color: c,
        emissive: c,
        emissiveIntensity: intensity,
        roughness: 0.22,
        transparent: opacity < 1.0,
        opacity,
        depthWrite: opacity >= 1.0,
      });
    }

    metalMat(color = "#cbd5e1", opts = {}) {
      return this.mat(color, Object.assign({ metalness: 0.80, roughness: 0.18, clearcoat: 0.55, envMapIntensity: 1.50 }, opts));
    }

    glassMat(color = "#bae6fd", opacity = 0.44) {
      return this.mat(color, {
        roughness: 0.06,
        metalness: 0.12,
        clearcoat: 1.0,
        clearcoatRoughness: 0.04,
        envMapIntensity: 1.85,
        opacity: Math.max(0.36, opacity),
        depthWrite: false,
      });
    }

    snapToFloor(obj) {
      if (obj) {
        obj.userData = Object.assign(obj.userData || {}, { isStageActor: true, groundSnap: true, allowFloat: false });
      }
      return obj;
    }

    allowFloat(obj) {
      if (obj) {
        obj.userData = Object.assign(obj.userData || {}, { isStageActor: true, allowFloat: true, groundSnap: false });
      }
      return obj;
    }

    // Studio Display Pedestal / Cutaway Deck for custom 3D topic models (prevents naked disembodied props!)
    addPedestal(opts = {}) {
      const r = opts.radius || 1.15;
      const h = opts.height || 0.22;
      const col = opts.color || "#38bdf8";
      const grp = new THREE.Group();
      const base = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.96, r * 1.06, h, 36), this.metalMat("#1e293b", { roughness: 0.30 }));
      base.position.y = h * 0.5;
      base.receiveShadow = true;
      base.castShadow = true;
      const topPlate = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.88, r * 0.92, 0.04, 36), this.metalMat("#334155"));
      topPlate.position.y = h + 0.02;
      topPlate.receiveShadow = true;
      const glowRing = new THREE.Mesh(new THREE.TorusGeometry(r * 0.94, 0.026, 12, 48), this.glowMat(col, 1.45));
      glowRing.rotation.x = Math.PI / 2;
      glowRing.position.y = h + 0.01;
      grp.add(base, topPlate, glowRing);
      grp.position.set(opts.x || 0, opts.y || 0, opts.z || 0);
      grp.userData = { isStageActor: true, kind: "pedestal", isPedestal: true, groundSnap: true };
      this.scene.add(grp);
      return grp;
    }

    roundedBox(w, h, d, radius = 0.08, color = "#e2e8f0", opts = {}) {
      const r = Math.min(radius, w * 0.45, h * 0.45, d * 0.45);
      const shape = new THREE.Shape();
      const hw = w / 2 - r, hh = h / 2 - r;
      shape.moveTo(-hw, -hh - r);
      shape.lineTo(hw, -hh - r);
      shape.absarc(hw, -hh, r, -Math.PI / 2, 0, false);
      shape.lineTo(hw + r, hh);
      shape.absarc(hw, hh, r, 0, Math.PI / 2, false);
      shape.lineTo(-hw, hh + r);
      shape.absarc(-hw, hh, r, Math.PI / 2, Math.PI, false);
      shape.lineTo(-hw - r, -hh);
      shape.absarc(-hw, -hh, r, Math.PI, Math.PI * 1.5, false);

      const geom = new THREE.ExtrudeGeometry(shape, {
        depth: Math.max(0.001, d - 2 * r),
        bevelEnabled: true,
        bevelSegments: 3,
        steps: 1,
        bevelSize: r,
        bevelThickness: r,
      });
      geom.center();
      const mesh = new THREE.Mesh(geom, opts.material || this.mat(color, opts));
      mesh.castShadow = opts.shadow !== false;
      mesh.receiveShadow = opts.receiveShadow !== false;
      // Subtle architectural crease edges (high-craft stylized 3D look inspired by reference Shorts!)
      if (opts.edges !== false && THREE.EdgesGeometry && Math.max(w, h, d) >= 0.38 && (opts.opacity === undefined || opts.opacity >= 0.95)) {
        if (!this._creaseMat) {
          this._creaseMat = new THREE.LineBasicMaterial({ color: 0x0f172a, transparent: true, opacity: 0.13 });
        }
        const edgeLines = new THREE.LineSegments(new THREE.EdgesGeometry(geom, 36), this._creaseMat);
        edgeLines.userData = { isCreaseEdge: true };
        mesh.add(edgeLines);
      }
      return mesh;
    }

    addClouds(count = 5, yBase = 5.2, spread = 14, t = 0) {
      const grp = new THREE.Group();
      const cMat = this.mat("#f8fafc", { roughness: 0.85 });
      for (let i = 0; i < count; i++) {
        const cl = new THREE.Group();
        const puffs = [
          [0, 0, 0, 0.75], [-0.6, -0.12, 0.1, 0.55], [0.62, -0.1, -0.05, 0.58],
          [-0.25, 0.22, -0.1, 0.5], [0.3, 0.18, 0.12, 0.48],
        ];
        for (const [px, py, pz, pr] of puffs) {
          const s = new THREE.Mesh(new THREE.SphereGeometry(pr, 20, 16), cMat);
          s.position.set(px, py, pz);
          cl.add(s);
        }
        const bx = ((i * 3.7 - spread * 0.5 + t * 0.28) % spread + spread) % spread - spread * 0.5;
        cl.position.set(bx, yBase + (i % 3) * 0.65, -5.5 - (i % 2) * 2.5);
        cl.scale.setScalar(0.85 + (i % 3) * 0.22);
        grp.add(cl);
      }
      this.scene.add(grp);
      return grp;
    }

    addTrees(positions = []) {
      // Stylized Roblox bushy layered trees (like modern Roblox simulator/adventure worlds!)
      const grp = new THREE.Group();
      const trunkM = this.mat("#6b442a", { roughness: 0.8 });
      const leaf1 = this.mat("#228b4d", { roughness: 0.58 });
      const leaf2 = this.mat("#34b364", { roughness: 0.55 });
      const leaf3 = this.mat("#4ade80", { roughness: 0.55 });
      for (const [x, z, sc = 1] of positions) {
        const tr = new THREE.Group();
        const trunk = this.roundedBox(0.24, 0.95, 0.24, 0.04, "#6b442a", { roughness: 0.8 });
        trunk.position.y = 0.47;
        tr.add(trunk);
        const puffs = [
          [0, 1.25, 0, 0.62, leaf1],
          [-0.36, 1.05, 0.16, 0.44, leaf2],
          [0.36, 1.08, -0.14, 0.46, leaf2],
          [0.08, 1.62, 0.05, 0.42, leaf3],
        ];
        for (const [px, py, pz, pr, lm] of puffs) {
          const b = new THREE.Mesh(new THREE.DodecahedronGeometry(pr, 1), lm);
          b.position.set(px, py, pz);
          b.castShadow = true;
          tr.add(b);
        }
        tr.position.set(x, 0, z);
        tr.scale.setScalar(sc);
        grp.add(tr);
      }
      this.scene.add(grp);
      return grp;
    }

    // Rich pre-dressed environments so scenes are NEVER barren!
    setEnv(type = "science_lab", opts = {}) {
      const t = opts.t || 0;
      // Cleanly remove previous environment group & env-only decorations when switching (e.g. indoor asset auto-coherence)
      if (this.envGroup) {
        this.scene.remove(this.envGroup);
        this.envGroup = null;
      }
      const staleEnvObjs = this.scene.children.filter((c) => c.userData && c.userData.isEnv);
      for (const so of staleEnvObjs) this.scene.remove(so);
      if (this._envAnimFns && this._envAnimFns.length && this._animatedChars) {
        this._animatedChars = this._animatedChars.filter((fn) => !this._envAnimFns.includes(fn));
      }
      this._envAnimFns = [];
      this.scene.fog = null;
      this.hemiLight.intensity = 1.25;
      this.keyLight.intensity = 2.35;

      if (type === "aircraft_cabin") type = "cabin_interior";
      if (type === "engineering_site") type = "valley_bridge";
      const env = new THREE.Group();
      env.userData.isEnv = true;
      this.currentEnvType = type;
      this.currentEnvOpts = opts;
      this.hasFloor = !["deep_space", "globe_space"].includes(type);
      this.floorY = 0.0;

      if (type === "airport") {
        this.floorY = 0.068;
        this.setSky(
          opts.dusk ? "#2c316b" : "#2563eb",
          opts.dusk ? "#815487" : "#60a5fa",
          opts.dusk ? "#fbbf77" : "#dbeafe",
          { sunGlow: { x: 0.78, y: 0.24, r: 300, color: opts.dusk ? "rgba(255,190,105,0.48)" : "rgba(255,244,180,0.45)" } }
        );
        // Outfield vibrant cartoon grass + subtle horizon fog
        this.scene.fog = new THREE.FogExp2(opts.dusk ? 0x5c4266 : 0x7fb5ee, 0.014);
        const grass = new THREE.Mesh(new THREE.PlaneGeometry(90, 90), this.mat(opts.dusk ? "#2f6b47" : "#34a853", { roughness: 0.85 }));
        grass.rotation.x = -Math.PI / 2;
        grass.receiveShadow = true;
        env.add(grass);

        // Asphalt Runway + Zebra Threshold Piano Keys
        const rwy = new THREE.Mesh(new THREE.BoxGeometry(7.2, 0.06, 56), this.mat("#232730", { roughness: 0.72 }));
        rwy.position.set(0, 0.03, -4);
        rwy.receiveShadow = true;
        env.add(rwy);
        const pianoM = this.mat("#f8fafc", { roughness: 0.5 });
        for (const px of [-2.4, -1.6, -0.8, 0.8, 1.6, 2.4]) {
          const key = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.075, 2.1), pianoM);
          key.position.set(px, 0.036, 5.2);
          env.add(key);
        }

        // White centerline dashes + threshold markings + amber/green edge lights
        const dashMat = this.mat("#f1f5f9");
        const edgeGlow = this.glowMat("#fbbf24", 1.8);
        for (let z = -24; z <= 14; z += 3.2) {
          const dash = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.075, 1.5), dashMat);
          dash.position.set(0, 0.035, z);
          env.add(dash);
          for (const sx of [-3.4, 3.4]) {
            const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.08, 12, 10), edgeGlow);
            bulb.position.set(sx, 0.11, z);
            env.add(bulb);
          }
        }

        // Background Airport Terminal Building with glowing glass curtain wall
        const term = this.roundedBox(9.5, 2.2, 2.8, 0.12, "#334155");
        term.position.set(-4.2, 1.1, -13.5);
        env.add(term);
        const roof = this.roundedBox(10.2, 0.24, 3.4, 0.08, "#cbd5e1");
        roof.position.set(-4.2, 2.28, -13.5);
        env.add(roof);
        const glassMat = this.glowMat("#7dd3fc", 0.75, 0.9);
        for (let wx = -8.0; wx <= -0.6; wx += 1.05) {
          const win = new THREE.Mesh(new THREE.BoxGeometry(0.75, 1.15, 0.08), glassMat);
          win.position.set(wx, 1.15, -12.08);
          env.add(win);
        }

        // Tall ATC Control Tower + Spinning Radar Dish
        const towerShaft = new THREE.Mesh(new THREE.CylinderGeometry(0.48, 0.62, 4.6, 18), this.mat("#cbd5e1"));
        towerShaft.position.set(3.8, 2.3, -13.0);
        const cab = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.72, 0.95, 18), this.glowMat("#38bdf8", 0.85));
        cab.position.set(3.8, 4.9, -13.0);
        const cabRoof = new THREE.Mesh(new THREE.CylinderGeometry(1.08, 1.02, 0.18, 18), this.mat("#1e293b"));
        cabRoof.position.set(3.8, 5.48, -13.0);
        const radar = this.roundedBox(0.95, 0.26, 0.12, 0.04, "#f59e0b");
        radar.position.set(3.8, 5.82, -13.0);
        const spinFn = (timeS) => { radar.rotation.y = timeS * 2.2; };
        this._envAnimFns.push(spinFn);
        this._animatedChars.push(spinFn);
        env.add(towerShaft, cab, cabRoof, radar);

        // Distant hills & pine trees
        for (const [hx, hz, hr] of [[-10, -20, 4.5], [0, -23, 5.8], [10, -21, 4.8]]) {
          const hill = new THREE.Mesh(new THREE.SphereGeometry(hr, 24, 16), this.mat(opts.dusk ? "#1f352e" : "#275b42", { roughness: 0.9 }));
          hill.scale.set(1.6, 0.55, 0.8);
          hill.position.set(hx, -0.4, hz);
          env.add(hill);
        }
        const trG = this.addTrees([[-6.2, -8.5, 0.95], [-7.4, -5.0, 1.1], [5.8, -9.2, 1.0], [6.8, -5.5, 0.9], [5.4, -11.5, 1.15]]);
        trG.userData.isEnv = true;
        const clG = this.addClouds(5, 6.2, 18, t);
        clG.userData.isEnv = true;
      } else if (type === "cabin_interior") {
        // Authentic Modern Commercial Aircraft Passenger Cabin (Boeing Sky Interior blue cove LED + carpeted aisle + emergency floor strip + curved fuselage walls & overhead bins!)
        this.floorY = 0.0;
        this.setSky("#0c1836", "#162d5e", "#1e3a73", {
          stars: false,
          sunGlow: { x: 0.5, y: 0.22, r: 520, color: "rgba(56,189,248,0.28)" },
        });
        this.scene.fog = new THREE.FogExp2(0x102042, 0.018);

        // Navy aviation cabin carpet floor + central aisle + glowing emergency evacuation floor path strips
        const carpet = new THREE.Mesh(new THREE.BoxGeometry(11.5, 0.10, 26), this.mat("#172544", { roughness: 0.88 }));
        carpet.position.set(0, -0.05, -3);
        carpet.receiveShadow = true;
        env.add(carpet);
        const aisle = new THREE.Mesh(new THREE.BoxGeometry(1.75, 0.105, 26), this.mat("#1e3158", { roughness: 0.82 }));
        aisle.position.set(0, -0.048, -3);
        aisle.receiveShadow = true;
        env.add(aisle);
        const pathGlow = this.glowMat("#38bdf8", 1.35);
        for (const px of [-0.88, 0.88]) {
          const strip = new THREE.Mesh(new THREE.BoxGeometry(0.055, 0.11, 24), pathGlow);
          strip.position.set(px, -0.045, -3);
          env.add(strip);
        }

        // Curved cabin fuselage sidewalls, ribs, distant oval windows, and overhead stowage bins
        const wallMat = this.mat("#dbe4f0", { roughness: 0.45 });
        const binMat = this.mat("#eef2f8", { roughness: 0.36 });
        const coveGlow = this.glowMat("#38bdf8", 1.45);
        const warmWin = this.glowMat("#93c5fd", 0.95);
        for (const s of [-1, 1]) {
          const sideWall = this.roundedBox(0.32, 3.8, 24, 0.08, "#dbe4f0", { material: wallMat });
          sideWall.position.set(s * 3.85, 1.85, -3.5);
          sideWall.rotation.z = s * 0.10;
          env.add(sideWall);

          // Overhead luggage bin running along upper cabin
          const bin = this.roundedBox(1.15, 0.72, 23, 0.16, "#eef2f8", { material: binMat });
          bin.position.set(s * 3.05, 3.48, -3.5);
          bin.rotation.z = s * 0.22;
          const binLatch = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.07, 22.5), this.mat("#64748b", { metalness: 0.5 }));
          binLatch.position.set(s * 2.52, 3.24, -3.5);
          const ledStrip = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.06, 23), coveGlow);
          ledStrip.position.set(s * 2.45, 3.82, -3.5);
          env.add(bin, binLatch, ledStrip);

          // Subtle background cabin windows & fuselage ribs along sidewalls
          for (let wz = -11; wz <= 1.5; wz += 2.2) {
            const wOval = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.08, 20), warmWin);
            wOval.rotation.z = Math.PI / 2;
            wOval.scale.set(1, 1, 0.72);
            wOval.position.set(s * 3.64, 1.65, wz);
            env.add(wOval);
          }
        }

        // Aft cabin bulkhead with glowing Exit sign in background depth (open upper framing so tall background lights/Sun never clip against a flat ceiling slab!)
        const bulkhead = this.roundedBox(8.2, 4.3, 0.35, 0.08, "#cbd5e1", { roughness: 0.55 });
        bulkhead.position.set(0, 2.05, -11.8);
        const exitSign = this.roundedBox(0.96, 0.30, 0.08, 0.04, "#10b981", { material: this.glowMat("#10b981", 1.5) });
        exitSign.position.set(0, 3.22, -11.55);
        env.add(bulkhead, exitSign);

        // Background passenger seat rows at z = -4.6 & z = -7.4 for authentic cabin depth (never interferes with z ~ 0 hero!)
        const bgSeatM = this.mat("#1e3a8a", { roughness: 0.68 });
        const bgHeadM = this.mat("#f1f5f9", { roughness: 0.45 });
        for (const rz of [-4.8, -7.6]) {
          for (const rx of [-2.25, -1.35, 1.35, 2.25]) {
            const sb = this.roundedBox(0.78, 1.25, 0.22, 0.07, "#1e3a8a", { material: bgSeatM });
            sb.position.set(rx, 0.92, rz);
            const sh = this.roundedBox(0.56, 0.26, 0.24, 0.05, "#f1f5f9", { material: bgHeadM });
            sh.position.set(rx, 1.42, rz);
            const sc = this.roundedBox(0.78, 0.20, 0.65, 0.06, "#1e3a8a", { material: bgSeatM });
            sc.position.set(rx, 0.42, rz + 0.24);
            env.add(sb, sh, sc);
          }
        }
      } else if (type === "control_room") {
        // Modern ATC Tower / Flight Operations Control Center Interior
        this.floorY = 0.0;
        this.setSky("#070e20", "#0f2147", "#1e3a6d", {
          stars: true,
          sunGlow: { x: 0.5, y: 0.32, r: 440, color: "rgba(34,211,238,0.22)" },
        });
        this.scene.fog = new THREE.FogExp2(0x0b1733, 0.018);
        const floor = new THREE.Mesh(new THREE.BoxGeometry(16, 0.12, 22), this.mat("#0f172a", { roughness: 0.32, metalness: 0.35 }));
        floor.position.set(0, -0.06, -3);
        floor.receiveShadow = true;
        env.add(floor);
        for (const gx of [-2.8, 0, 2.8]) {
          const line = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.125, 20), this.glowMat("#0ea5e9", 1.1));
          line.position.set(gx, -0.058, -3);
          env.add(line);
        }
        // Panoramic ATC window mullions overlooking runway lights
        for (let mx = -6; mx <= 6; mx += 3.0) {
          const mullion = this.roundedBox(0.18, 4.4, 0.22, 0.03, "#1e293b", { metalness: 0.6 });
          mullion.position.set(mx, 2.2, -9.2);
          mullion.rotation.x = 0.12;
          env.add(mullion);
        }
        const sill = this.roundedBox(14, 0.9, 0.8, 0.08, "#1e293b");
        sill.position.set(0, 0.45, -8.8);
        env.add(sill);
      } else if (type === "valley_bridge") {
        // High-Craft Outdoor Engineering Viaduct & Green Valley (inspired by SLJ900 bridge-builder reference Short!)
        this.floorY = 0.0;
        this.setSky("#1d4ed8", "#60a5fa", "#e0f2fe", {
          stars: false,
          sunGlow: { x: 0.76, y: 0.20, r: 360, color: "rgba(255,246,190,0.48)" },
        });
        this.scene.fog = new THREE.FogExp2(0x8ec5fc, 0.013);

        // Deep river canyon floor + lush terraced valley hills
        const valleyFloor = new THREE.Mesh(new THREE.PlaneGeometry(90, 90), this.mat("#2e8b57", { roughness: 0.86 }));
        valleyFloor.rotation.x = -Math.PI / 2;
        valleyFloor.position.y = -2.6;
        env.add(valleyFloor);
        const river = new THREE.Mesh(new THREE.PlaneGeometry(14, 90), this.mat("#0284c7", { roughness: 0.16, metalness: 0.25, clearcoat: 0.9 }));
        river.rotation.x = -Math.PI / 2;
        river.position.set(0, -2.54, -6);
        env.add(river);
        for (const [hx, hz, hr] of [[-11, -15, 6.2], [11, -16, 6.8], [-8, -6, 4.4], [9, -5, 4.6]]) {
          const hill = new THREE.Mesh(new THREE.SphereGeometry(hr, 28, 18), this.mat("#34a853", { roughness: 0.85 }));
          hill.scale.set(1.5, 0.65, 1.1);
          hill.position.set(hx, -2.6, hz);
          env.add(hill);
        }

        // Reinforced concrete viaduct bridge deck at y = 0.0 + massive concrete T-piers below!
        const concreteM = this.mat("#cbd5e1", { roughness: 0.62 });
        const darkDeckM = this.mat("#334155", { roughness: 0.68 });
        const deck = this.roundedBox(16.0, 0.34, 3.6, 0.05, "#334155", { material: darkDeckM });
        deck.position.set(0, -0.17, 0);
        deck.receiveShadow = true;
        env.add(deck);
        for (const bz of [-1.72, 1.72]) {
          const barrier = this.roundedBox(16.0, 0.22, 0.14, 0.03, "#e2e8f0", { material: concreteM });
          barrier.position.set(0, 0.08, bz);
          env.add(barrier);
        }
        for (const px of [-5.2, 0, 5.2]) {
          const pierCap = this.roundedBox(1.45, 0.42, 3.2, 0.06, "#94a3b8");
          pierCap.position.set(px, -0.52, 0);
          const pierCol = this.roundedBox(0.88, 2.2, 1.6, 0.08, "#cbd5e1", { material: concreteM });
          pierCol.position.set(px, -1.75, 0);
          env.add(pierCap, pierCol);
        }
        const trG = this.addTrees([[-7.2, -9.5, 1.1], [7.4, -10.2, 1.15], [-5.8, -12.0, 0.95], [6.0, -12.5, 1.0]]);
        trG.position.y = -2.55;
        trG.userData.isEnv = true;
        const clG = this.addClouds(5, 5.8, 18, t);
        clG.userData.isEnv = true;
      } else if (type === "underwater") {
        // Deep Ocean / Abyssal Sea Environment (sunlight caustics above, seabed ridges, rocks & rising micro-bubbles)
        this.floorY = 0.05;
        this.setSky("#064e78", "#062c4c", "#031326", {
          stars: false,
          sunGlow: { x: 0.5, y: 0.10, r: 540, color: "rgba(56,189,248,0.34)" },
        });
        this.scene.fog = new THREE.FogExp2(0x052542, 0.024);
        const sbGeo = new THREE.PlaneGeometry(36, 28, 36, 24);
        const sbPos = sbGeo.attributes.position;
        for (let i = 0; i < sbPos.count; i++) {
          const vx = sbPos.getX(i), vy = sbPos.getY(i);
          sbPos.setZ(i, Math.sin(vx * 0.45) * 0.16 + Math.cos(vy * 0.55) * 0.12 - 0.12);
        }
        sbGeo.computeVertexNormals();
        const seabed = new THREE.Mesh(sbGeo, this.mat("#0f2942", { roughness: 0.92 }));
        seabed.rotation.x = -Math.PI / 2;
        seabed.receiveShadow = true;
        env.add(seabed);
        for (const [rx, rz, rs] of [[-4.2, -5.5, 1.3], [4.5, -6.2, 1.5], [-2.4, -9.0, 1.9], [2.8, -10.5, 2.1]]) {
          const rock = new THREE.Mesh(new THREE.DodecahedronGeometry(rs, 1), this.mat("#163554", { roughness: 0.88 }));
          rock.scale.set(1.2, 0.7, 1.0);
          rock.position.set(rx, rs * 0.28, rz);
          env.add(rock);
        }
        const bGeo = new THREE.BufferGeometry();
        const bPts = [];
        for (let i = 0; i < 90; i++) {
          bPts.push(((i * 7.3) % 14) - 7, ((i * 3.1) % 8) + 0.3, -((i * 5.7) % 14) + 2);
        }
        bGeo.setAttribute("position", new THREE.Float32BufferAttribute(bPts, 3));
        const bubbles = new THREE.Points(bGeo, new THREE.PointsMaterial({ color: 0xbae6fd, size: 0.11, transparent: true, opacity: 0.55 }));
        const bubFn = (timeS) => { bubbles.position.y = (timeS * 0.28) % 1.8; };
        this._envAnimFns.push(bubFn);
        this._animatedChars.push(bubFn);
        env.add(bubbles);
      } else if (type === "deep_space" || type === "globe_space") {
        this.hasFloor = false;
        this.floorY = -999;
        this.setSky("#0b1128", "#16244d", "#243466", {
          stars: true,
          sunGlow: opts.sunGlow || { x: 0.22, y: 0.24, r: 380, color: "rgba(125,211,252,0.24)" },
        });
        this.hemiLight.intensity = 0.85;
        this.keyLight.intensity = 2.4;
        // 3D floating star particles for parallax depth
        const starGeo = new THREE.BufferGeometry();
        const pts = [];
        for (let i = 0; i < 160; i++) {
          const s1 = Math.sin(i * 12.9898) * 43758.5453;
          const s2 = Math.sin(i * 78.233) * 24634.6345;
          const s3 = Math.sin(i * 39.425) * 13579.2468;
          const rx = (s1 - Math.floor(s1) - 0.5) * 42;
          const ry = (s2 - Math.floor(s2) - 0.35) * 48;
          const rz = -8 - (s3 - Math.floor(s3)) * 28;
          pts.push(rx, ry, rz);
        }
        starGeo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
        const stars3d = new THREE.Points(starGeo, new THREE.PointsMaterial({ color: 0xffffff, size: 0.14 }));
        env.add(stars3d);
      } else if (type === "ocean_coast") {
        this.floorY = 0.08;
        this.setSky("#2d4a6e", "#6987a8", "#e8cba8", {
          sunGlow: { x: 0.5, y: 0.46, r: 320, color: "rgba(255,214,155,0.35)" },
        });
        // Animated ocean wave mesh
        const wGeo = new THREE.PlaneGeometry(32, 26, 48, 32);
        const pos = wGeo.attributes.position;
        for (let i = 0; i < pos.count; i++) {
          const vx = pos.getX(i), vy = pos.getY(i);
          pos.setZ(i, Math.sin(vx * 0.9 + t * 2.2) * 0.14 + Math.cos(vy * 0.7 + t * 1.7) * 0.10);
        }
        wGeo.computeVertexNormals();
        const water = new THREE.Mesh(wGeo, this.mat("#16649e", { roughness: 0.25, metalness: 0.15, opacity: 0.92 }));
        water.rotation.x = -Math.PI / 2;
        water.position.set(1.5, 0.0, -3);
        env.add(water);

        // Sloped sandy/rocky shore on left
        const shore = this.roundedBox(6.5, 3.2, 18, 0.35, "#8b7355", { roughness: 0.88 });
        shore.position.set(-5.0, 0.3, -2);
        shore.rotation.z = -0.38;
        env.add(shore);
        const trG = this.addTrees([[-4.4, -5.5, 1.0], [-5.2, -3.2, 1.15]]);
        trG.userData.isEnv = true;
      } else {
        // Default: High-End Holographic Science Studio Stage (reflective grid floor + rotating segmented rings + floating ambient motes)
        this.floorY = 0.11;
        this.setSky("#0d1a36", "#172d59", "#24437d", {
          stars: false,
          sunGlow: { x: 0.5, y: 0.40, r: 480, color: "rgba(56,189,248,0.32)" },
        });
        this.scene.fog = new THREE.FogExp2(0x162b54, 0.022);

        // Procedural radial grid texture on reflective studio floor
        const fc = document.createElement("canvas");
        fc.width = 512; fc.height = 512;
        const fctx = fc.getContext("2d");
        const fg = fctx.createRadialGradient(256, 256, 20, 256, 256, 256);
        fg.addColorStop(0, "#1e3561");
        fg.addColorStop(0.65, "#152545");
        fg.addColorStop(1, "#0e1a33");
        fctx.fillStyle = fg;
        fctx.fillRect(0, 0, 512, 512);
        fctx.strokeStyle = "rgba(125,211,252,0.16)";
        fctx.lineWidth = 2;
        for (let r = 48; r <= 240; r += 48) {
          fctx.beginPath(); fctx.arc(256, 256, r, 0, Math.PI * 2); fctx.stroke();
        }
        for (let a = 0; a < 12; a++) {
          const rad = (a / 12) * Math.PI * 2;
          fctx.beginPath(); fctx.moveTo(256, 256); fctx.lineTo(256 + Math.cos(rad) * 256, 256 + Math.sin(rad) * 256); fctx.stroke();
        }
        const fTex = new THREE.CanvasTexture(fc);
        fTex.colorSpace = THREE.SRGBColorSpace;
        const floor = new THREE.Mesh(
          new THREE.CylinderGeometry(14, 14, 0.16, 48),
          new THREE.MeshStandardMaterial({ map: fTex, roughness: 0.36, metalness: 0.22 })
        );
        floor.position.y = -0.08;
        floor.receiveShadow = true;
        env.add(floor);

        // Elevated beveled studio plinth + animated glowing tech ring
        const plinth = new THREE.Mesh(new THREE.CylinderGeometry(2.45, 2.65, 0.14, 48), this.mat("#1e293b", { roughness: 0.30, metalness: 0.45 }));
        plinth.position.y = 0.04;
        plinth.receiveShadow = true;
        const ring1 = new THREE.Mesh(new THREE.TorusGeometry(2.48, 0.032, 12, 64), this.glowMat("#38bdf8", 1.35));
        ring1.rotation.x = Math.PI / 2;
        ring1.position.y = 0.11;
        const ringSeg = new THREE.Group();
        for (let k = 0; k < 4; k++) {
          const arc = new THREE.Mesh(new THREE.TorusGeometry(3.65, 0.025, 10, 28, Math.PI * 0.32), this.glowMat("#facc15", 0.95));
          arc.rotation.x = Math.PI / 2;
          arc.rotation.z = k * (Math.PI / 2);
          arc.position.y = 0.04;
          ringSeg.add(arc);
        }
        env.add(plinth, ring1, ringSeg);
        const ringFn = (timeS) => { ringSeg.rotation.y = timeS * 0.35; };
        this._envAnimFns.push(ringFn);
        this._animatedChars.push(ringFn);
      }

      this.envGroup = env;
      this.scene.add(env);
      return env;
    }

    // 3D Earth Globe with Continents + Atmosphere Fresnel Shell
    addGlobe(opts = {}) {
      const r = opts.radius || 1.65;
      const grp = new THREE.Group();
      const sphere = new THREE.Mesh(
        new THREE.SphereGeometry(r, 56, 40),
        new THREE.MeshStandardMaterial({ map: getEarthTexture(), roughness: 0.58, metalness: 0.05 })
      );
      sphere.castShadow = true;
      grp.add(sphere);

      // Floating stylized 3D cloud puffs orbiting the globe
      const cloudRing = new THREE.Group();
      const cloudM = this.mat("#ffffff", { roughness: 0.9, opacity: 0.88 });
      for (let i = 0; i < 8; i++) {
        const ang = (i / 8) * Math.PI * 2;
        const lat = ((i % 3) - 1) * 0.55;
        const cr = r * 1.045;
        const puff = new THREE.Mesh(new THREE.SphereGeometry(r * 0.12, 12, 10), cloudM);
        puff.scale.set(1.6, 0.55, 1.1);
        puff.position.set(
          Math.cos(lat) * Math.cos(ang) * cr,
          Math.sin(lat) * cr,
          Math.cos(lat) * Math.sin(ang) * cr
        );
        puff.lookAt(0, 0, 0);
        cloudRing.add(puff);
      }
      grp.add(cloudRing);
      this._animatedChars.push((timeS) => { cloudRing.rotation.y = timeS * 0.16; });

      // Soft blue atmosphere halo
      const atmo = new THREE.Mesh(
        new THREE.SphereGeometry(r * 1.08, 40, 28),
        new THREE.MeshStandardMaterial({
          color: 0x60a5fa,
          emissive: 0x38bdf8,
          emissiveIntensity: 0.65,
          transparent: true,
          opacity: 0.22,
          side: THREE.BackSide,
        })
      );
      grp.add(atmo);

      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 1.4, opts.z || 0);
      if (opts.rotY !== undefined) sphere.rotation.y = opts.rotY;
      if (opts.tiltDeg !== undefined) grp.rotation.z = -opts.tiltDeg * DEG;
      grp.userData = { radius: r, sphere, cloudRing };
      this.scene.add(grp);
      return grp;
    }

    // Rich 3D Plasma Sun with layered glowing corona & textured solar surface
    addSun(opts = {}) {
      const r = opts.radius || 1.15;
      const grp = new THREE.Group();
      const sc = document.createElement("canvas");
      sc.width = 512; sc.height = 256;
      const sctx = sc.getContext("2d");
      const sg = sctx.createLinearGradient(0, 0, 512, 256);
      sg.addColorStop(0, "#fef08a");
      sg.addColorStop(0.5, "#facc15");
      sg.addColorStop(1, "#f97316");
      sctx.fillStyle = sg;
      sctx.fillRect(0, 0, 512, 256);
      for (let i = 0; i < 90; i++) {
        const sx = ((Math.sin(i * 19.7) * 43758.5) % 1 + 1) % 1 * 512;
        const sy = ((Math.sin(i * 41.3) * 19341.2) % 1 + 1) % 1 * 256;
        const sr = 10 + (i % 5) * 8;
        sctx.fillStyle = i % 2 === 0 ? "rgba(255,255,255,0.22)" : "rgba(234,88,12,0.28)";
        sctx.beginPath(); sctx.arc(sx, sy, sr, 0, Math.PI * 2); sctx.fill();
      }
      const sunTex = new THREE.CanvasTexture(sc);
      sunTex.colorSpace = THREE.SRGBColorSpace;
      const core = new THREE.Mesh(
        new THREE.SphereGeometry(r, 36, 28),
        new THREE.MeshStandardMaterial({ map: sunTex, emissive: 0xf59e0b, emissiveIntensity: 0.72, roughness: 0.35 })
      );
      const corona1 = new THREE.Mesh(new THREE.SphereGeometry(r * 1.16, 28, 22), this.glowMat("#fde047", 1.1, 0.24));
      const corona2 = new THREE.Mesh(new THREE.SphereGeometry(r * 1.36, 24, 18), this.glowMat("#fb923c", 0.8, 0.14));
      // Subtle glowing solar flare rings
      const flare1 = new THREE.Mesh(new THREE.TorusGeometry(r * 1.04, r * 0.04, 10, 32, Math.PI * 0.65), this.glowMat("#fef08a", 1.5, 0.65));
      flare1.rotation.set(0.4, 0.6, 0.8);
      grp.add(core, corona1, corona2, flare1);
      this._animatedChars.push((timeS) => {
        core.rotation.y = timeS * 0.28;
        flare1.rotation.z = timeS * 0.55;
        const s = 1.0 + Math.sin(timeS * 3.0) * 0.04;
        corona1.scale.setScalar(s);
        corona2.scale.setScalar(1.0 + Math.cos(timeS * 2.4) * 0.05);
      });
      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 1.75, opts.z || 0);
      grp.userData = { isStageActor: true, kind: "celestial", groundSnap: false };
      this.scene.add(grp);
      return grp;
    }

    // Vibrant 6-band 3D Rainbow Arch
    addRainbowArc(opts = {}) {
      const r = opts.radius || 1.85;
      const grp = new THREE.Group();
      const colors = ["#ef4444", "#f97316", "#facc15", "#22c55e", "#38bdf8", "#8b5cf6"];
      colors.forEach((col, i) => {
        const bandR = r - i * 0.13;
        const torus = new THREE.Mesh(
          new THREE.TorusGeometry(bandR, 0.065, 12, 48, Math.PI),
          this.glowMat(col, 0.85)
        );
        grp.add(torus);
      });
      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 0.75, opts.z || 0);
      grp.userData = { isDecor: true };
      this.scene.add(grp);
      return grp;
    }

    // Studio-Grade 3D ATC Radar Console (live rotating green sweep + aircraft blips + oval holding tracks)
    addRadarScreen(opts = {}) {
      const grp = new THREE.Group();
      const stand = this.roundedBox(1.5, 0.25, 1.1, 0.05, "#1e293b", { metalness: 0.5, roughness: 0.3 });
      stand.position.y = 0.12;
      const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.24, 0.85, 16), this.mat("#334155", { metalness: 0.6 }));
      neck.position.y = 0.65;
      const bezel = this.roundedBox(2.9, 2.35, 0.18, 0.08, "#0f172a", { metalness: 0.55, roughness: 0.25 });
      bezel.position.y = 1.85;

      const rc = document.createElement("canvas");
      rc.width = 512; rc.height = 410;
      const rctx = rc.getContext("2d");
      const rTex = new THREE.CanvasTexture(rc);
      rTex.colorSpace = THREE.SRGBColorSpace;
      const screen = new THREE.Mesh(
        new THREE.PlaneGeometry(2.62, 2.08),
        new THREE.MeshBasicMaterial({ map: rTex })
      );
      screen.position.set(0, 1.85, 0.10);
      grp.add(stand, neck, bezel, screen);

      const drawRadar = (timeS) => {
        const w = 512, h = 410, cx = 256, cy = 205, rad = 175;
        rctx.fillStyle = "#041418";
        rctx.fillRect(0, 0, w, h);
        // Range rings
        rctx.strokeStyle = "rgba(34,197,94,0.28)";
        rctx.lineWidth = 2;
        for (const f of [0.33, 0.66, 1.0]) {
          rctx.beginPath(); rctx.arc(cx, cy, rad * f, 0, Math.PI * 2); rctx.stroke();
        }
        // Holding oval track
        rctx.strokeStyle = "rgba(250,204,21,0.75)";
        rctx.setLineDash([8, 6]);
        rctx.lineWidth = 3;
        rctx.beginPath(); rctx.ellipse(cx + 30, cy - 10, 78, 42, -0.25, 0, Math.PI * 2); rctx.stroke();
        rctx.setLineDash([]);
        // Rotating sweep beam
        const ang = (timeS * 1.9) % (Math.PI * 2);
        rctx.strokeStyle = "#4ade80";
        rctx.lineWidth = 4;
        rctx.beginPath(); rctx.moveTo(cx, cy); rctx.lineTo(cx + Math.cos(ang) * rad, cy + Math.sin(ang) * rad); rctx.stroke();
        // Animated aircraft blips
        for (const [bAng, br, lbl] of [[ang - 0.6, 85, "FLT-104"], [ang - 2.1, 130, "FLT-208"], [ang + 1.4, 58, "ATC-01"]]) {
          const bx = cx + Math.cos(bAng) * br, by = cy + Math.sin(bAng) * br;
          rctx.fillStyle = "#facc15";
          rctx.beginPath(); rctx.arc(bx, by, 6, 0, Math.PI * 2); rctx.fill();
          rctx.fillStyle = "#86efac";
          rctx.font = "700 14px monospace";
          rctx.fillText(lbl, bx + 10, by + 4);
        }
        rTex.needsUpdate = true;
      };
      drawRadar(0);
      this._animatedChars.push(drawRadar);

      grp.position.set(opts.x || 0, opts.y || 0, opts.z || 0);
      grp.scale.setScalar(opts.scale || 1.0);
      grp.userData = { isStageActor: true, kind: "prop", groundSnap: true };
      this.scene.add(grp);
      return grp;
    }

    // Legacy tag helper (actual de-collision & floor-snapping now uses exact 3D THREE.Box3 in finalizeLayout!)
    _resolveOverlap(obj, radius, kind = "prop") {
      if (obj) {
        obj.userData = Object.assign(obj.userData || {}, { isStageActor: true, kind });
      }
    }

    // Studio-Grade 3D Storm Cloud with Animated Flashing Lightning Bolt + Rain Streaks
    addStormCloud(opts = {}) {
      const grp = new THREE.Group();
      const darkC = this.mat("#334155", { roughness: 0.85 });
      const midC = this.mat("#475569", { roughness: 0.82 });
      const puffs = [[0,0,0,0.85],[-0.75,-0.1,0.1,0.65],[0.78,-0.08,-0.08,0.68],[-0.35,0.32,-0.1,0.60],[0.38,0.28,0.12,0.58]];
      for (const [px, py, pz, pr] of puffs) {
        const s = new THREE.Mesh(new THREE.SphereGeometry(pr, 20, 16), py > 0 ? midC : darkC);
        s.position.set(px, py, pz);
        s.castShadow = true;
        grp.add(s);
      }
      // Jagged 3D lightning bolt under storm cloud
      const boltG = new THREE.Group();
      const boltM = this.glowMat("#fde047", 2.0);
      const b1 = this.roundedBox(0.16, 0.72, 0.10, 0.02, "#fde047", { material: boltM });
      b1.position.set(-0.08, -0.78, 0.15); b1.rotation.z = -0.38;
      const b2 = this.roundedBox(0.14, 0.78, 0.10, 0.02, "#fde047", { material: boltM });
      b2.position.set(0.08, -1.28, 0.15); b2.rotation.z = 0.34;
      boltG.add(b1, b2);
      grp.add(boltG);
      const initY = Math.max(2.75, opts.y !== undefined ? opts.y : 2.95);
      grp.position.set(opts.x || 0, initY, opts.z || 0);
      grp.scale.setScalar(opts.scale || 1.10);
      grp.userData = { isStageActor: true, kind: "cloud", groundSnap: false, baseY: initY };
      this._animatedChars.push((timeS) => {
        const flash = Math.sin(timeS * 11.0) > 0.45;
        boltG.visible = flash;
        grp.position.y = (grp.userData.baseY || initY) + Math.sin(timeS * 1.8) * 0.08;
      });
      this.scene.add(grp);
      return grp;
    }

    // Studio-Grade 3D Cutaway Turbofan Engine Mounted Under Swept Aircraft Wing Section (never floating disembodied!)
    addCutawayEngine(opts = {}) {
      const grp = new THREE.Group();
      const shell = new THREE.Mesh(
        new THREE.CylinderGeometry(0.92, 0.78, 2.3, 28, 1, true, 0, Math.PI * 1.45),
        this.mat("#1e3a8a", { metalness: 0.55, roughness: 0.28, side: THREE.DoubleSide })
      );
      shell.rotation.z = Math.PI / 2;
      const lip = new THREE.Mesh(new THREE.TorusGeometry(0.92, 0.075, 12, 32), this.mat("#cbd5e1", { metalness: 0.8, roughness: 0.2 }));
      lip.rotation.y = Math.PI / 2;
      lip.position.x = -1.15;
      const core = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.32, 2.1, 20), this.mat("#475569", { metalness: 0.7, roughness: 0.3 }));
      core.rotation.z = Math.PI / 2;
      const combustor = new THREE.Mesh(new THREE.CylinderGeometry(0.52, 0.48, 0.65, 20), this.glowMat("#f97316", 1.7));
      combustor.rotation.z = Math.PI / 2;
      combustor.position.x = 0.25;
      const nozzle = new THREE.Mesh(new THREE.CylinderGeometry(0.58, 0.46, 0.45, 22), this.mat("#334155", { metalness: 0.75, roughness: 0.25 }));
      nozzle.rotation.z = Math.PI / 2;
      nozzle.position.x = 1.25;

      // Aerodynamic Engine Pylon + Thick Airfoil Swept Wing Cutaway Section so engine is realistically wing-mounted!
      const pylon = this.roundedBox(1.45, 0.66, 0.26, 0.07, "#cbd5e1", { metalness: 0.38, roughness: 0.30 });
      pylon.position.set(0.05, 1.02, 0);
      pylon.rotation.z = -0.08;
      const wingSec = this.roundedBox(2.55, 0.26, 2.95, 0.09, "#f1f5f9", { roughness: 0.28, metalness: 0.22 });
      wingSec.position.set(0.20, 1.42, -0.10);
      wingSec.rotation.y = 0.16;
      wingSec.rotation.x = 0.06;
      const wingStripe = this.roundedBox(2.48, 0.27, 0.28, 0.04, "#1e3a8a", { roughness: 0.35 });
      wingStripe.position.set(0.20, 1.425, 0.95);
      wingStripe.rotation.y = 0.16;
      wingStripe.rotation.x = 0.06;
      const slat = this.roundedBox(0.32, 0.20, 2.96, 0.06, "#94a3b8", { metalness: 0.70, roughness: 0.18 });
      slat.position.set(-0.98, 1.38, -0.10);
      slat.rotation.y = 0.16;
      const winglet = this.roundedBox(0.12, 0.62, 0.55, 0.04, "#ef4444", { roughness: 0.34 });
      winglet.position.set(0.05, 1.72, 1.32);
      winglet.rotation.x = -0.18;
      const navLight = new THREE.Mesh(new THREE.SphereGeometry(0.09, 12, 10), this.glowMat("#22c55e", 1.9));
      navLight.position.set(-0.95, 1.42, 1.35);

      const fanG = new THREE.Group();
      fanG.position.x = -0.95;
      const spinner = new THREE.Mesh(new THREE.ConeGeometry(0.24, 0.45, 16), this.mat("#ef4444", { roughness: 0.3 }));
      spinner.rotation.z = Math.PI / 2;
      spinner.position.x = -0.18;
      fanG.add(spinner);
      const bladeM = this.mat("#e2e8f0", { metalness: 0.75, roughness: 0.22 });
      for (let i = 0; i < 12; i++) {
        const a = (i / 12) * Math.PI * 2;
        const bl = this.roundedBox(0.05, 0.72, 0.16, 0.015, "#e2e8f0", { material: bladeM });
        bl.position.set(0, Math.cos(a) * 0.44, Math.sin(a) * 0.44);
        bl.rotation.x = a;
        bl.rotation.y = 0.35;
        fanG.add(bl);
      }
      grp.add(shell, lip, core, combustor, nozzle, pylon, wingSec, wingStripe, slat, winglet, navLight, fanG);
      this._animatedChars.push((timeS) => {
        fanG.rotation.x = timeS * 8.5;
      });
      grp.position.set(opts.x || 0, Math.max(1.25, opts.y !== undefined ? opts.y : 1.45), opts.z || 0);
      grp.rotation.y = (opts.rotY !== undefined ? opts.rotY : 0.42);
      grp.scale.setScalar(opts.scale || 1.0);
      grp.userData = { isStageActor: true, kind: "prop", groundSnap: false };
      this.scene.add(grp);
      return grp;
    }

    // Floating Holographic 3D Key-Number Data Card (e.g. "8 MENIT", "42°", "900 KM/JAM")
    addDataCard3D(opts = {}) {
      const grp = new THREE.Group();
      const col = opts.color || "#38bdf8";
      const frame = this.roundedBox(2.85, 1.55, 0.12, 0.08, "#0f172a", { metalness: 0.5, roughness: 0.25 });
      const border = this.roundedBox(2.94, 1.64, 0.08, 0.09, col, { material: this.glowMat(col, 0.9, 0.55) });
      const dc = document.createElement("canvas");
      dc.width = 512; dc.height = 280;
      const dctx = dc.getContext("2d");
      dctx.fillStyle = "#0b1326";
      dctx.fillRect(0, 0, 512, 280);
      dctx.strokeStyle = col;
      dctx.lineWidth = 8;
      dctx.strokeRect(12, 12, 488, 256);

      // Auto-fit font size so value & label NEVER clip outside card padding (safe width = 440px)!
      const valTxt = String(opts.value || "100%").trim().toUpperCase().slice(0, 22);
      let valFs = 82;
      while (valFs > 32) {
        dctx.font = `900 ${valFs}px Inter, Segoe UI, Arial, sans-serif`;
        if (dctx.measureText(valTxt).width <= 436) break;
        valFs -= 4;
      }
      dctx.fillStyle = col;
      dctx.textAlign = "center";
      dctx.textBaseline = "middle";
      dctx.fillText(valTxt, 256, 114, 436);

      const lblTxt = String(opts.label || "DATA FAKTA").trim().toUpperCase().slice(0, 28);
      let lblFs = 32;
      while (lblFs > 18) {
        dctx.font = `700 ${lblFs}px Inter, Segoe UI, Arial, sans-serif`;
        if (dctx.measureText(lblTxt).width <= 440) break;
        lblFs -= 2;
      }
      dctx.fillStyle = "#e2e8f0";
      dctx.fillText(lblTxt, 256, 202, 440);

      const dTex = new THREE.CanvasTexture(dc);
      dTex.colorSpace = THREE.SRGBColorSpace;
      const face = new THREE.Mesh(new THREE.PlaneGeometry(2.72, 1.42), new THREE.MeshBasicMaterial({ map: dTex }));
      face.position.z = 0.07;
      grp.add(border, frame, face);
      const initY = opts.y !== undefined ? opts.y : 1.75;
      grp.position.set(opts.x || 0, initY, opts.z || 0);
      grp.scale.setScalar(opts.scale || 1.0);
      grp.userData = { isStageActor: true, kind: "prop", isDataCard: true, groundSnap: false, baseY: initY };
      this._animatedChars.push((timeS) => {
        grp.position.y = (grp.userData.baseY !== undefined ? grp.userData.baseY : initY) + Math.sin(timeS * 2.4) * 0.07;
        grp.rotation.y = (opts.rotY || 0) + Math.sin(timeS * 1.4) * 0.08;
      });
      this.scene.add(grp);
      return grp;
    }

    // Studio-Grade 3D Boeing/Airbus Twin-Oval Aircraft Cabin Window Section (curved fuselage wall, twin stadium oval openings, internal pleated roller shades, wing/cloud/fire view, overhead LED cove — ZERO protruding top block!)
    addCabinWindow(opts = {}) {
      // Auto-coherence: indoor aircraft cabin wall must render inside aircraft cabin, NEVER outdoors on runway asphalt!
      if (this.currentEnvType === "airport") {
        this.setEnv("cabin_interior", this.currentEnvOpts || {});
      }

      const grp = new THREE.Group();
      const W_WALL = 2.64, H_WALL = 2.48;
      const winCenters = [-0.62, 0.62];
      const WIN_Y = 1.36;

      // Diorama cutaway floor plinth base so wall section sits on its own cabin floor deck (never awkwardly bisecting aisle lines!)
      const plinth = this.roundedBox(W_WALL + 0.24, 0.10, 0.85, 0.03, "#1e293b", { metalness: 0.45, roughness: 0.35 });
      plinth.position.set(0, 0.05, 0.12);
      grp.add(plinth);

      const makeStadiumPath = (cx, cy, hw, hh) => {
        const p = new THREE.Path();
        const r = Math.min(hw, hh * 0.72);
        const seg = Math.max(0.02, hh - r);
        p.moveTo(cx + r, cy - seg);
        p.lineTo(cx + r, cy + seg);
        p.absarc(cx, cy + seg, r, 0, Math.PI, false);
        p.lineTo(cx - r, cy - seg);
        p.absarc(cx, cy - seg, r, Math.PI, Math.PI * 2, false);
        return p;
      };

      // 1. Front sculpted cabin wall with TWO large authentic Boeing/Airbus rounded-oval stadium cutouts
      const wallShape = new THREE.Shape();
      const hw = W_WALL / 2, rCorner = 0.08;
      wallShape.moveTo(-hw + rCorner, 0.08);
      wallShape.lineTo(hw - rCorner, 0.08);
      wallShape.absarc(hw - rCorner, 0.08 + rCorner, rCorner, -Math.PI / 2, 0, false);
      wallShape.lineTo(hw, H_WALL - rCorner);
      wallShape.absarc(hw - rCorner, H_WALL - rCorner, rCorner, 0, Math.PI / 2, false);
      wallShape.lineTo(-hw + rCorner, H_WALL);
      wallShape.absarc(-hw + rCorner, H_WALL - rCorner, rCorner, Math.PI / 2, Math.PI, false);
      wallShape.lineTo(-hw, 0.08 + rCorner);
      wallShape.absarc(-hw + rCorner, 0.08 + rCorner, rCorner, Math.PI, Math.PI * 1.5, false);

      for (const wx of winCenters) {
        wallShape.holes.push(makeStadiumPath(wx, WIN_Y, 0.39, 0.54));
      }

      const wallGeom = new THREE.ExtrudeGeometry(wallShape, {
        depth: 0.11,
        bevelEnabled: true,
        bevelSegments: 3,
        steps: 1,
        bevelSize: 0.022,
        bevelThickness: 0.022,
      });
      const frontWall = new THREE.Mesh(wallGeom, this.mat("#e6ecf5", { roughness: 0.36, metalness: 0.06 }));
      frontWall.position.z = 0.02;
      frontWall.castShadow = true;
      frontWall.receiveShadow = true;
      grp.add(frontWall);

      // 2. Sculpted oval inner bezel rings + dark rubber seal + tiny pressure bleed hole on each window
      const bezelMat = this.mat("#f8fafc", { roughness: 0.28 });
      const sealMat = this.mat("#1e293b", { roughness: 0.5 });
      for (const wx of winCenters) {
        const bShape = new THREE.Shape();
        const rO = 0.43, segO = 0.58 - rO;
        bShape.moveTo(wx + rO, WIN_Y - segO);
        bShape.lineTo(wx + rO, WIN_Y + segO);
        bShape.absarc(wx, WIN_Y + segO, rO, 0, Math.PI, false);
        bShape.lineTo(wx - rO, WIN_Y - segO);
        bShape.absarc(wx, WIN_Y - segO, rO, Math.PI, Math.PI * 2, false);
        bShape.holes.push(makeStadiumPath(wx, WIN_Y, 0.375, 0.525));
        const bMesh = new THREE.Mesh(
          new THREE.ExtrudeGeometry(bShape, { depth: 0.06, bevelEnabled: true, bevelSegments: 2, bevelSize: 0.012, bevelThickness: 0.012 }),
          bezelMat
        );
        bMesh.position.z = 0.095;

        const sShape = new THREE.Shape();
        const rS = 0.382, segS = 0.532 - rS;
        sShape.moveTo(wx + rS, WIN_Y - segS);
        sShape.lineTo(wx + rS, WIN_Y + segS);
        sShape.absarc(wx, WIN_Y + segS, rS, 0, Math.PI, false);
        sShape.lineTo(wx - rS, WIN_Y - segS);
        sShape.absarc(wx, WIN_Y - segS, rS, Math.PI, Math.PI * 2, false);
        sShape.holes.push(makeStadiumPath(wx, WIN_Y, 0.355, 0.505));
        const sMesh = new THREE.Mesh(new THREE.ExtrudeGeometry(sShape, { depth: 0.04, bevelEnabled: false }), sealMat);
        sMesh.position.z = 0.05;

        const bleed = new THREE.Mesh(new THREE.RingGeometry(0.009, 0.018, 12), this.mat("#cbd5e1"));
        bleed.position.set(wx, WIN_Y - 0.43, 0.075);
        grp.add(bMesh, sMesh, bleed);
      }

      // 3. Lower cabin dado panel + upper curved Overhead PSU/Bin Trim + Blue Sky LED Cove + Seatbelt Indicator Lights
      const dado = this.roundedBox(W_WALL + 0.02, 0.56, 0.08, 0.03, "#94a3b8", { roughness: 0.46 });
      dado.position.set(0, 0.36, 0.12);
      const trimLine = new THREE.Mesh(new THREE.BoxGeometry(W_WALL + 0.03, 0.04, 0.10), this.mat("#475569", { metalness: 0.55 }));
      trimLine.position.set(0, 0.65, 0.125);
      const upperCove = this.roundedBox(W_WALL + 0.08, 0.34, 0.36, 0.09, "#cbd5e1", { roughness: 0.34 });
      upperCove.position.set(0, H_WALL - 0.12, 0.17);
      const ledBar = new THREE.Mesh(new THREE.BoxGeometry(W_WALL - 0.06, 0.055, 0.08), this.glowMat("#38bdf8", 1.85));
      ledBar.position.set(0, H_WALL - 0.28, 0.21);
      for (const wx of winCenters) {
        const psu = this.roundedBox(0.42, 0.05, 0.14, 0.015, "#1e293b");
        psu.position.set(wx, H_WALL - 0.29, 0.24);
        const readingDot = new THREE.Mesh(new THREE.SphereGeometry(0.028, 10, 8), this.glowMat("#fef08a", 1.8));
        readingDot.position.set(wx - 0.08, H_WALL - 0.31, 0.25);
        const signDot = new THREE.Mesh(new THREE.SphereGeometry(0.026, 10, 8), this.glowMat("#f97316", 1.7));
        signDot.position.set(wx + 0.08, H_WALL - 0.31, 0.25);
        grp.add(psu, readingDot, signDot);
      }
      grp.add(dado, trimLine, upperCove, ledBar);

      // 4. High-res outside view canvas behind the twin oval windows (sky, clouds, swept aircraft wing + engine, or emergency fire!)
      const oc = document.createElement("canvas");
      oc.width = 512; oc.height = 384;
      const octx = oc.getContext("2d");
      const og = octx.createLinearGradient(0, 0, 0, 384);
      og.addColorStop(0, opts.outsideFire ? "#111827" : "#1d4ed8");
      og.addColorStop(0.58, opts.outsideFire ? "#9a3412" : "#3b82f6");
      og.addColorStop(1, opts.outsideFire ? "#f97316" : "#dbeafe");
      octx.fillStyle = og;
      octx.fillRect(0, 0, 512, 384);

      if (!opts.outsideFire) {
        octx.fillStyle = "rgba(255,255,255,0.92)";
        for (const [cx, cy, cr] of [[105, 118, 36], [148, 108, 44], [192, 122, 30], [355, 104, 34], [398, 96, 40]]) {
          octx.beginPath(); octx.arc(cx, cy, cr, 0, Math.PI * 2); octx.fill();
        }
      }
      // Swept metallic airliner wing + red winglet visible outside window
      octx.fillStyle = "#e2e8f0";
      octx.beginPath();
      octx.moveTo(16, 286); octx.lineTo(474, 212); octx.lineTo(494, 256); octx.lineTo(16, 338);
      octx.closePath(); octx.fill();
      octx.fillStyle = "#ef4444";
      octx.beginPath();
      octx.moveTo(468, 214); octx.lineTo(490, 166); octx.lineTo(498, 254);
      octx.closePath(); octx.fill();

      if (opts.outsideFire) {
        const fg = octx.createRadialGradient(265, 225, 16, 265, 225, 150);
        fg.addColorStop(0, "#fef08a"); fg.addColorStop(0.45, "#f97316"); fg.addColorStop(0.78, "rgba(239,68,68,0.85)"); fg.addColorStop(1, "rgba(239,68,68,0)");
        octx.fillStyle = fg;
        octx.fillRect(70, 70, 380, 290);
      }
      const oTex = new THREE.CanvasTexture(oc);
      oTex.colorSpace = THREE.SRGBColorSpace;
      const outsidePane = new THREE.Mesh(new THREE.PlaneGeometry(2.42, 1.48), new THREE.MeshBasicMaterial({ map: oTex }));
      outsidePane.position.set(0, WIN_Y, -0.04);
      const backCover = new THREE.Mesh(new THREE.BoxGeometry(W_WALL - 0.04, H_WALL - 0.12, 0.03), this.mat("#64748b", { roughness: 0.6 }));
      backCover.position.set(0, H_WALL / 2, -0.07);
      const glassReflect = new THREE.Mesh(
        new THREE.PlaneGeometry(2.36, 1.38),
        this.mat("#bae6fd", { roughness: 0.08, metalness: 0.25, opacity: 0.15 })
      );
      glassReflect.position.set(0, WIN_Y, 0.045);
      grp.add(outsidePane, backCover, glassReflect);

      // 5. Internal Pleated Roller Shades (anchored inside wall cavity at yTop = WIN_Y + 0.56 — ZERO mesh ever protrudes above wall!)
      const pCanvas = document.createElement("canvas");
      pCanvas.width = 128; pCanvas.height = 256;
      const pctx = pCanvas.getContext("2d");
      pctx.fillStyle = "#cbd5e1";
      pctx.fillRect(0, 0, 128, 256);
      for (let py = 0; py < 256; py += 16) {
        pctx.fillStyle = "rgba(71,85,105,0.25)";
        pctx.fillRect(0, py, 128, 4);
      }
      const pleatTex = new THREE.CanvasTexture(pCanvas);
      pleatTex.colorSpace = THREE.SRGBColorSpace;
      const shadeMat = new THREE.MeshStandardMaterial({ map: pleatTex, roughness: 0.42 });

      const shades = [];
      const yTop = WIN_Y + 0.56;
      const fullH = 1.12;
      for (const wx of winCenters) {
        const panel = new THREE.Mesh(new THREE.BoxGeometry(0.84, fullH, 0.022), shadeMat);
        const handle = this.roundedBox(0.30, 0.048, 0.048, 0.015, "#475569", { metalness: 0.5 });
        panel.position.set(wx, WIN_Y, 0.01);
        handle.position.set(wx, WIN_Y - fullH / 2 + 0.02, 0.032);
        grp.add(panel, handle);
        shades.push({ panel, handle, wx });
      }

      const updateShades = (timeS) => {
        const defaultOpen = opts.outsideFire ? 0.96 : 0.88;
        const targetOpen = opts.shadeOpen !== undefined ? Math.max(0, Math.min(1, opts.shadeOpen)) : defaultOpen;
        const openU = opts.outsideFire
          ? 0.94
          : Math.max(0.06, Math.min(0.95, targetOpen * (0.82 + 0.18 * (0.5 + 0.5 * Math.sin(timeS * 1.6)))));
        const curH = Math.max(0.08, fullH * (1 - 0.90 * openU));
        for (const sh of shades) {
          sh.panel.scale.y = curH / fullH;
          sh.panel.position.y = yTop - curH / 2;
          sh.handle.position.y = yTop - curH + 0.022;
        }
      };
      updateShades(0);
      this._animatedChars.push(updateShades);

      grp.position.set(opts.x || 0, 0, opts.z || 0);
      if (opts.rotY !== undefined) {
        grp.rotation.y = opts.rotY;
      } else {
        grp.rotation.y = (opts.x || 0) > 0.3 ? -0.18 : ((opts.x || 0) < -0.3 ? 0.18 : -0.10);
      }
      grp.scale.setScalar(opts.scale || 1.0);
      grp.userData = { isStageActor: true, kind: "prop", groundSnap: true };
      this.scene.add(grp);
      return grp;
    }

    // Studio-Grade 3D 2-Row Aircraft Cabin Seat Pair (Front + Aft Seat on Cabin Tracks, Seatback Folding Tray Table +Latch, Upright Backrest & Clear Exit Legroom Gap!)
    addCabinSeat(opts = {}) {
      // Auto-coherence: passenger cabin seats belong inside aircraft cabin interior, NEVER outdoors on asphalt!
      if (this.currentEnvType === "airport") {
        this.setEnv("cabin_interior", this.currentEnvOpts || {});
      }
      const grp = new THREE.Group();
      const inner = new THREE.Group();
      // Face 3/4 SIDE-FRONT toward camera (-1.78 rad) so front & aft rows sit side-by-side without frontSeat occluding the seated passenger in aftSeat!
      inner.rotation.y = opts.rotY !== undefined ? opts.rotY : -1.78;
      grp.add(inner);
      const fabric = this.mat("#1d4ed8", { roughness: 0.62 });
      const trim = this.mat("#f1f5f9", { roughness: 0.34 });
      const metal = this.mat("#64748b", { metalness: 0.65, roughness: 0.26 });
      const darkM = this.mat("#1e293b", { roughness: 0.45 });

      // Floor mounting tracks & glowing green evacuation legroom arrow strip on deck
      const baseDeck = this.roundedBox(1.55, 0.07, 2.35, 0.025, "#1e293b", { material: darkM });
      baseDeck.position.set(0, 0.035, 0);
      inner.add(baseDeck);
      for (const tx of [-0.52, 0.52]) {
        const rail = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.085, 2.22), metal);
        rail.position.set(tx, 0.045, 0);
        inner.add(rail);
      }

      // Helper to build one detailed ergonomic airline seat facing -Z (front of plane is -Z, rear seat sits at +Z!)
      const buildSingleSeat = (zPos) => {
        const sg = new THREE.Group();
        sg.position.z = zPos;
        for (const lx of [-0.48, 0.48]) {
          const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.52, 12), metal);
          leg.position.set(lx, 0.30, 0);
          sg.add(leg);
        }
        const cushion = this.roundedBox(1.22, 0.22, 0.88, 0.07, "#1d4ed8", { material: fabric });
        cushion.position.set(0, 0.60, -0.04);
        sg.add(cushion);

        const backG = new THREE.Group();
        backG.position.set(0, 0.68, 0.32); // Hinged at rear of seat cushion!
        const backrest = this.roundedBox(1.18, 1.38, 0.20, 0.08, "#1d4ed8", { material: fabric });
        backrest.position.y = 0.68;
        const headrest = this.roundedBox(0.84, 0.34, 0.23, 0.06, "#f8fafc", { material: trim });
        headrest.position.y = 1.18;
        const seatbelt = this.roundedBox(1.22, 0.08, 0.22, 0.02, "#facc15");
        seatbelt.position.set(0, 0.08, -0.28);
        backG.add(backrest, headrest);
        sg.add(backG, seatbelt);

        for (const ax of [-0.66, 0.66]) {
          const arm = this.roundedBox(0.11, 0.10, 0.78, 0.035, "#334155");
          arm.position.set(ax, 0.94, -0.02);
          sg.add(arm);
        }
        return { sg, backG };
      };

      // Front seat (z = -0.56) carries the seatback Tray Table on its REAR face (+Z), facing the Aft passenger seat (z = +0.58)!
      const frontSeat = buildSingleSeat(-0.56);
      const aftSeat = buildSingleSeat(0.58);
      inner.add(frontSeat.sg, aftSeat.sg);

      // Seatback Tray Table mounted accurately on the BACK (+Z) of frontSeat.backG!
      const trayRecess = this.roundedBox(0.94, 0.60, 0.03, 0.03, "#0f172a");
      trayRecess.position.set(0, 0.66, 0.105);
      const latch = this.roundedBox(0.18, 0.06, 0.05, 0.015, "#22c55e", { material: this.glowMat("#22c55e", 1.2) });
      latch.position.set(0, 0.99, 0.115);
      frontSeat.backG.add(trayRecess, latch);

      const trayPivot = new THREE.Group();
      trayPivot.position.set(0, 0.38, 0.115); // Bottom hinge on back of front seat!
      const tray = this.roundedBox(0.90, 0.56, 0.045, 0.03, "#f1f5f9", { material: trim });
      tray.position.set(0, 0.28, 0.015); // When rotation.x == 0, folded flat & stowed UP against seatback! When rotation.x == +Math.PI/2, folded DOWN horizontal!
      trayPivot.add(tray);
      frontSeat.backG.add(trayPivot);

      const wantUpright = opts.upright !== false;
      const wantTrayClosed = opts.trayClosed !== undefined ? !!opts.trayClosed : true;

      this._animatedChars.push((timeS) => {
        // Smooth demonstration transition (first 35% of cycle moves from reclined/open -> locked upright/stowed!)
        const settle = Math.min(1, 0.55 + 0.45 * (0.5 + 0.5 * Math.cos(timeS * 1.3)));
        // Positive rotation.x tilts backrest backward (+Z) into aft passenger's legroom; 0.04 is crisp upright!
        frontSeat.backG.rotation.x = wantUpright ? (0.04 + (1 - settle) * 0.28) : 0.36;
        aftSeat.backG.rotation.x = 0.05;
        // Tray rotation.x: 0.0 = cleanly stowed upright & latched against seatback; 1.48 = dropped horizontal blocking aisle!
        trayPivot.rotation.x = wantTrayClosed ? ((1 - settle) * 0.95) : 1.48;
      });

      grp.position.set(opts.x || 0, opts.y || 0, opts.z || 0);
      grp.scale.setScalar(opts.scale || 1.0);
      grp.userData = { isStageActor: true, kind: "prop", isCabinSeat: true, aftSeatObj: aftSeat.sg, innerGroup: inner, groundSnap: true };
      this.scene.add(grp);
      return grp;
    }

    // Studio-Grade 3D Human Ear & Eustachian Tube Cutaway Diorama (sculpted head side-block housing + pinna + ear canal + flexing eardrum + ossicles + spiral cochlea + Eustachian valve & airflow!)
    addEarCutaway(opts = {}) {
      const grp = new THREE.Group();
      const skinM = this.mat("#f2cfb6", { roughness: 0.42 });
      const tissueM = this.mat("#fda4af", { roughness: 0.48 });
      const boneM = this.mat("#fef3c7", { roughness: 0.50 });
      const frameM = this.metalMat("#1e293b", { roughness: 0.32 });

      // 1. Sculpted Architectural Head-Section Housing Block on Integrated Base (ZERO floating disembodied donuts!)
      const base = this.roundedBox(3.15, 0.16, 1.15, 0.05, "#1e293b", { material: frameM });
      base.position.set(0.05, 0.08, 0);
      const skullBlock = this.roundedBox(2.65, 1.95, 0.72, 0.16, "#fef3c7", { material: boneM });
      skullBlock.position.set(0.22, 1.14, -0.10);
      const tissueSlice = this.roundedBox(2.42, 1.72, 0.75, 0.12, "#fda4af", { material: tissueM });
      tissueSlice.position.set(0.24, 1.13, -0.06);
      const skinWall = this.roundedBox(0.28, 1.92, 0.78, 0.08, "#f2cfb6", { material: skinM });
      skinWall.position.set(-1.05, 1.14, -0.05);
      grp.add(base, skullBlock, tissueSlice, skinWall);

      // 2. Sculpted Outer Ear (Pinna) attached cleanly to the left skin wall!
      const pinnaG = new THREE.Group();
      pinnaG.position.set(-1.22, 1.30, 0.08);
      const helix = new THREE.Mesh(new THREE.TorusGeometry(0.46, 0.11, 16, 32, Math.PI * 1.42), skinM);
      helix.rotation.z = Math.PI * 0.32;
      const antiHelix = new THREE.Mesh(new THREE.TorusGeometry(0.27, 0.065, 12, 24, Math.PI * 1.25), this.mat("#eab696"));
      antiHelix.rotation.z = Math.PI * 0.36;
      antiHelix.position.set(0.04, -0.02, 0.04);
      const lobe = new THREE.Mesh(new THREE.SphereGeometry(0.16, 18, 14), skinM);
      lobe.scale.set(1.0, 1.25, 0.75);
      lobe.position.set(0.05, -0.44, 0);
      pinnaG.add(helix, antiHelix, lobe);
      grp.add(pinnaG);

      // 3. Recessed Cutaway Cavity + Ear Canal + Elastic Eardrum Membrane
      const canalBack = this.roundedBox(1.15, 0.42, 0.24, 0.08, "#1e293b");
      canalBack.position.set(-0.52, 1.30, 0.24);
      const canalGlass = new THREE.Mesh(new THREE.CylinderGeometry(0.19, 0.18, 1.08, 24, 1, true, 0, Math.PI), this.glassMat("#bae6fd", 0.42));
      canalGlass.rotation.z = Math.PI / 2;
      canalGlass.rotation.x = -Math.PI / 2;
      canalGlass.position.set(-0.52, 1.30, 0.32);

      const isStrained = !!opts.strained || !!opts.highPressure || !!opts.blocked;
      const drumCol = isStrained ? "#fb7185" : "#fde047";
      const drumRing = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.035, 14, 28), this.metalMat("#e2e8f0"));
      drumRing.rotation.y = Math.PI / 2;
      drumRing.position.set(0.04, 1.30, 0.30);
      const eardrum = new THREE.Mesh(
        new THREE.SphereGeometry(0.21, 24, 18, 0, Math.PI * 2, 0, Math.PI * 0.48),
        this.mat(drumCol, { roughness: 0.25, clearcoat: 0.8 })
      );
      eardrum.rotation.z = -Math.PI / 2;
      eardrum.scale.set(isStrained ? 0.85 : 0.28, 1, 1);
      eardrum.position.set(0.04, 1.30, 0.30);
      grp.add(canalBack, canalGlass, drumRing, eardrum);

      // 4. Middle-Ear Cavity + 3 Articulated Ossicles + Spiral Cochlea
      const midCavity = new THREE.Mesh(new THREE.SphereGeometry(0.46, 28, 22), this.mat("#0f172a", { roughness: 0.6 }));
      midCavity.scale.set(1.15, 0.95, 0.35);
      midCavity.position.set(0.55, 1.34, 0.22);
      const midGlass = new THREE.Mesh(new THREE.SphereGeometry(0.44, 24, 18, 0, Math.PI * 2, 0, Math.PI * 0.5), this.glassMat("#38bdf8", 0.38));
      midGlass.rotation.x = Math.PI / 2;
      midGlass.scale.set(1.1, 0.35, 0.92);
      midGlass.position.set(0.55, 1.34, 0.28);

      const ossicles = new THREE.Group();
      ossicles.position.set(0.24, 1.36, 0.32);
      const malleus = this.roundedBox(0.06, 0.28, 0.06, 0.02, "#f8fafc");
      malleus.rotation.z = -0.35;
      const incus = this.roundedBox(0.07, 0.24, 0.06, 0.02, "#e2e8f0");
      incus.position.set(0.14, 0.04, 0);
      incus.rotation.z = 0.42;
      const stapes = new THREE.Mesh(new THREE.TorusGeometry(0.07, 0.022, 10, 18), this.metalMat("#cbd5e1"));
      stapes.position.set(0.28, -0.04, 0);
      ossicles.add(malleus, incus, stapes);

      // Spiral Snail Cochlea on the right inside inner ear bone
      const cochleaG = new THREE.Group();
      cochleaG.position.set(1.06, 1.42, 0.30);
      for (let ci = 0; ci < 3; ci++) {
        const cr = 0.24 - ci * 0.065;
        const coil = new THREE.Mesh(new THREE.TorusGeometry(cr, 0.048 - ci * 0.008, 12, 26, Math.PI * 1.75), this.mat("#a78bfa", { clearcoat: 0.7 }));
        coil.rotation.z = ci * 1.2;
        coil.position.z = ci * 0.025;
        cochleaG.add(coil);
      }
      grp.add(midCavity, midGlass, ossicles, cochleaG);

      // 5. Eustachian Tube descending to Throat + Blockage OR Equalizing Airflow Particles
      const isBlocked = !!opts.blocked;
      const isEqualizing = !!opts.equalizing || (!isStrained && !isBlocked);
      const tubeCol = isBlocked ? "#fb7185" : (isEqualizing ? "#4ade80" : "#38bdf8");
      const eustachian = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.14, 0.96, 20), this.glassMat(tubeCol, 0.52));
      eustachian.position.set(0.80, 0.72, 0.30);
      eustachian.rotation.z = 0.44;
      const eustCore = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.07, 0.92, 16), this.glowMat(tubeCol, 1.4));
      eustCore.position.copy(eustachian.position);
      eustCore.rotation.z = 0.44;
      grp.add(eustachian, eustCore);

      const airDots = [];
      for (let ai = 0; ai < 5; ai++) {
        const dot = new THREE.Mesh(
          new THREE.SphereGeometry(isBlocked ? 0.09 : 0.055, 14, 12),
          this.glowMat(isBlocked ? "#ef4444" : (isStrained ? "#fb7185" : "#4ade80"), 2.0)
        );
        grp.add(dot);
        airDots.push(dot);
      }

      this._animatedChars.push((timeS) => {
        const pulse = Math.sin(timeS * 3.8);
        eardrum.scale.x = isStrained ? (0.82 + pulse * 0.18) : (0.26 + pulse * 0.06);
        eardrum.position.x = 0.04 + (isStrained ? (0.05 + pulse * 0.025) : pulse * 0.008);
        ossicles.rotation.z = pulse * (isStrained ? 0.08 : 0.04);
        airDots.forEach((d, idx) => {
          const u = ((timeS * 0.55 + idx * 0.2) % 1.0);
          if (isBlocked) {
            // Clogged plug throbbing inside Eustachian tube
            d.position.set(0.76 + (idx - 2) * 0.04, 0.74 + (idx - 2) * 0.05, 0.33);
            d.scale.setScalar(0.95 + Math.sin(timeS * 6.5 + idx) * 0.16);
          } else if (isStrained) {
            // High cabin air pressure waves pushing inward through ear canal onto eardrum!
            d.position.set(-1.02 + u * 0.96, 1.30 + Math.sin(u * 6 + idx) * 0.04, 0.34);
          } else {
            // Fresh air rising up Eustachian tube to equalize middle-ear pressure!
            d.position.set(1.02 - u * 0.44, 0.34 + u * 0.94, 0.34);
          }
        });
      });

      grp.position.set(opts.x || 0, opts.y || 0, opts.z || 0);
      grp.scale.setScalar(opts.scale || 1.0);
      grp.userData = {
        isStageActor: true,
        kind: "prop",
        groundSnap: true,
        parts: { eardrum, middleEar: midGlass, eustachian, cochlea: cochleaG, canal: canalGlass, pinna: pinnaG },
      };
      this.scene.add(grp);
      return grp;
    }

    // Playful 3D Gas Molecule (big glowing center atom + bonded orbiting atoms)
    addMolecule(opts = {}) {
      const sc = opts.scale || 1.0;
      const grp = new THREE.Group();
      const c1 = opts.color || "#38bdf8";
      const c2 = opts.accent || "#f8fafc";
      const center = new THREE.Mesh(new THREE.SphereGeometry(0.42, 24, 18), this.glowMat(c1, 0.9));
      grp.add(center);
      const offsets = [[0.72, 0.36, 0.1], [-0.72, 0.36, -0.1], [0, -0.72, 0.25]];
      const bondM = this.mat("#cbd5e1", { roughness: 0.3 });
      for (const [ox, oy, oz] of offsets) {
        const atom = new THREE.Mesh(new THREE.SphereGeometry(0.24, 18, 14), this.mat(c2, { roughness: 0.3 }));
        atom.position.set(ox, oy, oz);
        const dir = new THREE.Vector3(ox, oy, oz);
        const bond = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, dir.length(), 10), bondM);
        bond.position.copy(dir).multiplyScalar(0.5);
        bond.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().normalize());
        grp.add(atom, bond);
      }
      this._animatedChars.push((timeS) => {
        grp.rotation.y = timeS * 0.8;
        grp.rotation.x = Math.sin(timeS * 1.1) * 0.25;
      });
      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 1.6, opts.z || 0);
      grp.scale.setScalar(sc);
      this.scene.add(grp);
      return grp;
    }

    // Cute Stylized 3D Rocket with round porthole window & flickering flame
    addRocket(opts = {}) {
      const grp = new THREE.Group();
      const body = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.48, 1.85, 24), this.mat("#f8fafc", { roughness: 0.3 }));
      const nose = new THREE.Mesh(new THREE.ConeGeometry(0.42, 0.85, 24), this.mat("#ef4444", { roughness: 0.35 }));
      nose.position.y = 1.35;
      const winFrame = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.045, 10, 20), this.mat("#334155"));
      winFrame.position.set(0, 0.25, 0.43);
      const winGlass = new THREE.Mesh(new THREE.SphereGeometry(0.16, 16, 12), this.glowMat("#38bdf8", 0.9));
      winGlass.scale.set(1, 1, 0.4);
      winGlass.position.set(0, 0.25, 0.42);
      grp.add(body, nose, winFrame, winGlass);
      for (let i = 0; i < 3; i++) {
        const a = (i / 3) * Math.PI * 2;
        const fin = this.roundedBox(0.10, 0.62, 0.42, 0.03, "#ef4444");
        fin.position.set(Math.sin(a) * 0.52, -0.68, Math.cos(a) * 0.52);
        fin.rotation.y = a;
        grp.add(fin);
      }
      const flame = new THREE.Mesh(new THREE.ConeGeometry(0.32, 0.95, 16), this.glowMat("#facc15", 1.8));
      flame.rotation.x = Math.PI;
      flame.position.y = -1.35;
      grp.add(flame);
      this._animatedChars.push((timeS) => {
        flame.scale.set(1, 0.82 + Math.sin(timeS * 24.0) * 0.24, 1);
      });
      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 1.75, opts.z || 0);
      grp.scale.setScalar(opts.scale || 1.0);
      grp.userData = { isStageActor: true, kind: "prop", allowFloat: true, groundSnap: false };
      this.scene.add(grp);
      return grp;
    }

    // Studio-Grade 3D Astrophysical Black Hole (Event Horizon + Photon Ring + Spinning Plasma Accretion Disk + Gravitational Lensing Halo + Relativistic Jets)
    addBlackHole(opts = {}) {
      if (this.currentEnvType === "airport") this.setEnv("deep_space", this.currentEnvOpts || {});
      const r = opts.radius || 0.88;
      const grp = new THREE.Group();

      // Pure black Event Horizon + blazing inner Photon Ring
      const horizon = new THREE.Mesh(new THREE.SphereGeometry(r, 40, 32), new THREE.MeshBasicMaterial({ color: 0x020308 }));
      const photonRing = new THREE.Mesh(new THREE.TorusGeometry(r * 1.06, r * 0.038, 16, 64), this.glowMat("#fef08a", 2.4));
      const lensHaloTop = new THREE.Mesh(new THREE.TorusGeometry(r * 1.24, r * 0.075, 16, 64, Math.PI), this.glowMat("#fb923c", 1.7, 0.78));
      const lensHaloBot = new THREE.Mesh(new THREE.TorusGeometry(r * 1.20, r * 0.055, 16, 64, Math.PI), this.glowMat("#f97316", 1.4, 0.62));
      lensHaloBot.rotation.z = Math.PI;
      grp.add(horizon, photonRing, lensHaloTop, lensHaloBot);

      // Multi-band procedural swirling Plasma Accretion Disk
      const dc = document.createElement("canvas");
      dc.width = 512; dc.height = 512;
      const dctx = dc.getContext("2d");
      const rg = dctx.createRadialGradient(256, 256, 82, 256, 256, 252);
      rg.addColorStop(0.0, "rgba(0,0,0,0)");
      rg.addColorStop(0.10, "#ffffff");
      rg.addColorStop(0.24, "#fef08a");
      rg.addColorStop(0.52, "#f97316");
      rg.addColorStop(0.80, "rgba(220,38,38,0.65)");
      rg.addColorStop(1.0, "rgba(0,0,0,0)");
      dctx.fillStyle = rg;
      dctx.fillRect(0, 0, 512, 512);
      dctx.strokeStyle = "rgba(255,255,255,0.28)";
      for (let i = 0; i < 18; i++) {
        dctx.lineWidth = 2 + (i % 3);
        dctx.beginPath();
        dctx.arc(256, 256, 102 + i * 7.5, i * 0.4, i * 0.4 + Math.PI * 1.25);
        dctx.stroke();
      }
      const dTex = new THREE.CanvasTexture(dc);
      dTex.colorSpace = THREE.SRGBColorSpace;
      const diskGroup = new THREE.Group();
      const diskPlane = new THREE.Mesh(
        new THREE.CircleGeometry(r * 2.10, 64),
        new THREE.MeshBasicMaterial({ map: dTex, transparent: true, side: THREE.DoubleSide, depthWrite: false })
      );
      diskPlane.rotation.x = Math.PI / 2;
      const innerTorus = new THREE.Mesh(new THREE.TorusGeometry(r * 1.36, r * 0.05, 14, 64), this.glowMat("#fde047", 1.9));
      innerTorus.rotation.x = Math.PI / 2;
      const outerTorus = new THREE.Mesh(new THREE.TorusGeometry(r * 1.85, r * 0.038, 12, 64), this.glowMat("#ea580c", 1.4, 0.75));
      outerTorus.rotation.x = Math.PI / 2;
      diskGroup.add(diskPlane, innerTorus, outerTorus);
      diskGroup.rotation.x = (opts.tiltDeg !== undefined ? opts.tiltDeg : 18) * DEG;
      diskGroup.rotation.z = -10 * DEG;
      grp.add(diskGroup);

      if (opts.jets !== false) {
        for (const s of [-1, 1]) {
          const jetCone = new THREE.Mesh(new THREE.ConeGeometry(r * 0.18, r * 1.25, 18, 1, true), this.glowMat("#38bdf8", 1.6, 0.34));
          jetCone.position.y = s * r * 1.12;
          if (s > 0) jetCone.rotation.x = Math.PI;
          grp.add(jetCone);
        }
      }

      this._animatedChars.push((timeS) => {
        diskPlane.rotation.z = timeS * 1.65;
        photonRing.scale.setScalar(1.0 + Math.sin(timeS * 4.5) * 0.025);
      });
      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 1.65, opts.z || 0);
      grp.scale.setScalar(opts.scale || 1.0);
      grp.userData = { isStageActor: true, kind: "prop", allowFloat: true, groundSnap: false };
      this.scene.add(grp);
      return grp;
    }

    // Studio-Grade 3D Cratered Moon / Mars / Ringed Planet (Saturn) / Exoplanet
    addPlanet(opts = {}) {
      const pType = String(opts.type || "moon").toLowerCase();
      const r = opts.radius || 1.35;
      const grp = new THREE.Group();

      const pc = document.createElement("canvas");
      pc.width = 1024; pc.height = 512;
      const ctx = pc.getContext("2d");
      if (pType === "mars") {
        const g = ctx.createLinearGradient(0, 0, 0, 512);
        g.addColorStop(0, "#f8fafc"); g.addColorStop(0.08, "#c2410c"); g.addColorStop(0.5, "#ea580c"); g.addColorStop(0.92, "#9a3412"); g.addColorStop(1, "#f8fafc");
        ctx.fillStyle = g; ctx.fillRect(0, 0, 1024, 512);
      } else if (pType === "ringed") {
        const bands = ["#fef3c7", "#fde68a", "#d97706", "#f59e0b", "#fcd34d", "#b45309", "#fde68a"];
        bands.forEach((col, idx) => {
          ctx.fillStyle = col;
          ctx.fillRect(0, (idx / bands.length) * 512, 1024, 512 / bands.length + 2);
        });
      } else if (pType === "exoplanet") {
        const g = ctx.createLinearGradient(0, 0, 0, 512);
        g.addColorStop(0, "#312e81"); g.addColorStop(0.5, "#0284c7"); g.addColorStop(1, "#4c1d95");
        ctx.fillStyle = g; ctx.fillRect(0, 0, 1024, 512);
      } else {
        // Authentic Lunar Mare & Impact Craters
        ctx.fillStyle = "#cbd5e1";
        ctx.fillRect(0, 0, 1024, 512);
        for (const [mx, my, mr] of [[310, 210, 115], [440, 250, 95], [640, 190, 80], [210, 300, 70]]) {
          ctx.fillStyle = "rgba(71,85,105,0.42)";
          ctx.beginPath(); ctx.arc(mx, my, mr, 0, Math.PI * 2); ctx.fill();
        }
      }
      if (pType === "moon" || pType === "mars") {
        for (let i = 0; i < 65; i++) {
          const cx = ((Math.sin(i * 23.1) * 43758.5) % 1 + 1) % 1 * 980 + 22;
          const cy = ((Math.sin(i * 51.7) * 19341.2) % 1 + 1) % 1 * 430 + 40;
          const cr = 8 + (i % 6) * 7;
          ctx.fillStyle = "rgba(15,23,42,0.22)";
          ctx.beginPath(); ctx.arc(cx, cy, cr, 0, Math.PI * 2); ctx.fill();
          ctx.strokeStyle = "rgba(255,255,255,0.30)";
          ctx.lineWidth = 2;
          ctx.beginPath(); ctx.arc(cx - 2, cy - 2, cr, 0, Math.PI * 2); ctx.stroke();
        }
      }
      const tex = new THREE.CanvasTexture(pc);
      tex.colorSpace = THREE.SRGBColorSpace;
      const body = new THREE.Mesh(new THREE.SphereGeometry(r, 48, 36), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.72, metalness: 0.04 }));
      body.castShadow = true;
      grp.add(body);

      if (pType === "ringed") {
        const ringM = new THREE.MeshStandardMaterial({ color: 0xfde68a, roughness: 0.5, side: THREE.DoubleSide, transparent: true, opacity: 0.82 });
        const ring1 = new THREE.Mesh(new THREE.RingGeometry(r * 1.32, r * 1.78, 64), ringM);
        const ring2 = new THREE.Mesh(new THREE.RingGeometry(r * 1.88, r * 2.25, 64), this.mat("#f59e0b", { opacity: 0.62, roughness: 0.55 }));
        ring2.material.side = THREE.DoubleSide;
        ring1.rotation.x = Math.PI * 0.42;
        ring2.rotation.x = Math.PI * 0.42;
        grp.add(ring1, ring2);
      }

      this._animatedChars.push((timeS) => { body.rotation.y = (opts.rotY || 0) + timeS * 0.22; });
      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 1.55, opts.z || 0);
      grp.userData = { isStageActor: true, kind: "prop", allowFloat: true, groundSnap: false };
      this.scene.add(grp);
      return grp;
    }

    // Studio-Grade 3D Orbital Satellite / Space Telescope (Gold MLI Foil Bus + Twin Photovoltaic Solar Wings + High-Gain Parabolic Dish)
    addSatellite(opts = {}) {
      const grp = new THREE.Group();
      const goldFoil = this.metalMat("#f59e0b", { roughness: 0.28, metalness: 0.82 });
      const silver = this.metalMat("#cbd5e1");
      const solarBlue = this.mat("#1e3a8a", { metalness: 0.45, roughness: 0.22 });

      const bus = this.roundedBox(0.95, 1.15, 0.95, 0.08, "#f59e0b", { material: goldFoil });
      const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.46, 0.35, 20), silver);
      collar.position.y = 0.72;
      const dish = new THREE.Mesh(new THREE.SphereGeometry(0.68, 28, 16, 0, Math.PI * 2, 0, Math.PI * 0.38), this.mat("#f8fafc", { roughness: 0.3 }));
      dish.material.side = THREE.DoubleSide;
      dish.rotation.x = Math.PI;
      dish.position.y = 1.48;
      const feed = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.05, 0.48, 12), silver);
      feed.position.y = 1.12;
      const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.22, 20), this.glowMat("#38bdf8", 1.3));
      lens.rotation.x = Math.PI / 2;
      lens.position.set(0, -0.1, 0.52);
      grp.add(bus, collar, dish, feed, lens);

      for (const s of [-1, 1]) {
        const strut = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.55, 10), silver);
        strut.rotation.z = Math.PI / 2;
        strut.position.x = s * 0.72;
        const wingFrame = this.roundedBox(1.65, 0.76, 0.05, 0.02, "#cbd5e1", { material: silver });
        wingFrame.position.x = s * 1.78;
        wingFrame.rotation.x = 0.28;
        const cells = this.roundedBox(1.56, 0.68, 0.06, 0.015, "#1e3a8a", { material: solarBlue });
        cells.position.x = s * 1.78;
        cells.rotation.x = 0.28;
        grp.add(strut, wingFrame, cells);
      }

      this._animatedChars.push((timeS) => {
        grp.rotation.y = (opts.rotY !== undefined ? opts.rotY : 0.35) + Math.sin(timeS * 0.8) * 0.18;
      });
      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 1.60, opts.z || 0);
      grp.scale.setScalar(opts.scale || 0.88);
      grp.userData = { isStageActor: true, kind: "prop", allowFloat: true, groundSnap: false };
      this.scene.add(grp);
      return grp;
    }

    // Studio-Grade 3D Deep-Sea Research Submarine (Pressure Hull + Conning Tower + Glass Observation Dome + Volumetric Floodlight + Spinning Brass Propeller)
    addSubmarine(opts = {}) {
      if (this.currentEnvType === "airport") this.setEnv("underwater", this.currentEnvOpts || {});
      const grp = new THREE.Group();
      const yellowHull = this.mat("#facc15", { roughness: 0.32, metalness: 0.18 });
      const darkSteel = this.metalMat("#1e293b", { roughness: 0.36 });
      const brass = this.metalMat("#d97706", { roughness: 0.24 });

      // Main cylindrical pressure hull along X axis (nose at -X, stern at +X)
      const body = new THREE.Mesh(new THREE.CylinderGeometry(0.56, 0.52, 2.25, 28), yellowHull);
      body.rotation.z = Math.PI / 2;
      const sternCone = new THREE.Mesh(new THREE.ConeGeometry(0.52, 0.85, 28), yellowHull);
      sternCone.rotation.z = -Math.PI / 2;
      sternCone.position.x = 1.54;
      const glassDome = new THREE.Mesh(new THREE.SphereGeometry(0.55, 28, 20), this.glassMat("#7dd3fc", 0.42));
      glassDome.position.x = -1.12;
      const innerGlow = new THREE.Mesh(new THREE.SphereGeometry(0.32, 18, 14), this.glowMat("#38bdf8", 1.4));
      innerGlow.position.x = -1.05;

      // Conning tower sail + periscope + dive planes
      const sail = this.roundedBox(0.75, 0.58, 0.42, 0.09, "#eab308", { roughness: 0.34 });
      sail.position.set(-0.15, 0.72, 0);
      const periscope = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.48, 12), darkSteel);
      periscope.position.set(-0.25, 1.18, 0);
      const belt = new THREE.Mesh(new THREE.CylinderGeometry(0.575, 0.575, 0.22, 28), darkSteel);
      belt.rotation.z = Math.PI / 2;
      belt.position.x = -0.35;

      // Porthole windows along side + bottom skids
      for (const px of [-0.55, 0.0, 0.55]) {
        const ring = new THREE.Mesh(new THREE.TorusGeometry(0.13, 0.028, 10, 20), darkSteel);
        ring.position.set(px, 0.08, 0.55);
        const portGlass = new THREE.Mesh(new THREE.CircleGeometry(0.12, 18), this.glowMat("#bae6fd", 1.2));
        portGlass.position.set(px, 0.08, 0.56);
        grp.add(ring, portGlass);
      }
      for (const sz of [-0.34, 0.34]) {
        const skid = this.roundedBox(1.85, 0.08, 0.10, 0.025, "#1e293b", { material: darkSteel });
        skid.position.set(0, -0.64, sz);
        grp.add(skid);
      }

      // Forward subsea floodlight + volumetric beam cone
      const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.09, 14, 10), this.glowMat("#fef08a", 2.2));
      lamp.position.set(-1.35, 0.48, 0);
      const beam = new THREE.Mesh(new THREE.ConeGeometry(0.68, 1.85, 20, 1, true), this.glowMat("#fef08a", 1.1, 0.18));
      beam.rotation.z = -Math.PI / 2;
      beam.position.set(-2.25, 0.36, 0);

      // Spinning 4-blade brass propeller at stern
      const propG = new THREE.Group();
      propG.position.x = 2.02;
      const hub = new THREE.Mesh(new THREE.SphereGeometry(0.10, 14, 12), brass);
      propG.add(hub);
      for (let bi = 0; bi < 4; bi++) {
        const bl = this.roundedBox(0.04, 0.48, 0.12, 0.015, "#d97706", { material: brass });
        bl.rotation.x = (bi / 4) * Math.PI * 2;
        bl.rotation.y = 0.35;
        propG.add(bl);
      }

      grp.add(body, sternCone, glassDome, innerGlow, sail, periscope, belt, lamp, beam, propG);
      this._animatedChars.push((timeS) => {
        propG.rotation.x = timeS * 11.0;
      });
      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 1.35, opts.z || 0);
      grp.rotation.y = opts.rotY !== undefined ? opts.rotY : 0.32;
      grp.scale.setScalar(opts.scale || 0.92);
      grp.userData = { isStageActor: true, kind: "prop", allowFloat: true, groundSnap: false };
      this.scene.add(grp);
      return grp;
    }

    // Floating cheerful 3D sparkles/particles for depth & lively feel (subtle micro-glints, never big distracting diamonds in aircraft cabin!)
    addSparkles(count = 16, color = "#fde047") {
      const grp = new THREE.Group();
      grp.userData = { isDecor: true };
      if (this.currentEnvType === "cabin_interior") {
        // Keep interior aircraft cabin clean from random floating fairy crystals
        this.scene.add(grp);
        return grp;
      }
      const mat = this.glowMat(color, 1.2);
      const items = [];
      const n = Math.min(20, Math.max(4, count));
      for (let i = 0; i < n; i++) {
        const s = new THREE.Mesh(new THREE.OctahedronGeometry(0.026 + (i % 3) * 0.012, 0), mat);
        const bx = ((Math.sin(i * 17.3) * 43758.5) % 1 + 1) % 1 * 6.4 - 3.2;
        const by = ((Math.sin(i * 31.7) * 24634.6) % 1 + 1) % 1 * 3.8 + 0.4;
        const bz = -0.8 - (((Math.sin(i * 49.1) * 13579.2) % 1 + 1) % 1 * 3.2);
        s.position.set(bx, by, bz);
        grp.add(s);
        items.push({ s, by, phase: i * 0.7 });
      }
      this._animatedChars.push((timeS) => {
        for (const it of items) {
          it.s.position.y = it.by + Math.sin(timeS * 2.2 + it.phase) * 0.14;
          it.s.rotation.y = timeS * 1.8 + it.phase;
        }
      });
      this.scene.add(grp);
      return grp;
    }

    // Great-Circle Geodesic Curved Flight Route on 3D Globe (+ flying miniature 3D jet!)
    addGreatCircleRoute(globe, lat1, lon1, lat2, lon2, opts = {}) {
      const r = (globe.userData.radius || 2.1) * (opts.altitudeFactor || 1.03);
      const p1 = latLonToVec3(lat1, lon1, 1).normalize();
      const p2 = latLonToVec3(lat2, lon2, 1).normalize();
      const progress = opts.progress !== undefined ? Math.max(0.05, Math.min(1, opts.progress)) : 1;
      const steps = 64;
      const maxIdx = Math.max(2, Math.floor(steps * progress));
      const pts = [];
      for (let i = 0; i <= maxIdx; i++) {
        const u = i / steps;
        const v = new THREE.Vector3().lerpVectors(p1, p2, u).normalize();
        const arcLift = 1.0 + Math.sin(u * Math.PI) * (opts.archHeight || 0.055);
        pts.push(v.multiplyScalar(r * arcLift));
      }
      const curve = new THREE.CatmullRomCurve3(pts);
      const tube = new THREE.Mesh(
        new THREE.TubeGeometry(curve, maxIdx, opts.tubeRadius || 0.032, 10, false),
        this.glowMat(opts.color || "#f5b82e", 1.6)
      );
      const targetParent = globe.userData.sphere || globe;
      targetParent.add(tube);

      // Start & End Beacon Pins
      for (const [lat, lon, col] of [[lat1, lon1, "#10b981"], [lat2, lon2, "#ef4444"]]) {
        const pin = new THREE.Mesh(new THREE.SphereGeometry(r * 0.035, 14, 12), this.glowMat(col, 1.6));
        pin.position.copy(latLonToVec3(lat, lon, r * 1.01));
        targetParent.add(pin);
      }

      // Optional mini airliner flying along the geodesic curve
      if (opts.showPlane !== false && pts.length >= 2) {
        const tip = pts[pts.length - 1];
        const prev = pts[Math.max(0, pts.length - 2)];
        const miniJet = this.addAirliner({ scale: opts.planeScale || 0.14, addToScene: false });
        miniJet.position.copy(tip);
        const up = tip.clone().normalize();
        const fwd = tip.clone().sub(prev).normalize();
        const right = new THREE.Vector3().crossVectors(fwd, up).normalize();
        const orthoUp = new THREE.Vector3().crossVectors(right, fwd).normalize();
        const m4 = new THREE.Matrix4().makeBasis(right, orthoUp, fwd.negate());
        miniJet.quaternion.setFromRotationMatrix(m4);
        targetParent.add(miniJet);
      }
      return tube;
    }

    // 3D Tilted Flat Mercator World Map Board + Curved vs Straight Projected Route
    addFlatMapBoard(opts = {}) {
      const w = opts.width || 4.0, h = opts.height || 2.2;
      const grp = new THREE.Group();
      const frame = this.roundedBox(w + 0.24, h + 0.24, 0.12, 0.06, "#1e293b");
      grp.add(frame);
      const mapPlane = new THREE.Mesh(
        new THREE.PlaneGeometry(w, h),
        new THREE.MeshStandardMaterial({ map: getFlatMapTexture(), roughness: 0.65 })
      );
      mapPlane.position.z = 0.07;
      grp.add(mapPlane);
      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 1.55, opts.z || 0);
      grp.rotation.x = (opts.tiltX !== undefined ? opts.tiltX : -14) * DEG;
      grp.rotation.y = (opts.rotY || 0) * DEG;
      grp.userData = { width: w, height: h };
      this.scene.add(grp);
      return grp;
    }

    addFlatMapRoute(board, lat1, lon1, lat2, lon2, opts = {}) {
      const w = board.userData.width || 4.8, h = board.userData.height || 2.6;
      const toXY = (lat, lon) => new THREE.Vector3(((lon + 180) / 360 - 0.5) * w, (0.5 - (90 - lat) / 180) * h, 0.095);
      const progress = opts.progress !== undefined ? Math.max(0.05, Math.min(1, opts.progress)) : 1;
      const steps = 48;
      const maxIdx = Math.max(2, Math.floor(steps * progress));
      const pts = [];

      if (opts.curved !== false) {
        // Project true 3D Great-Circle path onto 2D Mercator coordinates -> naturally curves poleward!
        const p1 = latLonToVec3(lat1, lon1, 1).normalize();
        const p2 = latLonToVec3(lat2, lon2, 1).normalize();
        for (let i = 0; i <= maxIdx; i++) {
          const u = i / steps;
          const v = new THREE.Vector3().lerpVectors(p1, p2, u).normalize();
          const lat = 90 - Math.acos(Math.max(-1, Math.min(1, v.y))) / DEG;
          let lon = Math.atan2(v.z, -v.x) / DEG - 180;
          if (lon < -180) lon += 360;
          if (lon > 180) lon -= 360;
          const pt = toXY(lat, lon);
          pt.z += 0.02;
          pts.push(pt);
        }
      } else {
        const a = toXY(lat1, lon1), b = toXY(lat2, lon2);
        for (let i = 0; i <= maxIdx; i++) {
          pts.push(new THREE.Vector3().lerpVectors(a, b, i / steps));
        }
      }
      const curve = new THREE.CatmullRomCurve3(pts);
      const tube = new THREE.Mesh(
        new THREE.TubeGeometry(curve, maxIdx, opts.tubeRadius || 0.026, 8, false),
        this.glowMat(opts.color || "#f5b82e", 1.5)
      );
      board.add(tube);
      return tube;
    }

    // Detailed Commercial Airliner (flush cockpit glass, swept wings, winglets, spinning turbofan blades, anti-collision beacon, smart landing gear & nose-forward framing!)
    addAirliner(opts = {}) {
      const jet = new THREE.Group();
      jet.rotation.order = "YXZ";
      const white = this.mat("#f8fafc", { roughness: 0.32, metalness: 0.08 });
      const navy = this.mat("#1e3a8a", { roughness: 0.38, metalness: 0.15 });
      const red = this.mat("#ef4444", { roughness: 0.36 });
      const dark = this.mat("#0f172a", { roughness: 0.14, metalness: 0.35 });
      const chrome = this.mat("#cbd5e1", { metalness: 0.65, roughness: 0.22 });

      // Fuselage + Aerodynamic Nose + Flush Curved Cockpit Windshield (-Z forward)
      const body = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.36, 2.8, 28), white);
      body.rotation.x = Math.PI / 2;
      body.castShadow = true;
      const nose = new THREE.Mesh(new THREE.SphereGeometry(0.36, 28, 20), white);
      nose.scale.set(1, 0.95, 1.38);
      nose.position.z = -1.4;
      // Flush wraparound cockpit visor sculpted into upper nose contour (never sticking out like sunglasses!)
      const cockpit = new THREE.Mesh(
        new THREE.SphereGeometry(0.366, 24, 16, -Math.PI * 0.82, Math.PI * 0.64, Math.PI * 0.26, Math.PI * 0.20),
        dark
      );
      cockpit.scale.set(0.98, 0.95, 1.36);
      cockpit.position.z = -1.39;
      const tailCone = new THREE.Mesh(new THREE.ConeGeometry(0.36, 1.08, 24), white);
      tailCone.rotation.x = Math.PI / 2;
      tailCone.position.z = 1.94;
      jet.add(body, nose, cockpit, tailCone);

      // Cheatline stripe & glowing cabin passenger windows
      const stripe = new THREE.Mesh(new THREE.BoxGeometry(0.735, 0.068, 2.74), navy);
      stripe.position.y = 0.02;
      jet.add(stripe);
      const winM = this.glowMat("#7dd3fc", 0.95);
      for (let wz = -1.1; wz <= 1.15; wz += 0.24) {
        const winRow = new THREE.Mesh(new THREE.BoxGeometry(0.742, 0.072, 0.11), winM);
        winRow.position.set(0, 0.14, wz);
        jet.add(winRow);
      }

      // Flashing red anti-collision beacon on upper fuselage spine
      const beaconMat = this.glowMat("#ef4444", 1.8);
      const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.045, 10, 8), beaconMat);
      beacon.position.set(0, 0.38, -0.15);
      jet.add(beacon);

      // Swept Main Wings + Red Winglets + Spinning Turbofans
      const fans = [];
      for (const s of [-1, 1]) {
        const wing = this.roundedBox(1.85, 0.07, 0.62, 0.025, "#e2e8f0");
        wing.position.set(s * 1.12, -0.06, 0.08);
        wing.rotation.y = s * -0.24;
        wing.rotation.z = s * 0.05;
        const winglet = this.roundedBox(0.07, 0.32, 0.26, 0.02, "#ef4444");
        winglet.position.set(s * 2.0, 0.08, 0.30);
        const navTip = new THREE.Mesh(
          new THREE.SphereGeometry(0.04, 10, 8),
          this.glowMat(s < 0 ? "#ef4444" : "#22c55e", 1.7)
        );
        navTip.position.set(s * 2.02, 0.04, 0.18);
        jet.add(wing, winglet, navTip);

        // Under-wing Pylon + Turbofan Nacelle + Spinning Fan Blades
        const pylon = this.roundedBox(0.08, 0.16, 0.38, 0.02, "#cbd5e1");
        pylon.position.set(s * 0.85, -0.15, -0.06);
        const nac = new THREE.Mesh(new THREE.CylinderGeometry(0.185, 0.165, 0.64, 22), navy);
        nac.rotation.x = Math.PI / 2;
        nac.position.set(s * 0.85, -0.26, -0.10);
        const lip = new THREE.Mesh(new THREE.TorusGeometry(0.185, 0.026, 10, 22), chrome);
        lip.position.set(s * 0.85, -0.26, -0.42);

        const fanRot = new THREE.Group();
        fanRot.position.set(s * 0.85, -0.26, -0.41);
        const spinner = new THREE.Mesh(new THREE.ConeGeometry(0.055, 0.13, 14), red);
        spinner.rotation.x = -Math.PI / 2;
        spinner.position.z = -0.03;
        fanRot.add(spinner);
        for (let bi = 0; bi < 6; bi++) {
          const ba = (bi / 6) * Math.PI;
          const bl = new THREE.Mesh(new THREE.BoxGeometry(0.30, 0.035, 0.015), chrome);
          bl.rotation.z = ba;
          fanRot.add(bl);
        }
        fans.push(fanRot);
        jet.add(pylon, nac, lip, fanRot);

        // Horizontal tailplane
        const hstab = this.roundedBox(0.75, 0.05, 0.36, 0.015, "#e2e8f0");
        hstab.position.set(s * 0.45, 0.08, 2.05);
        hstab.rotation.y = s * -0.22;
        jet.add(hstab);
      }

      // Vertical Tail Fin
      const vfin = this.roundedBox(0.08, 0.88, 0.62, 0.025, "#1e3a8a");
      vfin.position.set(0, 0.56, 1.96);
      vfin.rotation.x = 0.26;
      const vstripe = this.roundedBox(0.09, 0.82, 0.16, 0.02, "#ef4444");
      vstripe.position.set(0, 0.56, 2.12);
      vstripe.rotation.x = 0.26;
      jet.add(vfin, vstripe);

      // Smart flight vs ground state detection: y >= 1.0 means airborne (even on landing approach with gearDown:true!)
      const isMini = opts.addToScene === false;
      const isAirborne = isMini || opts.flying === true || (opts.y !== undefined && opts.y >= 1.0);
      const gearDown = !isMini && (opts.gearDown !== undefined ? !!opts.gearDown : !isAirborne);

      if (gearDown) {
        const tireM = this.mat("#111827", { roughness: 0.75 });
        // Nose twin-wheel gear + Left/Right dual-wheel main landing gear bogies
        for (const [gx, gz, isNose] of [[0, -1.22, true], [-0.48, 0.16, false], [0.48, 0.16, false]]) {
          const strut = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.028, 0.38, 12), chrome);
          strut.position.set(gx, -0.43, gz);
          jet.add(strut);
          const offsets = isNose ? [-0.045, 0.045] : [-0.065, 0.065];
          for (const wx of offsets) {
            const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.048, 16), tireM);
            wheel.rotation.z = Math.PI / 2;
            wheel.position.set(gx + wx, -0.61, gz);
            jet.add(wheel);
          }
        }
      }

      const sc = opts.scale || 1.0;
      jet.scale.setScalar(sc);
      const defaultY = (!isAirborne && gearDown) ? (this.floorY + 0.705 * sc) : 1.55;
      jet.position.set(opts.x || 0, opts.y !== undefined ? opts.y : defaultY, opts.z || 0);

      // Smart orientation: if caller didn't specify rotY, face nose-forward toward camera instead of showing tail butt!
      if (opts.rotY !== undefined) {
        jet.rotation.y = opts.rotY;
      } else if (!isMini) {
        jet.rotation.y = isAirborne ? (Math.PI * 0.78) : Math.PI;
      }
      jet.rotation.x = opts.pitch !== undefined ? opts.pitch : (isAirborne && !isMini ? 0.18 : 0);
      jet.rotation.z = opts.roll !== undefined ? opts.roll : (isAirborne && !isMini ? -0.10 : 0);

      if (!isMini) {
        const basePitch = jet.rotation.x;
        const baseRoll = jet.rotation.z;
        this._animatedChars.push((timeS) => {
          for (const f of fans) f.rotation.z = timeS * 14.0;
          beaconMat.emissiveIntensity = Math.sin(timeS * 7.5) > 0.55 ? 2.8 : 0.25;
          if (isAirborne) {
            jet.rotation.z = baseRoll + Math.sin(timeS * 1.4) * 0.04;
            jet.rotation.x = basePitch + Math.cos(timeS * 1.1) * 0.025;
          }
        });
        jet.userData = {
          isStageActor: true,
          kind: "aircraft",
          groundSnap: !isAirborne && gearDown,
          allowFloat: isAirborne,
        };
        this.scene.add(jet);
      }
      return jet;
    }

    // Authentic Modern Roblox Avatar (Bacon/Acorn/Anime R6-R15 inspired: natural skin, layered 3D spiky hair, jacket+shirt canvas textures, sneakers, C-hands)
    addCharacter(opts = {}) {
      const role = (opts.role || "astronaut").toLowerCase();
      const t = opts.t || 0;
      const pose = opts.pose || "talk";
      const ch = new THREE.Group();

      // Authentic Roblox outfit palettes inspired by user's 3 reference avatars
      const cfg = {
        scientist: {
          skin: "#f2cfb6", hair: "#b88246", hairStyle: "bacon",
          jacket: "#18181b", shirt: "#2563eb", sleeve: "#18181b", cuff: "#e2e8f0",
          pants: "#1e293b", shoe: "#f8fafc", emblem: "#38bdf8", hat: null, glasses: false
        },
        pilot: {
          skin: "#f0c9ad", hair: "#7c3f1d", hairStyle: "anime",
          jacket: "#1e3a8a", shirt: "#f8fafc", sleeve: "#1e3a8a", cuff: "#facc15",
          pants: "#0f172a", shoe: "#111827", emblem: "#facc15", hat: "pilot_cap", glasses: false
        },
        mechanic: {
          skin: "#f2cfb6", hair: "#8c4a27", hairStyle: "acorn",
          jacket: "#1d4ed8", shirt: "#e2e8f0", sleeve: "#1d4ed8", cuff: "#93c5fd",
          pants: "#4c1d24", shoe: "#18181b", emblem: "#facc15", hat: "hardhat", glasses: false
        },
        astronaut: {
          skin: "#f2cfb6", hair: "#93c5fd", hairStyle: "anime",
          jacket: "#f8fafc", shirt: "#2563eb", sleeve: "#2563eb", cuff: "#f8fafc",
          pants: "#cbd5e1", shoe: "#1e293b", emblem: "#38bdf8", hat: "space_helm", glasses: false
        },
      }[role] || {
        skin: "#f2cfb6", hair: "#b88246", hairStyle: "bacon",
        jacket: "#18181b", shirt: "#2563eb", sleeve: "#18181b", cuff: "#e2e8f0",
        pants: "#1e293b", shoe: "#f8fafc", emblem: "#38bdf8", hat: null, glasses: false
      };

      const plastic = (col, rough = 0.30) => this.mat(col, { roughness: rough, metalness: 0.05 });

      // 1. Live Animated Expressive Roblox Face (crisp eyebrows, glossy eyes, D-smile talking mouth with tongue, pain/shock expressions, and NEVER squished dot-face during blink!)
      const isDistress = ["pain", "hold_head", "shock", "headache"].includes(pose);
      const fc = document.createElement("canvas");
      fc.width = 256; fc.height = 256;
      const fctx = fc.getContext("2d");
      const faceTex = new THREE.CanvasTexture(fc);
      faceTex.colorSpace = THREE.SRGBColorSpace;
      let lastFaceKey = "";
      const drawFaceState = (blink, talkOpen) => {
        if (blink) talkOpen = 0; // Never combine closed eyes with tiny mid-syllable dot mouth!
        const key = `${blink ? 1 : 0}_${talkOpen}_${isDistress ? 1 : 0}`;
        if (key === lastFaceKey) return;
        lastFaceKey = key;
        fctx.fillStyle = cfg.skin;
        fctx.fillRect(0, 0, 256, 256);

        // Expressive eyebrows above eyes
        fctx.strokeStyle = "#1e1b18";
        fctx.lineWidth = 6.5;
        fctx.lineCap = "round";
        for (const [ex, side] of [[94, -1], [162, 1]]) {
          fctx.beginPath();
          if (isDistress) {
            fctx.moveTo(ex - 15, 86 + side * -5);
            fctx.lineTo(ex + 15, 86 + side * 5);
          } else {
            fctx.moveTo(ex - 14, 88);
            fctx.quadraticCurveTo(ex, 82, ex + 14, 88);
          }
          fctx.stroke();
        }

        // Crisp Roblox oval eyes with dual specular catchlights
        fctx.fillStyle = "#111116";
        for (const ex of [94, 162]) {
          if (blink) {
            fctx.beginPath();
            fctx.arc(ex, 118, 13, Math.PI * 1.1, Math.PI * 1.9);
            fctx.lineWidth = 6;
            fctx.strokeStyle = "#111116";
            fctx.stroke();
          } else {
            fctx.beginPath();
            fctx.ellipse(ex, 115, 11, 17, 0, 0, Math.PI * 2);
            fctx.fill();
            fctx.fillStyle = "#ffffff";
            fctx.beginPath();
            fctx.arc(ex - 3.5, 107, 4.0, 0, Math.PI * 2);
            fctx.fill();
            fctx.fillStyle = "#111116";
          }
        }

        // Clean expressive mouth (surprised/pain 'O', lively open D-mouth with pink tongue, or iconic wide Roblox smile)
        fctx.strokeStyle = "#111116";
        fctx.lineWidth = 7.0;
        fctx.lineCap = "round";
        if (isDistress) {
          fctx.fillStyle = "#3b1116";
          fctx.beginPath();
          fctx.ellipse(128, 158, 16, 13, 0, 0, Math.PI * 2);
          fctx.fill();
          fctx.stroke();
        } else if (talkOpen > 0) {
          const mh = talkOpen === 2 ? 22 : 15;
          fctx.fillStyle = "#3b1116";
          fctx.beginPath();
          fctx.moveTo(104, 146);
          fctx.lineTo(152, 146);
          fctx.arc(128, 146, 24, 0, Math.PI, false);
          fctx.closePath();
          fctx.fill();
          fctx.fillStyle = "#fb7185";
          fctx.beginPath();
          fctx.ellipse(128, 146 + mh * 0.68, 13, 6, 0, 0, Math.PI * 2);
          fctx.fill();
          fctx.stroke();
        } else {
          fctx.beginPath();
          fctx.arc(128, 136, 30, 0.18 * Math.PI, 0.82 * Math.PI);
          fctx.stroke();
        }
        faceTex.needsUpdate = true;
      };
      drawFaceState(false, 0);
      const makeRobloxFace = () => faceTex;

      // 2. Detailed Layered Roblox Jacket + Graphic Inner Shirt Canvas Texture
      const makeTorsoTexture = () => {
        const tc = document.createElement("canvas");
        tc.width = 256; tc.height = 256;
        const ctx = tc.getContext("2d");
        // Base jacket
        ctx.fillStyle = cfg.jacket;
        ctx.fillRect(0, 0, 256, 256);
        // Inner shirt center panel (like Bacon Boy's blue shirt under black jacket or Anime jacket V-front!)
        ctx.fillStyle = cfg.shirt;
        ctx.fillRect(82, 0, 92, 256);
        // Subtle horizontal tee stripes or V-collar
        ctx.fillStyle = "rgba(255,255,255,0.14)";
        for (let y = 24; y < 230; y += 26) ctx.fillRect(82, y, 92, 6);
        // Neck scoop
        ctx.fillStyle = cfg.skin;
        ctx.beginPath();
        ctx.arc(128, 4, 34, 0, Math.PI);
        ctx.fill();
        // Jacket lapels & zippers
        ctx.strokeStyle = "rgba(255,255,255,0.22)";
        ctx.lineWidth = 4;
        ctx.beginPath(); ctx.moveTo(82, 0); ctx.lineTo(82, 256); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(174, 0); ctx.lineTo(174, 256); ctx.stroke();
        // Cool graphic emblem on chest
        ctx.fillStyle = cfg.emblem;
        ctx.beginPath(); ctx.arc(128, 118, 22, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = cfg.jacket;
        ctx.beginPath(); ctx.arc(128, 118, 11, 0, Math.PI * 2); ctx.fill();
        // Bottom hem & pocket seams
        ctx.fillStyle = "rgba(0,0,0,0.28)";
        ctx.fillRect(0, 232, 256, 24);
        ctx.fillStyle = "rgba(255,255,255,0.16)";
        ctx.fillRect(22, 168, 44, 8);
        ctx.fillRect(190, 168, 44, 8);
        const tex = new THREE.CanvasTexture(tc);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      };

      // 3. Detailed Sleeve Texture (Jacket sleeve + cuff + forearm skin)
      const makeArmTexture = () => {
        const ac = document.createElement("canvas");
        ac.width = 128; ac.height = 256;
        const ctx = ac.getContext("2d");
        ctx.fillStyle = cfg.sleeve;
        ctx.fillRect(0, 0, 128, 132);
        ctx.fillStyle = cfg.cuff;
        ctx.fillRect(0, 132, 128, 44);
        ctx.fillStyle = cfg.skin;
        ctx.fillRect(0, 176, 128, 80);
        // Subtle seam lines
        ctx.fillStyle = "rgba(0,0,0,0.22)";
        ctx.fillRect(0, 128, 128, 5);
        ctx.fillRect(0, 174, 128, 4);
        const tex = new THREE.CanvasTexture(ac);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      };

      // 4. Layered 3D Spiky Roblox Hair Builder (Bacon / Anime / Acorn multi-tuft silhouette!)
      const buildRobloxHair = (style, baseCol) => {
        const hg = new THREE.Group();
        const hMat = this.mat(baseCol, { roughness: 0.42, metalness: 0.06 });
        const darkH = this.mat(new THREE.Color(baseCol).multiplyScalar(0.78), { roughness: 0.46 });

        // Main hair crown cap (sits cleanly ABOVE forehead so eyes & smile are 100% unobstructed!)
        const crown = new THREE.Mesh(new THREE.SphereGeometry(0.305, 22, 16, 0, Math.PI * 2, 0, Math.PI * 0.48), hMat);
        crown.position.y = 0.14;
        hg.add(crown);

        // Back hair volume (only behind head, z < -0.14)
        const back = this.roundedBox(0.56, 0.34, 0.20, 0.07, baseCol, { roughness: 0.44 });
        back.position.set(0, 0.06, -0.22);
        hg.add(back);

        // Short layered bangs framing ONLY upper forehead above the eyes (y >= 0.16)
        const bangs = [
          [-0.17, 0.21, 0.24, 0.085, 0.16, 0.26, 0.32],
          [-0.06, 0.22, 0.27, 0.080, 0.15, 0.10, 0.20],
          [0.06,  0.22, 0.27, 0.080, 0.15, -0.12, 0.20],
          [0.17,  0.20, 0.24, 0.085, 0.16, -0.28, 0.32],
        ];
        for (const [bx, by, bz, br, bh, rz, rx] of bangs) {
          const lock = new THREE.Mesh(new THREE.ConeGeometry(br, bh, 8), hMat);
          lock.position.set(bx, by, bz);
          lock.rotation.set(Math.PI + rx, 0, rz);
          hg.add(lock);
        }

        // Top & side spiky tufts (iconic messy Bacon/Anime Roblox silhouette)
        const spikes = [
          [-0.18, 0.34, 0.04, 0.10, 0.24, 0.48, 0.10],
          [0.0,   0.38, 0.02, 0.11, 0.26, 0.06, -0.08],
          [0.18,  0.33, 0.04, 0.10, 0.24, -0.45, 0.10],
          [-0.27, 0.19, -0.04, 0.09, 0.22, 0.85, 0.0],
          [0.27,  0.19, -0.04, 0.09, 0.22, -0.85, 0.0],
          [-0.12, 0.31, -0.16, 0.10, 0.22, 0.35, -0.40],
          [0.12,  0.31, -0.16, 0.10, 0.22, -0.35, -0.40],
        ];
        for (const [sx, sy, sz, sr, sh, rz, rx] of spikes) {
          const sp = new THREE.Mesh(new THREE.ConeGeometry(sr, sh, 7), (sx < 0 ? hMat : darkH));
          sp.position.set(sx, sy, sz);
          sp.rotation.set(rx, 0, rz);
          hg.add(sp);
        }
        if (style === "acorn") {
          // Cute top hair bun (Acorn Girl style)
          const bun = new THREE.Mesh(new THREE.SphereGeometry(0.16, 16, 12), hMat);
          bun.position.set(0.06, 0.36, -0.06);
          hg.add(bun);
        }
        return hg;
      };

      // Soft radial-gradient contact shadow (no hard circle edge!)
      const shC = document.createElement("canvas");
      shC.width = 128; shC.height = 128;
      const shCtx = shC.getContext("2d");
      const shG = shCtx.createRadialGradient(64, 64, 8, 64, 64, 60);
      shG.addColorStop(0, "rgba(0,0,0,0.48)");
      shG.addColorStop(0.55, "rgba(0,0,0,0.22)");
      shG.addColorStop(1, "rgba(0,0,0,0)");
      shCtx.fillStyle = shG;
      shCtx.fillRect(0, 0, 128, 128);
      const shTex = new THREE.CanvasTexture(shC);
      const sh = new THREE.Mesh(
        new THREE.PlaneGeometry(1.25, 1.25),
        new THREE.MeshBasicMaterial({ map: shTex, transparent: true, depthWrite: false })
      );
      sh.rotation.x = -Math.PI / 2;
      sh.position.y = 0.015;
      ch.add(sh);

      const bodyWrap = new THREE.Group();
      ch.add(bodyWrap);

      // --- 1. ROBLOX HEAD (classic beveled cylinder + natural peach skin + crisp smile + 3D layered hair) ---
      const headWrap = new THREE.Group();
      headWrap.position.y = 1.58;
      bodyWrap.add(headWrap);

      const headCyl = new THREE.Mesh(new THREE.CylinderGeometry(0.275, 0.275, 0.33, 28), plastic(cfg.skin, 0.32));
      headCyl.castShadow = true;
      const headTop = new THREE.Mesh(new THREE.SphereGeometry(0.275, 24, 14, 0, Math.PI * 2, 0, Math.PI * 0.5), plastic(cfg.skin, 0.32));
      headTop.scale.y = 0.34; headTop.position.y = 0.165;
      const headBot = new THREE.Mesh(new THREE.SphereGeometry(0.275, 24, 14, 0, Math.PI * 2, Math.PI * 0.5, Math.PI * 0.5), plastic(cfg.skin, 0.32));
      headBot.scale.y = 0.30; headBot.position.y = -0.165;
      const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.12, 16), plastic(cfg.skin, 0.34));
      neck.position.y = -0.22;
      headWrap.add(headCyl, headTop, headBot, neck);

      const faceMesh = new THREE.Mesh(
        new THREE.CylinderGeometry(0.279, 0.279, 0.31, 20, 1, true, -Math.PI * 0.36, Math.PI * 0.72),
        new THREE.MeshStandardMaterial({ map: makeRobloxFace(), roughness: 0.30, metalness: 0.02 })
      );
      headWrap.add(faceMesh);

      // Add 3D layered hair to EVERY avatar (even under translucent space helmet!)
      headWrap.add(buildRobloxHair(cfg.hairStyle, cfg.hair));

      if (cfg.hat === "space_helm") {
        const visor = this.roundedBox(0.74, 0.68, 0.70, 0.18, "#bae6fd", { opacity: 0.30, roughness: 0.10 });
        visor.position.y = 0.04;
        const collar = new THREE.Mesh(new THREE.TorusGeometry(0.29, 0.045, 10, 24), plastic("#f97316"));
        collar.rotation.x = Math.PI / 2; collar.position.y = -0.22;
        headWrap.add(visor, collar);
      } else if (cfg.hat === "pilot_cap") {
        const crown = this.roundedBox(0.62, 0.16, 0.58, 0.04, "#0f172a");
        crown.position.y = 0.34;
        const band = this.roundedBox(0.58, 0.055, 0.55, 0.02, "#facc15");
        band.position.y = 0.26;
        const brim = this.roundedBox(0.48, 0.04, 0.24, 0.015, "#0f172a");
        brim.position.set(0, 0.24, 0.30);
        headWrap.add(crown, band, brim);
      } else if (cfg.hat === "hardhat") {
        const dome = new THREE.Mesh(new THREE.SphereGeometry(0.34, 22, 14, 0, Math.PI * 2, 0, Math.PI * 0.52), plastic("#facc15", 0.25));
        dome.position.y = 0.18;
        const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.37, 0.37, 0.04, 24), plastic("#facc15", 0.25));
        brim.position.y = 0.19;
        headWrap.add(dome, brim);
      }

      // --- 2. TEXTURED R6 ROBLOX TORSO (2x2x1 crisp block with jacket/shirt front texture) ---
      const torsoMatSide = plastic(cfg.jacket, 0.34);
      const torsoMatFront = new THREE.MeshStandardMaterial({ map: makeTorsoTexture(), roughness: 0.34, metalness: 0.04 });
      const torso = new THREE.Mesh(
        new THREE.BoxGeometry(0.70, 0.70, 0.36),
        [torsoMatSide, torsoMatSide, torsoMatSide, torsoMatSide, torsoMatFront, torsoMatSide]
      );
      torso.position.y = 0.99;
      torso.castShadow = true;
      torso.receiveShadow = true;
      bodyWrap.add(torso);

      // --- 3. TEXTURED ROBLOX ARMS + ICONIC C-SHAPED ROBLOX HANDS ---
      const armTexMat = new THREE.MeshStandardMaterial({ map: makeArmTexture(), roughness: 0.34, metalness: 0.04 });
      const armTopMat = plastic(cfg.sleeve, 0.34);
      const armBotMat = plastic(cfg.skin, 0.32);
      const armL = new THREE.Group(); armL.position.set(-0.50, 1.25, 0);
      const armR = new THREE.Group(); armR.position.set(0.50, 1.25, 0);
      for (const grp of [armL, armR]) {
        const limb = new THREE.Mesh(
          new THREE.BoxGeometry(0.28, 0.62, 0.30),
          [armTexMat, armTexMat, armTopMat, armBotMat, armTexMat, armTexMat]
        );
        limb.position.y = -0.22;
        limb.castShadow = true;
        // Signature Roblox C-clamp hand below sleeve
        const cHand = new THREE.Mesh(
          new THREE.TorusGeometry(0.095, 0.042, 10, 18, Math.PI * 1.45),
          plastic(cfg.skin, 0.32)
        );
        cHand.position.set(0, -0.58, 0.02);
        cHand.rotation.z = Math.PI * 0.78;
        cHand.rotation.y = Math.PI * 0.5;
        grp.add(limb, cHand);
      }
      bodyWrap.add(armL, armR);

      // --- 4. ROBLOX LEGS + CURVED WHITE/DARK SNEAKER TOES (like Bacon Boy reference!) ---
      const legs = [];
      for (const [lx, phase] of [[-0.18, 0], [0.18, Math.PI]]) {
        const legG = new THREE.Group();
        legG.position.set(lx, 0.63, 0);
        const pant = new THREE.Mesh(new THREE.BoxGeometry(0.33, 0.56, 0.34), plastic(cfg.pants, 0.42));
        pant.position.y = -0.28;
        pant.castShadow = true;
        // Clean sneakers with rounded toe cap
        const sole = this.roundedBox(0.34, 0.10, 0.38, 0.03, cfg.shoe, { roughness: 0.30 });
        sole.position.set(0, -0.58, 0.03);
        const toeCap = new THREE.Mesh(new THREE.SphereGeometry(0.15, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.5), plastic(cfg.shoe, 0.28));
        toeCap.scale.set(1.05, 0.62, 1.1);
        toeCap.position.set(0, -0.60, 0.14);
        legG.add(pant, sole, toeCap);
        bodyWrap.add(legG);
        legs.push({ legG, phase });
      }

      // --- 5. LIVELY ROBLOX R6 AVATAR ANIMATION (blinking + talking + sit / hold_head / point / wave / walk / float gestures) ---
      const applyPose = (timeS) => {
        const blinkCycle = timeS % 3.6;
        const isBlink = blinkCycle > 3.48;
        const talkWave = Math.sin(timeS * 12.5) * Math.sin(timeS * 3.7);
        const talkState = (pose === "talk" || pose === "point" || pose === "sit") ? (talkWave > 0.35 ? 2 : (talkWave > 0.0 ? 1 : 0)) : 0;
        drawFaceState(isBlink, talkState);

        const idleBob = Math.abs(Math.sin(timeS * 3.2)) * 0.035;
        if (pose === "sit") {
          bodyWrap.position.y = -0.36;
          for (const { legG } of legs) legG.rotation.x = -Math.PI * 0.48;
          armL.rotation.x = -0.35;
          armR.rotation.x = -0.45 + Math.sin(timeS * 3.0) * 0.15;
          headWrap.rotation.y = Math.sin(timeS * 1.8) * 0.12;
          sh.visible = false;
        } else if (isDistress) {
          bodyWrap.position.y = idleBob * 0.5;
          headWrap.rotation.z = Math.sin(timeS * 7.5) * 0.10;
          armL.rotation.x = -2.35 + Math.sin(timeS * 6.0) * 0.08;
          armL.rotation.z = 0.42;
          armR.rotation.x = -2.35 - Math.sin(timeS * 6.0) * 0.08;
          armR.rotation.z = -0.42;
        } else {
          bodyWrap.position.y = pose === "float" ? (0.35 + Math.sin(timeS * 2.2) * 0.14) : idleBob;
          headWrap.rotation.y = Math.sin(timeS * 2.1) * 0.14;
          headWrap.rotation.z = Math.sin(timeS * 1.7) * 0.05;

          if (pose === "point") {
            armR.rotation.x = -1.42 + Math.sin(timeS * 3.6) * 0.12;
            armR.rotation.z = 0.22;
            armL.rotation.x = Math.sin(timeS * 2.4) * 0.14;
            armL.rotation.z = -0.10;
          } else if (pose === "wave") {
            armR.rotation.z = 2.62 + Math.sin(timeS * 7.2) * 0.28;
            armR.rotation.x = -0.15;
            armL.rotation.z = -0.12;
          } else if (pose === "float") {
            armL.rotation.z = -0.82 + Math.sin(timeS * 2.3) * 0.18;
            armR.rotation.z = 0.82 - Math.sin(timeS * 2.3) * 0.18;
            for (const { legG, phase } of legs) legG.rotation.x = Math.sin(timeS * 2.6 + phase) * 0.22;
            sh.visible = false;
          } else if (pose === "walk") {
            armL.rotation.x = Math.sin(timeS * 6.0 + Math.PI) * 0.65;
            armR.rotation.x = Math.sin(timeS * 6.0) * 0.65;
            for (const { legG, phase } of legs) legG.rotation.x = Math.sin(timeS * 6.0 + phase) * 0.65;
          } else {
            armL.rotation.x = -0.22 + Math.sin(timeS * 3.8) * 0.25;
            armR.rotation.x = -0.32 - Math.sin(timeS * 3.8) * 0.28;
            armL.rotation.z = -0.14;
            armR.rotation.z = 0.14;
          }
        }
      };
      applyPose(t);
      this._animatedChars.push(applyPose);

      ch.position.x = opts.x || 0;
      ch.position.y += opts.y || 0;
      ch.position.z = opts.z || 0;
      ch.rotation.y = (opts.rotY !== undefined ? opts.rotY : 0) * DEG;
      ch.scale.setScalar(opts.scale || 1.0);
      ch.userData = { isStageActor: true, kind: "char", pose, groundSnap: !["float", "sit"].includes(pose) };
      this.scene.add(ch);
      return ch;
    }

    _toVec3(v, fb = [0, 1, 0]) {
      if (!v) return new THREE.Vector3(fb[0], fb[1], fb[2]);
      if (v.isVector3) return v.clone();
      if (Array.isArray(v) && v.length >= 3) {
        return new THREE.Vector3(Number(v[0]) || 0, Number(v[1]) || 0, Number(v[2]) || 0);
      }
      if (typeof v === "object" && ("x" in v || "y" in v || "z" in v)) {
        return new THREE.Vector3(Number(v.x) || 0, Number(v.y) || 0, Number(v.z) || 0);
      }
      return new THREE.Vector3(fb[0], fb[1], fb[2]);
    }

    // 3D Glowing Vector / Flow Arrow (clamped sleek proportions so it NEVER becomes a giant pink pipe impaling aircraft!)
    addArrow3D(fromArr, toArr, color = "#f5b82e", radius = 0.048) {
      let a, b;
      if (fromArr && typeof fromArr === "object" && !Array.isArray(fromArr) && !fromArr.isVector3 && (fromArr.from || fromArr.to || fromArr.start || fromArr.end)) {
        a = this._toVec3(fromArr.from || fromArr.start, [0, 1.0, 0.42]);
        b = this._toVec3(fromArr.to || fromArr.end, [0, 2.0, 0.42]);
        color = fromArr.color || color;
        radius = fromArr.radius || radius;
      } else {
        a = this._toVec3(fromArr, [0, 1.0, 0.42]);
        b = this._toVec3(toArr, [0, 2.0, 0.42]);
      }
      // Hard clamp radius so LLM values like 0.16 never turn arrows into giant cylinders!
      const safeR = Math.min(0.055, Math.max(0.024, Number(radius) || 0.048));
      if (Math.abs(a.z) < 0.24 && Math.abs(b.z) < 0.24) {
        a.z = 0.42;
        b.z = 0.42;
      }
      const dir = b.clone().sub(a);
      const len = Math.max(0.28, dir.length());
      const grp = new THREE.Group();
      const mat = this.glowMat(color, 1.55);
      const headH = Math.min(0.28, len * 0.35);
      const shaftLen = Math.max(0.08, len - headH);
      const shaft = new THREE.Mesh(new THREE.CylinderGeometry(safeR, safeR, shaftLen, 16), mat);
      shaft.position.y = shaftLen / 2;
      const head = new THREE.Mesh(new THREE.ConeGeometry(safeR * 2.35, headH, 18), mat);
      head.position.y = shaftLen + headH * 0.5;
      grp.add(shaft, head);
      grp.position.copy(a);
      if (dir.lengthSq() > 1e-6) {
        grp.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
      }
      grp.userData = { isAnnotation: true, isArrow: true };
      this.scene.add(grp);
      return grp;
    }

    // Register a dynamic 3D-to-2D callout pin (supports Object3D target OR [x,y,z] coordinate which auto-binds to nearest 3D mesh so callouts NEVER point at empty air!)
    addCallout3D(posArr, label, color = "#38bdf8", side = "right") {
      let targetObj = null;
      if (posArr && posArr.isObject3D) {
        targetObj = posArr;
        posArr = [0, 0, 0];
      } else if (posArr && typeof posArr === "object" && !Array.isArray(posArr) && !posArr.isVector3 && (posArr.pos || posArr.target || posArr.label || posArr.text)) {
        label = posArr.label || posArr.text || label;
        color = posArr.color || color;
        side = posArr.side || side;
        if (posArr.target && posArr.target.isObject3D) targetObj = posArr.target;
        posArr = posArr.pos || [0, 1.8, 0];
      }
      const cleanLbl = String(label || "").trim().toUpperCase();
      if (!cleanLbl || cleanLbl.includes("SUBSCRIBE") || cleanLbl.includes("LIKE &")) return;
      this.callouts.push({
        pos: this._toVec3(posArr, [0, 1.8, 0]),
        anchorMesh: targetObj,
        localPt: targetObj ? new THREE.Vector3(0, 0, 0) : null,
        label: cleanLbl,
        color,
        side,
      });
    }

    // Bind coordinate callouts to the closest foreground mesh BEFORE any layout/pedestal/de-collision movement!
    _bindCalloutsToMeshes() {
      if (!this.callouts || !this.callouts.length) return;
      this.scene.updateMatrixWorld(true);
      const candidates = [];
      for (const top of this.scene.children) {
        if (!top || top.isLight || !top.visible) continue;
        const ud = top.userData || {};
        if (ud.isEnv || ud.isDecor || ud.isAnnotation || ud.isPedestal || ud.isDataCard) continue;
        top.traverse((m) => {
          if (m.isMesh && m.visible) {
            const b = new THREE.Box3().setFromObject(m);
            if (isFinite(b.min.x)) candidates.push({ mesh: m, top, box: b });
          }
        });
      }
      if (!candidates.length) return;
      for (const co of this.callouts) {
        if (co.anchorMesh) {
          // If caller passed a THREE.Group (e.g. character, window, airliner) whose origin is on the floor (y=0), aim at its visual chest/center, NEVER its shoes!
          if (!co.anchorMesh.isMesh) {
            const tb = new THREE.Box3().setFromObject(co.anchorMesh);
            if (isFinite(tb.min.x)) {
              const targetWorld = tb.getCenter(new THREE.Vector3());
              if ((co.anchorMesh.userData || {}).kind === "char") {
                targetWorld.y = tb.min.y + (tb.max.y - tb.min.y) * 0.78;
              }
              co.localPt = co.anchorMesh.worldToLocal(targetWorld);
            }
          }
          continue;
        }
        let best = null;
        let bestDist = Infinity;
        for (const c of candidates) {
          const d = c.box.distanceToPoint(co.pos);
          if (d < bestDist) {
            bestDist = d;
            best = c;
          }
        }
        // Attach to nearest mesh if within reasonable association radius (<= 1.65m) so callout moves WITH the mesh!
        if (best && bestDist <= 1.65) {
          const clampedWorld = best.box.clampPoint(co.pos, new THREE.Vector3());
          // Keep slight outward offset above top of character head if bound to a character
          if ((best.top.userData || {}).kind === "char") {
            const tb = new THREE.Box3().setFromObject(best.top);
            clampedWorld.y = tb.max.y + 0.14;
            co.anchorMesh = best.top;
            co.localPt = best.top.worldToLocal(clampedWorld.clone());
          } else {
            co.anchorMesh = best.mesh;
            co.localPt = best.mesh.worldToLocal(clampedWorld.clone());
          }
        }
      }
    }

    // Universal 3D Physics Grounding, Pedestal-Hero Coupling, Exact THREE.Box3 De-Collision & True Perspective Camera Fit!
    finalizeLayout() {
      this._layoutFinalized = true;
      this.scene.updateMatrixWorld(true);

      // 0. Strip duplicate custom runway slabs built by LLM inside 'airport' env (prevents perpendicular double-runway bug!)
      if (this.currentEnvType === "airport") {
        for (const o of this.scene.children) {
          if (!o || o.isLight || !o.visible) continue;
          const ud = o.userData || {};
          if (ud.isEnv || ud.isDecor || ud.isAnnotation || ud.kind === "aircraft" || ud.kind === "char" || ud.isPedestal || ud.isDataCard) continue;
          const b = new THREE.Box3().setFromObject(o);
          if (!isFinite(b.min.x)) continue;
          const sz = b.getSize(new THREE.Vector3());
          if (sz.y < 0.42 && Math.max(sz.x, sz.z) > 4.2 && b.min.y < 0.30) {
            o.visible = false;
          }
        }
      }

      // Bind 3D callouts to their intended meshes BEFORE any floor-snap or de-collision shifts!
      this._bindCalloutsToMeshes();

      const actors = this.scene.children.filter((o) => {
        if (!o || o.isLight || !o.visible) return false;
        const ud = o.userData || {};
        if (ud.isEnv || ud.isDecor || ud.isAnnotation) return false;
        return true;
      });
      if (!actors.length) return;

      const pedestals = actors.filter((o) => (o.userData || {}).isPedestal);
      const dataCards = actors.filter((o) => (o.userData || {}).isDataCard);
      const mainActors = actors.filter((o) => !(o.userData || {}).isPedestal && !(o.userData || {}).isDataCard);

      // 1a. Snap Pedestals to floor first
      if (this.hasFloor) {
        for (const p of pedestals) {
          const pb = new THREE.Box3().setFromObject(p);
          if (isFinite(pb.min.y)) {
            p.position.y += (this.floorY - pb.min.y);
            p.updateMatrixWorld(true);
          }
        }
      }

      // 1b. Couple display models ON TOP of their Pedestal (NEVER kick a hero off its own pedestal!)
      for (const p of pedestals) {
        const pb = new THREE.Box3().setFromObject(p);
        const pc = pb.getCenter(new THREE.Vector3());
        const pHalfW = Math.max(0.8, (pb.max.x - pb.min.x) * 0.5);
        for (const o of mainActors) {
          const ud = o.userData || {};
          if (ud.kind === "char" || ud.kind === "celestial" || ud.kind === "cloud" || ud.isDataCard) continue;
          const ob = new THREE.Box3().setFromObject(o);
          if (!isFinite(ob.min.x)) continue;
          const oc = ob.getCenter(new THREE.Vector3());
          if (Math.hypot(oc.x - pc.x, oc.z - pc.z) <= pHalfW * 1.45) {
            ud._onPedestal = p;
            // Center horizontally over pedestal & seat cleanly above pedestal top plate!
            o.position.x += (pc.x - oc.x);
            o.position.z += (pc.z - oc.z);
            o.updateMatrixWorld(true);
            const ob2 = new THREE.Box3().setFromObject(o);
            if (ob2.min.y < pb.max.y + 0.03) {
              const dy = (pb.max.y + 0.05) - ob2.min.y;
              o.position.y += dy;
              if (ud.baseY !== undefined) ud.baseY += dy;
            } else if (!ud.allowFloat && ob2.min.y > pb.max.y + 0.45) {
              const dy = (pb.max.y + 0.12) - ob2.min.y;
              o.position.y += dy;
              if (ud.baseY !== undefined) ud.baseY += dy;
            }
            o.updateMatrixWorld(true);
          }
        }
      }

      // 1b-2. Seat characters with pose==='sit' directly ON TOP of an available CabinSeat (or build a sleek chair under them so they NEVER sit on the bare aisle floor!)
      const cabinSeats = mainActors.filter((o) => (o.userData || {}).isCabinSeat);
      for (const o of mainActors) {
        const ud = o.userData || {};
        if (ud.kind !== "char" || ud.pose !== "sit") continue;
        if (cabinSeats.length) {
          const seatGrp = cabinSeats[0];
          const aftObj = seatGrp.userData.aftSeatObj;
          const innerG = seatGrp.userData.innerGroup;
          if (aftObj && innerG) {
            seatGrp.updateMatrixWorld(true);
            const seatWorld = new THREE.Vector3(0, 0.58, -0.04).applyMatrix4(aftObj.matrixWorld);
            o.position.copy(seatWorld);
            o.rotation.y = Math.PI + innerG.rotation.y + seatGrp.rotation.y;
            o.updateMatrixWorld(true);
            ud._seatedOn = seatGrp;
          }
        } else if (!ud._hasOwnChair) {
          // Attach a sculpted cushioned chair directly to the sitting character so it ALWAYS moves together during layout de-collision!
          const chairG = new THREE.Group();
          const cSeat = this.roundedBox(0.76, 0.14, 0.68, 0.05, "#1d4ed8");
          cSeat.position.set(0, 0.02, -0.02);
          const cBack = this.roundedBox(0.74, 0.88, 0.14, 0.06, "#1d4ed8");
          cBack.position.set(0, 0.48, -0.32);
          const cHead = this.roundedBox(0.54, 0.22, 0.16, 0.04, "#f8fafc");
          cHead.position.set(0, 0.80, -0.32);
          chairG.add(cSeat, cBack, cHead);
          for (const lx of [-0.28, 0.28]) {
            for (const lz of [-0.24, 0.20]) {
              const cLeg = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.038, 0.42, 10), this.metalMat("#64748b"));
              cLeg.position.set(lx, -0.21, lz);
              chairG.add(cLeg);
            }
          }
          o.add(chairG);
          ud._hasOwnChair = true;
          o.position.y = this.floorY + 0.42;
          o.updateMatrixWorld(true);
        }
      }
      // 1c. Floor-Snap & Anti-Sinking Pass for remaining ground actors
      if (this.hasFloor) {
        for (const o of mainActors) {
          const ud = o.userData || {};
          if (ud._onPedestal || ud._seatedOn || ud.pose === "sit" || ud.kind === "celestial" || ud.kind === "cloud") continue;
          const box = new THREE.Box3().setFromObject(o);
          if (!isFinite(box.min.y)) continue;
          if (ud.groundSnap) {
            const dy = this.floorY - box.min.y;
            o.position.y += dy;
            if (ud.baseY !== undefined) ud.baseY += dy;
          } else if (box.min.y < this.floorY + 0.03) {
            const dy = (this.floorY + 0.05) - box.min.y;
            o.position.y += dy;
            if (ud.baseY !== undefined) ud.baseY += dy;
          }
          o.updateMatrixWorld(true);
        }
      }

      // 2. Exact 3D THREE.Box3 De-Collision Pass (ONLY among mainActors; if a pedestal-mounted hero shifts X, its pedestal shifts WITH it!)
      const shiftActorX = (obj, dx) => {
        obj.position.x += dx;
        obj.updateMatrixWorld(true);
        if ((obj.userData || {})._onPedestal) {
          obj.userData._onPedestal.position.x += dx;
          obj.userData._onPedestal.updateMatrixWorld(true);
        }
        for (const rider of mainActors) {
          if ((rider.userData || {})._seatedOn === obj) {
            rider.position.x += dx;
            rider.updateMatrixWorld(true);
          }
        }
      };

      for (let iter = 0; iter < 3; iter++) {
        for (let i = 0; i < mainActors.length; i++) {
          for (let j = i + 1; j < mainActors.length; j++) {
            const a = mainActors[i], b = mainActors[j];
            const ua = a.userData || {}, ub = b.userData || {};
            if (ua._seatedOn || ub._seatedOn) continue;
            const boxA = new THREE.Box3().setFromObject(a);
            const boxB = new THREE.Box3().setFromObject(b);
            if (!isFinite(boxA.min.x) || !isFinite(boxB.min.x)) continue;

            const pad = 0.26;
            if (!boxA.clone().expandByScalar(pad).intersectsBox(boxB)) continue;

            const aCel = ua.kind === "celestial" || ua.kind === "cloud";
            const bCel = ub.kind === "celestial" || ub.kind === "cloud";
            if (aCel !== bCel) {
              const cel = aCel ? a : b;
              const fgBox = aCel ? boxB : boxA;
              const uCel = cel.userData || {};
              cel.position.z = Math.min(cel.position.z, fgBox.min.z - 2.3);
              const targetY = Math.max(cel.position.y, fgBox.max.y + 0.52);
              const dy = targetY - cel.position.y;
              cel.position.y = targetY;
              if (uCel.baseY !== undefined) uCel.baseY += dy;
              cel.updateMatrixWorld(true);
              continue;
            }

            const overlapX = Math.min(boxA.max.x + pad - boxB.min.x, boxB.max.x + pad - boxA.min.x);
            const ca = boxA.getCenter(new THREE.Vector3());
            const cb = boxB.getCenter(new THREE.Vector3());

            if (ua.kind === "char" && ub.kind !== "char") {
              const dirX = ca.x >= cb.x ? 1 : -1;
              a.position.x += dirX * Math.min(overlapX * 0.65, 0.95);
              a.position.z = Math.max(a.position.z, Math.min(2.2, boxB.max.z + 0.55));
              a.updateMatrixWorld(true);
            } else if (ub.kind === "char" && ua.kind !== "char") {
              const dirX = cb.x >= ca.x ? 1 : -1;
              b.position.x += dirX * Math.min(overlapX * 0.65, 0.95);
              b.position.z = Math.max(b.position.z, Math.min(2.2, boxA.max.z + 0.55));
              b.updateMatrixWorld(true);
            } else {
              const dirX = cb.x >= ca.x ? 1 : -1;
              const shift = overlapX * 0.52;
              shiftActorX(a, -dirX * shift);
              shiftActorX(b, dirX * shift);
            }
          }
        }
      }

      // 2b. Ensure 3D Arrows never impale through the middle of aircraft / characters / props!
      const arrows = this.scene.children.filter((o) => o && o.visible && (o.userData || {}).isArrow);
      for (const arr of arrows) {
        const ab = new THREE.Box3().setFromObject(arr);
        for (const m of mainActors) {
          const mb = new THREE.Box3().setFromObject(m);
          if (ab.intersectsBox(mb)) {
            arr.position.z = mb.max.z + 0.28;
            arr.updateMatrixWorld(true);
          }
        }
      }

      // 3. True-Perspective 8-Corner Frustum Fit (keeps 3D hero centered on stage & elevates floating DataCards cleanly above hero!)
      const fgAll = [...mainActors, ...pedestals].filter((o) => {
        const k = (o.userData || {}).kind;
        return k !== "celestial" && k !== "cloud";
      });
      if (fgAll.length || dataCards.length) {
        const unionBox = new THREE.Box3();
        for (const o of fgAll) unionBox.expandByObject(o);
        if (fgAll.length && isFinite(unionBox.min.x) && isFinite(unionBox.max.x)) {
          const cx = (unionBox.min.x + unionBox.max.x) * 0.5;
          if (Math.abs(cx) > 0.20) {
            for (const o of fgAll) {
              o.position.x -= cx;
              o.updateMatrixWorld(true);
            }
            for (const arr of arrows) {
              arr.position.x -= cx;
              arr.updateMatrixWorld(true);
            }
            for (const co of this.callouts) {
              if (!co.anchorMesh) co.pos.x -= cx;
            }
            unionBox.min.x -= cx;
            unionBox.max.x -= cx;
          }
        }
        // Position floating holographic DataCards centered cleanly ABOVE the 3D hero & update baseY so bobbing animation never drops them back into the hero!
        for (let ci = 0; ci < dataCards.length; ci++) {
          const card = dataCards[ci];
          if (fgAll.length && isFinite(unionBox.max.y)) {
            card.position.x = (ci - (dataCards.length - 1) * 0.5) * 2.2;
            const safeCardY = Math.max(card.position.y, unionBox.max.y + 1.05);
            card.position.y = safeCardY;
            if (card.userData) card.userData.baseY = safeCardY;
            card.position.z = Math.min(card.position.z, unionBox.min.z - 0.25);
            card.updateMatrixWorld(true);
          }
          unionBox.expandByObject(card);
        }
        if (isFinite(unionBox.min.x) && isFinite(unionBox.max.x)) {

          const lookTarget = this._baseCamLook || new THREE.Vector3(0, 1.3, 0);
          const corners = [];
          for (const x of [unionBox.min.x, unionBox.max.x]) {
            for (const y of [unionBox.min.y, unionBox.max.y]) {
              for (const z of [unionBox.min.z, unionBox.max.z]) {
                corners.push(new THREE.Vector3(x, y, z));
              }
            }
          }
          for (let step = 0; step < 8; step++) {
            this.camera.lookAt(lookTarget);
            this.camera.updateMatrixWorld(true);
            let maxAbsX = 0, maxAbsY = 0;
            for (const pt of corners) {
              const ndc = pt.clone().project(this.camera);
              maxAbsX = Math.max(maxAbsX, Math.abs(ndc.x));
              maxAbsY = Math.max(maxAbsY, Math.abs(ndc.y));
            }
            if (maxAbsX <= 0.76 && maxAbsY <= 0.74) break;
            const scaleBack = Math.min(1.24, Math.max(maxAbsX / 0.74, maxAbsY / 0.72));
            const viewVec = this.camera.position.clone().sub(lookTarget);
            if (viewVec.length() >= 16.5) break;
            viewVec.multiplyScalar(scaleBack);
            if (viewVec.length() > 16.8) viewVec.setLength(16.8);
            this.camera.position.copy(lookTarget).add(viewVec);
            // Keep camera strictly inside aircraft cabin aisle corridor so overhead bins never clip top corners!
            if (this.currentEnvType === "cabin_interior") {
              this.camera.position.x = Math.max(-1.65, Math.min(1.65, this.camera.position.x));
              this.camera.position.y = Math.max(0.95, Math.min(2.45, this.camera.position.y));
            }
            if (this._baseCamPos) this._baseCamPos.copy(this.camera.position);
          }
          this._minSafeCameraZ = this.camera.position.z;
        }
      }
    }

    // Per-frame lightweight floor-penetration & camera-safe-Z clamp so runtime update_js animations NEVER sink below floor or zoom past frustum fit!
    _enforceFloorClamp() {
      if (this._minSafeCameraZ && this.camera.position.z < this._minSafeCameraZ) {
        this.camera.position.z = this._minSafeCameraZ;
        this.camera.updateMatrixWorld(true);
      }
      if (!this.hasFloor) return;
      this.scene.updateMatrixWorld(true);
      for (const o of this.scene.children) {
        if (!o || o.isLight || !o.visible) continue;
        const ud = o.userData || {};
        if (ud.isEnv || ud.isDecor || ud.isAnnotation || ud.kind === "celestial" || ud.kind === "cloud") continue;
        const box = new THREE.Box3().setFromObject(o);
        if (isFinite(box.min.y) && box.min.y < this.floorY - 0.008) {
          o.position.y += (this.floorY - box.min.y);
          o.updateMatrixWorld(true);
        }
      }
    }

    // Strict WebGL 3D Scene Quality Telemetry v2 (8-corner frustum clipping, orphan callout detection, impaling collision & unsupported floating props!)
    inspectSceneQuality() {
      this.scene.updateMatrixWorld(true);
      this.camera.updateMatrixWorld(true);
      let topicPropCount = 0;
      let topicMeshCount = 0;
      let charCount = 0;
      let dataCardCount = 0;
      let sunkenCount = 0;
      let overlapCount = 0;
      let offscreenCount = 0;
      let clippedCount = 0;
      let orphanCalloutCount = 0;
      let floatingSmallPropCount = 0;
      const fgBoxes = [];
      const allNonEnvBoxes = [];

      for (const o of this.scene.children) {
        if (!o || o.isLight || !o.visible) continue;
        const ud = o.userData || {};
        if (ud.isEnv || ud.isDecor) continue;

        const box = new THREE.Box3().setFromObject(o);
        if (!isFinite(box.min.x)) continue;

        if (ud.isAnnotation) {
          if (ud.isArrow) fgBoxes.push({ o, box, kind: "arrow" });
          continue;
        }

        allNonEnvBoxes.push(box);

        if (this.hasFloor && ud.kind !== "celestial" && ud.kind !== "cloud" && box.min.y < this.floorY - 0.03) {
          sunkenCount++;
        }

        // Check axial extreme points of foreground actor against camera frustum to detect real visual edge clipping (avoids empty diagonal AABB corners on spheres/disks!)
        if (ud.kind !== "celestial" && ud.kind !== "cloud" && !ud.isPedestal) {
          const bc = box.getCenter(new THREE.Vector3());
          const extremes = [
            new THREE.Vector3(box.min.x, bc.y, bc.z),
            new THREE.Vector3(box.max.x, bc.y, bc.z),
            new THREE.Vector3(bc.x, box.min.y, bc.z),
            new THREE.Vector3(bc.x, box.max.y, bc.z),
          ];
          let outEx = 0;
          for (const pt of extremes) {
            const ndc = pt.project(this.camera);
            if (ndc.z > 1.0 || Math.abs(ndc.x) > 1.02 || Math.abs(ndc.y) > 0.98) {
              outEx++;
            }
          }
          if (outEx >= 1) clippedCount++;
        }

        if (ud.kind === "char") {
          charCount++;
          fgBoxes.push({ o, box, kind: "char" });
          continue;
        }
        if (ud.isDataCard) {
          dataCardCount++;
          fgBoxes.push({ o, box, kind: "card" });
          continue;
        }
        if (ud.isPedestal) {
          continue;
        }

        // Detect small bare single-mesh props floating in mid-air without pedestal/allowFloat (e.g. random 0.1m sphere floating in cabin!)
        let meshes = 0;
        o.traverse((child) => {
          if (child.isMesh && child.visible) meshes++;
        });
        const sz = box.getSize(new THREE.Vector3());
        if (meshes <= 2 && !ud.allowFloat && !ud._onPedestal && this.hasFloor && box.min.y > this.floorY + 0.35 && Math.max(sz.x, sz.y, sz.z) < 0.6) {
          floatingSmallPropCount++;
        }

        if (meshes > 0) {
          topicPropCount++;
          topicMeshCount += meshes;
          fgBoxes.push({ o, box, kind: ud.kind || "prop" });
          const center = box.getCenter(new THREE.Vector3()).project(this.camera);
          if (center.z > 1.0 || Math.abs(center.x) > 1.02 || Math.abs(center.y) > 1.02) {
            offscreenCount++;
          }
        }
      }

      // Check remaining deep 3D intersections (excluding seated character on their own chair!)
      for (let i = 0; i < fgBoxes.length; i++) {
        for (let j = i + 1; j < fgBoxes.length; j++) {
          const a = fgBoxes[i], b = fgBoxes[j];
          const ua = (a.o && a.o.userData) || {}, ub = (b.o && b.o.userData) || {};
          if (ua._seatedOn === b.o || ub._seatedOn === a.o) continue;
          if (a.box.clone().expandByScalar(-0.10).intersectsBox(b.box)) {
            overlapCount++;
          }
        }
      }

      // Check orphan callouts pointing at empty air (> 0.45m away from any 3D object!)
      if (this.callouts && this.callouts.length && allNonEnvBoxes.length) {
        for (const co of this.callouts) {
          const wp = (co.anchorMesh && co.localPt)
            ? co.localPt.clone().applyMatrix4(co.anchorMesh.matrixWorld)
            : co.pos;
          let minD = Infinity;
          for (const b of allNonEnvBoxes) {
            minD = Math.min(minD, b.distanceToPoint(wp));
          }
          if (minD > 0.48) orphanCalloutCount++;
        }
      }

      return {
        env: this.currentEnvType,
        topicPropCount,
        topicMeshCount,
        charCount,
        dataCardCount,
        sunkenCount,
        overlapCount,
        offscreenCount,
        clippedCount,
        orphanCalloutCount,
        floatingSmallPropCount,
      };
    }

    // Register custom 2D HUD diagram overlay callback(ctx, W, H) for dashed lines, degree arcs, labels
    onHUD(fn) {
      if (typeof fn === "function") this.hudCallbacks.push(fn);
    }

    _drawBackground(t) {
      const ctx = this.bgCtx;
      const { W, H } = this;
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, this.bgSpec.top);
      g.addColorStop(0.55, this.bgSpec.mid);
      g.addColorStop(1, this.bgSpec.bot);
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, W, H);

      if (this.bgSpec.sunGlow) {
        const sg = this.bgSpec.sunGlow;
        const rg = ctx.createRadialGradient(sg.x * W, sg.y * H, 10, sg.x * W, sg.y * H, sg.r);
        rg.addColorStop(0, sg.color);
        rg.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = rg;
        ctx.fillRect(0, 0, W, H);
      }

      if (this.bgSpec.stars) {
        for (let i = 0; i < 110; i++) {
          const sx = ((Math.sin(i * 91.7) * 43758.54) % 1 + 1) % 1 * W;
          const sy = ((Math.sin(i * 47.3) * 19341.17) % 1 + 1) % 1 * H * 0.88;
          const sz = (i % 3 === 0) ? 4.5 : 3.0;
          const tw = 0.55 + 0.45 * Math.sin(t * 2.4 + i);
          ctx.fillStyle = `rgba(255,255,255,${tw.toFixed(2)})`;
          ctx.fillRect(sx, sy, sz, sz);
        }
      }

      // Subtle volumetric diagonal light shafts + floating bokeh dust for cinematic depth
      ctx.save();
      ctx.globalCompositeOperation = "screen";
      const beamX = W * 0.25 + Math.sin(t * 0.35) * 60;
      const beamG = ctx.createLinearGradient(beamX, 0, beamX + 420, H * 0.72);
      beamG.addColorStop(0, "rgba(186,230,253,0.10)");
      beamG.addColorStop(0.5, "rgba(186,230,253,0.03)");
      beamG.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = beamG;
      ctx.beginPath();
      ctx.moveTo(beamX - 120, 0);
      ctx.lineTo(beamX + 260, 0);
      ctx.lineTo(beamX + 680, H * 0.85);
      ctx.lineTo(beamX + 120, H * 0.85);
      ctx.closePath();
      ctx.fill();
      for (let i = 0; i < 18; i++) {
        const bx = (((Math.sin(i * 63.1) * 43758.5) % 1 + 1) % 1 * W + t * (12 + (i % 4) * 6)) % W;
        const by = (((Math.sin(i * 29.7) * 19341.2) % 1 + 1) % 1 * H * 0.85 - t * 9 + H) % H;
        const br = 3 + (i % 4) * 2.5;
        ctx.fillStyle = "rgba(255,255,255,0.09)";
        ctx.beginPath(); ctx.arc(bx, by, br, 0, Math.PI * 2); ctx.fill();
      }
      ctx.restore();
    }

    _drawRoundedRect(ctx, x, y, w, h, r) {
      ctx.beginPath();
      ctx.moveTo(x + r, y);
      ctx.lineTo(x + w - r, y);
      ctx.quadraticCurveTo(x + w, y, x + w, y + r);
      ctx.lineTo(x + w, y + h - r);
      ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
      ctx.lineTo(x + r, y + h);
      ctx.quadraticCurveTo(x, y + h, x, y + h - r);
      ctx.lineTo(x, y + r);
      ctx.quadraticCurveTo(x, y, x + r, y);
      ctx.closePath();
    }

    _drawOverlays(overlaySpec = {}) {
      const ctx = this.hudCtx;
      const { W, H } = this;
      ctx.clearRect(0, 0, W, H);

      // 1. Scene-specific custom 2D vector diagrams (dashed lines, degree arcs, labels)
      for (const fn of this.hudCallbacks) {
        try {
          ctx.save();
          fn(ctx, W, H);
          ctx.restore();
        } catch (_) {}
      }

      // 1b. Dynamic 3D-to-2D Projected Callout Leader Lines (tracks mesh-bound localPt so callouts ALWAYS stick to moving/shifted 3D parts + 2D anti-overlap!)
      if (this.callouts && this.callouts.length) {
        const shotT = overlaySpec.shotLocalT !== undefined ? overlaySpec.shotLocalT : 1.0;
        const callIn = Math.min(1, Math.max(0, (shotT - 0.12) / 0.28));
        if (callIn > 0.02) {
          this.scene.updateMatrixWorld(true);
          this.camera.updateMatrixWorld(true);
          const placedPills = [];
          for (const co of this.callouts) {
            const worldPt = (co.anchorMesh && co.localPt)
              ? co.localPt.clone().applyMatrix4(co.anchorMesh.matrixWorld)
              : co.pos;
            const p3 = worldPt.clone().project(this.camera);
            if (p3.z > 1) continue;
            const sx = Math.max(80, Math.min(W - 80, (p3.x * 0.5 + 0.5) * W));
            const sy = Math.max(290, Math.min(H * 0.66, (-p3.y * 0.5 + 0.5) * H));
            let effSide = co.side || "top";
            if (effSide === "left" && sx < W * 0.36) effSide = "top";
            if (effSide === "right" && sx > W * 0.64) effSide = "top";
            const isTop = effSide === "top";
            const dir = effSide === "left" ? -1 : 1;
            const ex = isTop ? sx : Math.max(70, Math.min(W - 70, sx + dir * 118 * callIn));
            let ey = isTop
              ? Math.max(250, sy - 92 * callIn)
              : Math.max(260, Math.min(H * 0.64, sy - 72 * callIn));

            let cfs = 23;
            const cLabel = co.label.slice(0, 26);
            while (cfs > 15) {
              ctx.font = `800 ${cfs}px Inter, Segoe UI, Arial, sans-serif`;
              if (ctx.measureText(cLabel).width + 30 <= W * 0.52) break;
              cfs -= 2;
            }
            const lw = Math.min(W * 0.54, ctx.measureText(cLabel).width + 30);
            const lx = isTop
              ? Math.max(28, Math.min(W - lw - 28, ex - lw / 2))
              : Math.max(28, Math.min(W - lw - 28, dir > 0 ? ex : ex - lw));

            // Prevent 2D pill overlap when two callouts sit near the same height
            for (const pr of placedPills) {
              if (lx < pr.x + pr.w + 10 && lx + lw + 10 > pr.x && Math.abs(ey - pr.cy) < 52) {
                ey = pr.cy >= 340 ? pr.cy - 56 : pr.cy + 56;
              }
            }
            placedPills.push({ x: lx, w: lw, cy: ey });

            ctx.save();
            ctx.globalAlpha = callIn;
            ctx.beginPath(); ctx.arc(sx, sy, 8, 0, Math.PI * 2);
            ctx.fillStyle = co.color; ctx.fill();
            ctx.beginPath(); ctx.arc(sx, sy, 15, 0, Math.PI * 2);
            ctx.strokeStyle = co.color; ctx.lineWidth = 3; ctx.stroke();

            ctx.beginPath();
            ctx.moveTo(sx, sy);
            if (isTop) {
              ctx.lineTo(lx + lw / 2, ey + 22);
            } else {
              const pillEdgeX = dir > 0 ? lx : (lx + lw);
              ctx.lineTo(sx + dir * 36 * callIn, ey);
              ctx.lineTo(pillEdgeX, ey);
            }
            ctx.strokeStyle = co.color;
            ctx.lineWidth = 3.5;
            ctx.stroke();

            this._drawRoundedRect(ctx, lx, ey - 22, lw, 44, 10);
            ctx.fillStyle = "rgba(15, 23, 42, 0.92)";
            ctx.fill();
            ctx.strokeStyle = co.color;
            ctx.lineWidth = 2;
            ctx.stroke();
            ctx.fillStyle = "#ffffff";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText(cLabel, lx + lw / 2, ey + 1, lw - 24);
            ctx.restore();
          }
        }
      }

      // 2. Subtle corner vignette
      const vg = ctx.createRadialGradient(W * 0.5, H * 0.5, H * 0.36, W * 0.5, H * 0.5, H * 0.65);
      vg.addColorStop(0, "rgba(0,0,0,0)");
      vg.addColorStop(1, "rgba(5,7,14,0.34)");
      ctx.fillStyle = vg;
      ctx.fillRect(0, 0, W, H);

      // 2b. Sleek Top Video Progress Bar (high-retention Shorts polish)
      if (overlaySpec.videoProgress !== undefined) {
        const vp = Math.max(0, Math.min(1, overlaySpec.videoProgress));
        ctx.fillStyle = "rgba(255,255,255,0.16)";
        ctx.fillRect(0, 0, W, 8);
        ctx.fillStyle = "#f5b82e";
        ctx.fillRect(0, 0, W * vp, 8);
      }

      // 3. Top-right channel watermark
      if (overlaySpec.watermark) {
        ctx.save();
        ctx.font = "700 22px Inter, Segoe UI, Arial, sans-serif";
        const wmTxt = String(overlaySpec.watermark);
        const tw = ctx.measureText(wmTxt).width;
        const bx = W - tw - 54, by = 38;
        this._drawRoundedRect(ctx, bx, by, tw + 28, 38, 10);
        ctx.fillStyle = "rgba(14,17,28,0.58)";
        ctx.fill();
        ctx.strokeStyle = "rgba(255,255,255,0.18)";
        ctx.lineWidth = 1.5;
        ctx.stroke();
        ctx.fillStyle = "rgba(248,250,252,0.88)";
        ctx.textBaseline = "middle";
        ctx.fillText(wmTxt, bx + 14, by + 19);
        ctx.restore();
      }

      // 4. Editorial Minimalist Top-Left Title Block (Fern / Vox cinema style: 5px accent vertical bar + 2-tier clean typography, ZERO pill boxes!)
      const badges = Array.isArray(overlaySpec.badges) ? overlaySpec.badges : [];
      const shotLocalT = overlaySpec.shotLocalT !== undefined ? overlaySpec.shotLocalT : 1.0;
      const cleanBadges = badges
        .slice(0, 2)
        .map((b) => {
          const raw = typeof b === "string" ? b : (b.text || "");
          return {
            isAlert: raw.startsWith("!") || (typeof b === "object" && b.style === "alert"),
            text: raw.replace(/^[»!]+\s*/, "").trim().toUpperCase(),
          };
        })
        .filter((x) => x.text.length > 0);

      if (cleanBadges.length) {
        const prog = Math.max(0, Math.min(1, shotLocalT / 0.24));
        const ease = 1 - Math.pow(1 - prog, 3);
        const primary = cleanBadges[0];
        const secondary = cleanBadges[1] || null;
        const accentColor = (primary.isAlert || (secondary && secondary.isAlert)) ? "#ef4444" : "#facc15";

        const bx = 62;
        const by = 114;
        const barH = secondary ? 92 : 48;

        ctx.save();
        ctx.globalAlpha = ease;

        // Crisp vertical editorial accent bar (animates top-down)
        ctx.fillStyle = accentColor;
        ctx.fillRect(bx, by, 6, barH * ease);

        const tx = bx + 24 - (1 - ease) * 18;
        ctx.textBaseline = "top";
        ctx.shadowColor = "rgba(0, 0, 0, 0.78)";
        ctx.shadowBlur = 12;
        ctx.shadowOffsetY = 3;

        if (secondary) {
          ctx.font = "800 22px Inter, Segoe UI, Arial, sans-serif";
          ctx.fillStyle = accentColor === "#ef4444" ? "#fca5a5" : "#fde047";
          ctx.fillText(primary.text, tx, by + 2, W * 0.78);
          ctx.font = "900 38px Inter, Segoe UI, Arial, sans-serif";
          ctx.fillStyle = "#ffffff";
          ctx.fillText(secondary.text, tx, by + 40, W * 0.78);
        } else {
          ctx.font = "900 36px Inter, Segoe UI, Arial, sans-serif";
          ctx.fillStyle = "#ffffff";
          ctx.fillText(primary.text, tx, by + 4, W * 0.78);
        }
        ctx.restore();
      }

      // 5. Crisp Karaoke Phrase / Word Caption (~74% height, collision-free scaled layout so active popped words NEVER overlap neighbors!)
      if (overlaySpec.captionTokens && overlaySpec.captionTokens.length) {
        ctx.save();
        const tokens = overlaySpec.captionTokens; // [{text, active, hl}]
        const measureLine = (lnToks, fs) => {
          ctx.font = `900 ${fs}px Inter, Segoe UI, Arial, sans-serif`;
          const gap = Math.max(26, fs * 0.44);
          // Account for 1.08x pop scale + heavy outline + dark pill padding on EVERY word slot so words never collide!
          const slotW = lnToks.map((tk) => {
            const rawW = ctx.measureText(tk.text.toUpperCase()).width;
            const scaleF = tk.active ? 1.08 : 1.02;
            return rawW * scaleF + (tk.active ? 20 : 6);
          });
          const totalW = slotW.reduce((a, b) => a + b, 0) + gap * Math.max(0, lnToks.length - 1);
          return { slotW, gap, totalW };
        };

        let fontSize = 72;
        let lines = [tokens];
        // First try single line down to 54px; if still wide and >=2 words, split into 2 balanced lines!
        while (fontSize > 54) {
          if (measureLine(tokens, fontSize).totalW <= W * 0.88) break;
          fontSize -= 4;
        }
        if (measureLine(tokens, fontSize).totalW > W * 0.88 && tokens.length >= 2) {
          const mid = Math.ceil(tokens.length / 2);
          lines = [tokens.slice(0, mid), tokens.slice(mid)];
          fontSize = 66;
          while (fontSize > 38) {
            const maxLineW = Math.max(...lines.map((ln) => measureLine(ln, fontSize).totalW));
            if (maxLineW <= W * 0.88) break;
            fontSize -= 4;
          }
        } else {
          while (fontSize > 38) {
            if (measureLine(tokens, fontSize).totalW <= W * 0.90) break;
            fontSize -= 4;
          }
        }

        ctx.font = `900 ${fontSize}px Inter, Segoe UI, Arial, sans-serif`;
        ctx.textBaseline = "middle";
        ctx.lineJoin = "round";

        const baseY = H * 0.748;
        const lineStep = fontSize * 1.30;
        lines.forEach((lnTokens, lIdx) => {
          const { slotW, gap, totalW } = measureLine(lnTokens, fontSize);
          let curX = (W - totalW) / 2;
          const y = baseY + (lIdx - (lines.length - 1) / 2) * lineStep;

          lnTokens.forEach((tk, idx) => {
            const up = tk.text.toUpperCase();
            const isPop = !!tk.active;
            const rawW = ctx.measureText(up).width;
            const cx = curX + slotW[idx] / 2;

            ctx.save();
            ctx.translate(cx, y);
            if (isPop) ctx.scale(1.08, 1.08);

            if (isPop) {
              this._drawRoundedRect(ctx, -rawW / 2 - 12, -fontSize * 0.56, rawW + 24, fontSize * 1.12, 13);
              ctx.fillStyle = "rgba(15, 23, 42, 0.65)";
              ctx.fill();
            }

            ctx.textAlign = "center";
            ctx.strokeStyle = "rgba(0,0,0,0.70)";
            ctx.lineWidth = Math.max(9, fontSize * 0.19);
            ctx.strokeText(up, 3, 5);

            ctx.strokeStyle = "#0b0e1e";
            ctx.lineWidth = Math.max(8, fontSize * 0.16);
            ctx.strokeText(up, 0, 0);

            ctx.fillStyle = (tk.hl || tk.active) ? "#facc15" : "#ffffff";
            ctx.fillText(up, 0, 0);
            ctx.restore();
            curX += slotW[idx] + gap;
          });
        });
        ctx.restore();
      }

      // 6. Optional Last-3-Second Bottom-Right Safe-Zone CTA
      if (overlaySpec.showOutroCta) {
        ctx.save();
        const cw = 330, ch = 76;
        const cx = W - cw - 32, cy = H - ch - 42;
        this._drawRoundedRect(ctx, cx, cy, cw, ch, 16);
        ctx.fillStyle = "rgba(18, 20, 34, 0.94)";
        ctx.fill();
        ctx.strokeStyle = "#f5b82e";
        ctx.lineWidth = 2.5;
        ctx.stroke();

        this._drawRoundedRect(ctx, cx + 14, cy + 14, 110, 34, 8);
        ctx.fillStyle = "#f8eed3"; ctx.fill();
        ctx.fillStyle = "#111827";
        ctx.font = "800 20px Inter, Segoe UI, Arial, sans-serif";
        ctx.textBaseline = "middle";
        ctx.fillText("👍 LIKE", cx + 30, cy + 32);

        this._drawRoundedRect(ctx, cx + 136, cy + 14, 180, 34, 8);
        ctx.fillStyle = "#dc2626"; ctx.fill();
        ctx.fillStyle = "#ffffff";
        ctx.fillText("SUBSCRIBE 🔔", cx + 152, cy + 32);

        ctx.fillStyle = "#f5b82e";
        ctx.font = "700 17px Inter, Segoe UI, Arial, sans-serif";
        ctx.fillText("@" + String(overlaySpec.watermark || "Doyanbelajar1").replace(/^@/, ""), cx + 104, cy + 62);
        ctx.restore();
      }

      // 7. Micro shot-cut transition flash/fade (0.10s subtle polish between cuts)
      if (overlaySpec.shotLocalT !== undefined && overlaySpec.shotLocalT < 0.10) {
        const a = (1 - overlaySpec.shotLocalT / 0.10) * 0.22;
        ctx.fillStyle = `rgba(10, 14, 28, ${a.toFixed(3)})`;
        ctx.fillRect(0, 0, W, H);
      }
    }

    composeFrame(t, overlaySpec = {}) {
      if (!this._layoutFinalized) this.finalizeLayout();
      if (this._animatedChars && this._animatedChars.length) {
        for (const fn of this._animatedChars) fn(t);
      }
      this._enforceFloorClamp();
      this._drawBackground(t);
      this.renderer.render(this.scene, this.camera);
      this._drawOverlays(overlaySpec);

      const glEl = this.renderer.domElement;
      this.outCtx.clearRect(0, 0, this.W, this.H);
      this.outCtx.drawImage(this.bgCanvas, 0, 0);
      this.outCtx.drawImage(glEl, 0, 0, glEl.width, glEl.height, 0, 0, this.W, this.H);
      this.outCtx.drawImage(this.hudCanvas, 0, 0);
      return this.outCanvas;
    }
  }

  window.DioramaStage = DioramaStage;
})();
