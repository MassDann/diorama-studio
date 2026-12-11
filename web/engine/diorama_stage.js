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
    ctx.fillStyle = opts.ocean || "#15589c";
    ctx.fillRect(0, 0, w, h);
    if (opts.grid) {
      ctx.strokeStyle = "rgba(255,255,255,0.10)";
      ctx.lineWidth = Math.max(1, w * 0.0015);
      for (let lon = -150; lon <= 180; lon += 30) {
        const x = ((lon + 180) / 360) * w;
        ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
      }
      for (let lat = -60; lat <= 60; lat += 30) {
        const y = ((90 - lat) / 180) * h;
        ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
      }
      // Equator highlight
      ctx.strokeStyle = "rgba(245,184,46,0.35)";
      ctx.beginPath(); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke();
    }
    ctx.fillStyle = opts.land || "#44b77b";
    for (const poly of CONTINENTS) {
      ctx.beginPath();
      poly.forEach(([lon, lat], i) => {
        const x = ((lon + 180) / 360) * w;
        const y = ((90 - lat) / 180) * h;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.closePath();
      ctx.fill();
    }
    // Polar caps
    ctx.fillStyle = "rgba(236,246,255,0.82)";
    ctx.fillRect(0, 0, w, h * 0.055);
    ctx.fillRect(0, h * 0.93, w, h * 0.07);
  }

  let _earthTexCache = null;
  function getEarthTexture() {
    if (_earthTexCache) return _earthTexCache;
    const c = document.createElement("canvas");
    c.width = 1024; c.height = 512;
    const ctx = c.getContext("2d");
    drawWorldContinents(ctx, 1024, 512, { ocean: "#1964b0", land: "#48c282", grid: true });
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    _earthTexCache = tex;
    return tex;
  }

  let _mapTexCache = null;
  function getFlatMapTexture() {
    if (_mapTexCache) return _mapTexCache;
    const c = document.createElement("canvas");
    c.width = 1024; c.height = 540;
    const ctx = c.getContext("2d");
    drawWorldContinents(ctx, 1024, 540, { ocean: "#0f2c52", land: "#2d8a64", grid: true });
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    _mapTexCache = tex;
    return tex;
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
    constructor(width = 1080, height = 1920) {
      this.W = width;
      this.H = height;

      this.bgCanvas = document.createElement("canvas");
      this.bgCanvas.width = width; this.bgCanvas.height = height;
      this.bgCtx = this.bgCanvas.getContext("2d");

      this.renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: true });
      this.renderer.setSize(width, height, false);
      this.renderer.setPixelRatio(1);
      this.renderer.shadowMap.enabled = true;
      this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      this.renderer.outputColorSpace = THREE.SRGBColorSpace;
      this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
      this.renderer.toneMappingExposure = 1.08;

      this.hudCanvas = document.createElement("canvas");
      this.hudCanvas.width = width; this.hudCanvas.height = height;
      this.hudCtx = this.hudCanvas.getContext("2d");

      this.outCanvas = document.createElement("canvas");
      this.outCanvas.width = width; this.outCanvas.height = height;
      this.outCtx = this.outCanvas.getContext("2d");

      this.resetScene();
    }

    resetScene() {
      if (this.scene) {
        this.scene.traverse((o) => {
          if (o.geometry) o.geometry.dispose();
        });
      }
      this.scene = new THREE.Scene();
      // Portrait 9:16 needs wider vertical FOV (52 deg) so globes, maps & aircraft fit cleanly with breathing room
      this.camera = new THREE.PerspectiveCamera(52, this.W / this.H, 0.1, 300);
      this.camera.position.set(0, 2.4, 9.2);
      this.camera.lookAt(0, 1.2, 0);

      this.hudCallbacks = [];
      this.bgSpec = { top: "#0b1326", mid: "#17294a", bot: "#2a3f66", stars: false, sunGlow: null };

      // Kid-friendly bright, warm studio lighting (Pixar/Kurzgesagt vibrant bounce + soft shadows)
      this.hemiLight = new THREE.HemisphereLight(0xf0f9ff, 0x475569, 1.35);
      this.scene.add(this.hemiLight);

      this.keyLight = new THREE.DirectionalLight(0xfff7e6, 2.25);
      this.keyLight.position.set(6, 11, 8);
      this.keyLight.castShadow = true;
      this.keyLight.shadow.mapSize.set(512, 512);
      this.keyLight.shadow.camera.near = 0.5;
      this.keyLight.shadow.camera.far = 45;
      const d = 10;
      this.keyLight.shadow.camera.left = -d;
      this.keyLight.shadow.camera.right = d;
      this.keyLight.shadow.camera.top = d;
      this.keyLight.shadow.camera.bottom = -d;
      this.keyLight.shadow.bias = -0.0005;
      this.scene.add(this.keyLight);

      this.rimLight = new THREE.DirectionalLight(0x93c5fd, 0.95);
      this.rimLight.position.set(-6, 5, -6);
      this.scene.add(this.rimLight);

      this.fillLight = new THREE.DirectionalLight(0xfde68a, 0.55);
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
      return new THREE.MeshStandardMaterial({
        color: new THREE.Color(color),
        roughness: opts.roughness !== undefined ? opts.roughness : 0.46,
        metalness: opts.metalness !== undefined ? opts.metalness : 0.08,
        transparent: opts.opacity !== undefined && opts.opacity < 1,
        opacity: opts.opacity !== undefined ? opts.opacity : 1,
        flatShading: !!opts.flat,
      });
    }

    glowMat(color, intensity = 1.4, opacity = 1.0) {
      const c = new THREE.Color(color);
      return new THREE.MeshStandardMaterial({
        color: c,
        emissive: c,
        emissiveIntensity: intensity,
        roughness: 0.25,
        transparent: opacity < 1.0,
        opacity,
      });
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
      const grp = new THREE.Group();
      const trunkM = this.mat("#5c3d2e", { roughness: 0.8 });
      const leaf1 = this.mat("#1f6f4a", { roughness: 0.65 });
      const leaf2 = this.mat("#28865a", { roughness: 0.65 });
      for (const [x, z, sc = 1] of positions) {
        const tr = new THREE.Group();
        const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.12, 0.55, 12), trunkM);
        trunk.position.y = 0.27;
        tr.add(trunk);
        const c1 = new THREE.Mesh(new THREE.ConeGeometry(0.52, 1.05, 16), leaf1);
        c1.position.y = 0.9; c1.castShadow = true;
        const c2 = new THREE.Mesh(new THREE.ConeGeometry(0.40, 0.88, 16), leaf2);
        c2.position.y = 1.42; c2.castShadow = true;
        tr.add(c1, c2);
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
      const env = new THREE.Group();

      if (type === "airport") {
        this.setSky(
          opts.dusk ? "#2c316b" : "#2563eb",
          opts.dusk ? "#815487" : "#60a5fa",
          opts.dusk ? "#fbbf77" : "#dbeafe",
          { sunGlow: { x: 0.78, y: 0.24, r: 300, color: opts.dusk ? "rgba(255,190,105,0.48)" : "rgba(255,244,180,0.45)" } }
        );
        // Outfield vibrant cartoon grass
        const grass = new THREE.Mesh(new THREE.PlaneGeometry(90, 90), this.mat(opts.dusk ? "#2f6b47" : "#34a853", { roughness: 0.85 }));
        grass.rotation.x = -Math.PI / 2;
        grass.receiveShadow = true;
        env.add(grass);

        // Asphalt Runway + Taxiway apron
        const rwy = new THREE.Mesh(new THREE.BoxGeometry(7.2, 0.06, 56), this.mat("#232730", { roughness: 0.78 }));
        rwy.position.set(0, 0.03, -4);
        rwy.receiveShadow = true;
        env.add(rwy);

        // White centerline dashes + threshold markings + amber/green edge lights
        const dashMat = this.mat("#f1f5f9");
        const edgeGlow = this.glowMat("#fbbf24", 1.8);
        for (let z = -24; z <= 14; z += 3.2) {
          const dash = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.075, 1.5), dashMat);
          dash.position.set(0, 0.036, z);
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
        radar.rotation.y = t * 2.2;
        env.add(towerShaft, cab, cabRoof, radar);

        // Distant hills & pine trees
        for (const [hx, hz, hr] of [[-10, -20, 4.5], [0, -23, 5.8], [10, -21, 4.8]]) {
          const hill = new THREE.Mesh(new THREE.SphereGeometry(hr, 24, 16), this.mat(opts.dusk ? "#1f352e" : "#275b42", { roughness: 0.9 }));
          hill.scale.set(1.6, 0.55, 0.8);
          hill.position.set(hx, -0.4, hz);
          env.add(hill);
        }
        this.addTrees([[-6.2, -8.5, 0.95], [-7.4, -5.0, 1.1], [5.8, -9.2, 1.0], [6.8, -5.5, 0.9], [5.4, -11.5, 1.15]]);
        this.addClouds(5, 6.2, 18, t);
      } else if (type === "deep_space" || type === "globe_space") {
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
        this.addTrees([[-4.4, -5.5, 1.0], [-5.2, -3.2, 1.15]]);
      } else {
        // Default: Bright, friendly Science / Playful Learning Diorama Stage
        this.setSky("#132347", "#1e3a6e", "#2e5494", {
          stars: false,
          sunGlow: { x: 0.5, y: 0.42, r: 460, color: "rgba(125,211,252,0.28)" },
        });
        const floor = new THREE.Mesh(new THREE.CylinderGeometry(14, 14, 0.16, 48), this.mat("#1e2d4d", { roughness: 0.65 }));
        floor.position.y = -0.08;
        floor.receiveShadow = true;
        env.add(floor);

        const ring1 = new THREE.Mesh(new THREE.RingGeometry(2.35, 2.43, 64), this.glowMat("#38bdf8", 1.1));
        ring1.rotation.x = -Math.PI / 2;
        ring1.position.y = 0.005;
        const ring2 = new THREE.Mesh(new THREE.RingGeometry(3.8, 3.86, 64), this.glowMat("#f5b82e", 0.55));
        ring2.rotation.x = -Math.PI / 2;
        ring2.position.y = 0.004;
        env.add(ring1, ring2);
      }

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

    // Glowing Kid-Friendly 3D Sun with rotating solar flare rays
    addSun(opts = {}) {
      const r = opts.radius || 1.15;
      const grp = new THREE.Group();
      const core = new THREE.Mesh(new THREE.SphereGeometry(r, 32, 24), this.glowMat("#fde047", 1.5));
      const halo = new THREE.Mesh(new THREE.SphereGeometry(r * 1.24, 24, 18), this.glowMat("#fb923c", 0.9, 0.28));
      grp.add(core, halo);
      const rays = new THREE.Group();
      const rayM = this.glowMat("#facc15", 1.2);
      for (let i = 0; i < 12; i++) {
        const a = (i / 12) * Math.PI * 2;
        const cone = new THREE.Mesh(new THREE.ConeGeometry(r * 0.18, r * 0.52, 12), rayM);
        cone.position.set(Math.cos(a) * (r * 1.25), Math.sin(a) * (r * 1.25), 0);
        cone.rotation.z = a - Math.PI / 2;
        rays.add(cone);
      }
      grp.add(rays);
      this._animatedChars.push((timeS) => {
        rays.rotation.z = timeS * 0.45;
        const s = 1.0 + Math.sin(timeS * 3.0) * 0.04;
        halo.scale.setScalar(s);
      });
      grp.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 1.75, opts.z || 0);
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
      this.scene.add(grp);
      return grp;
    }

    // Floating cheerful 3D sparkles/particles for depth & lively feel
    addSparkles(count = 24, color = "#fde047") {
      const grp = new THREE.Group();
      const mat = this.glowMat(color, 1.3);
      const items = [];
      for (let i = 0; i < count; i++) {
        const s = new THREE.Mesh(new THREE.OctahedronGeometry(0.055 + (i % 3) * 0.025, 0), mat);
        const bx = ((Math.sin(i * 17.3) * 43758.5) % 1 + 1) % 1 * 6.4 - 3.2;
        const by = ((Math.sin(i * 31.7) * 24634.6) % 1 + 1) % 1 * 3.8 + 0.3;
        const bz = ((Math.sin(i * 49.1) * 13579.2) % 1 + 1) % 1 * 4.0 - 2.4;
        s.position.set(bx, by, bz);
        grp.add(s);
        items.push({ s, by, phase: i * 0.7 });
      }
      this._animatedChars.push((timeS) => {
        for (const it of items) {
          it.s.position.y = it.by + Math.sin(timeS * 2.2 + it.phase) * 0.18;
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

    // Detailed Commercial Airliner (fuselage, windows, swept wings, winglets, spinning turbofans, tail)
    addAirliner(opts = {}) {
      const jet = new THREE.Group();
      const white = this.mat("#f8fafc", { roughness: 0.35 });
      const navy = this.mat("#1e3a8a", { roughness: 0.4 });
      const red = this.mat("#ef4444", { roughness: 0.4 });
      const dark = this.mat("#0f172a", { roughness: 0.25 });
      const chrome = this.mat("#cbd5e1", { metalness: 0.5, roughness: 0.25 });

      // Fuselage + Nose + Tailcone (-Z forward)
      const body = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.36, 2.8, 24), white);
      body.rotation.x = Math.PI / 2;
      const nose = new THREE.Mesh(new THREE.SphereGeometry(0.36, 24, 18), white);
      nose.scale.set(1, 0.95, 1.35);
      nose.position.z = -1.4;
      const tailCone = new THREE.Mesh(new THREE.ConeGeometry(0.36, 1.05, 24), white);
      tailCone.rotation.x = Math.PI / 2;
      tailCone.position.z = 1.92;
      const cockpit = this.roundedBox(0.46, 0.16, 0.36, 0.04, "#0f172a");
      cockpit.position.set(0, 0.15, -1.62);
      jet.add(body, nose, tailCone, cockpit);

      // Cheatline stripe & cabin windows
      const stripe = new THREE.Mesh(new THREE.BoxGeometry(0.74, 0.07, 2.75), navy);
      stripe.position.y = 0.02;
      jet.add(stripe);

      // Swept Main Wings + Red Winglets
      for (const s of [-1, 1]) {
        const wing = this.roundedBox(1.85, 0.07, 0.62, 0.025, "#e2e8f0");
        wing.position.set(s * 1.12, -0.06, 0.08);
        wing.rotation.y = s * -0.24;
        wing.rotation.z = s * 0.05;
        const winglet = this.roundedBox(0.07, 0.32, 0.26, 0.02, "#ef4444");
        winglet.position.set(s * 2.0, 0.08, 0.30);
        jet.add(wing, winglet);

        // Under-wing Turbofan Nacelle + Spinning Fan
        const nac = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.16, 0.62, 20), navy);
        nac.rotation.x = Math.PI / 2;
        nac.position.set(s * 0.85, -0.25, -0.10);
        const lip = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.026, 10, 20), chrome);
        lip.position.set(s * 0.85, -0.25, -0.41);
        const spinner = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.14, 14), red);
        spinner.rotation.x = -Math.PI / 2;
        spinner.position.set(s * 0.85, -0.25, -0.42);
        jet.add(nac, lip, spinner);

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

      if (opts.gearDown) {
        for (const [gx, gz] of [[0, -1.25], [-0.45, 0.15], [0.45, 0.15]]) {
          const strut = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.38, 10), chrome);
          strut.position.set(gx, -0.42, gz);
          const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.08, 16), dark);
          wheel.rotation.z = Math.PI / 2;
          wheel.position.set(gx, -0.60, gz);
          jet.add(strut, wheel);
        }
      }

      jet.position.set(opts.x || 0, opts.y !== undefined ? opts.y : 0.69, opts.z || 0);
      if (opts.rotY !== undefined) jet.rotation.y = opts.rotY;
      if (opts.pitch !== undefined) jet.rotation.x = opts.pitch;
      if (opts.roll !== undefined) jet.rotation.z = opts.roll;
      jet.scale.setScalar(opts.scale || 1.0);
      if (opts.addToScene !== false) this.scene.add(jet);
      return jet;
    }

    // Classic Roblox R6/R15 Blocky Avatar (iconic beveled cylinder head, crisp Roblox face texture, blocky torso/arms/legs + shoulder studs)
    addCharacter(opts = {}) {
      const role = (opts.role || "astronaut").toLowerCase();
      const t = opts.t || 0;
      const pose = opts.pose || "talk";
      const ch = new THREE.Group();

      // Authentic Roblox-style color schemes per role (head skin, blocky shirt, pants, accent)
      const palette = {
        astronaut: { head: "#f5cd30", torso: "#f8fafc", arms: "#f8fafc", legs: "#334155", accent: "#f97316", hat: "#e2e8f0" },
        pilot:     { head: "#f5cd30", torso: "#1e3a8a", arms: "#1e3a8a", legs: "#0f172a", accent: "#facc15", hat: "#1e293b" },
        mechanic:  { head: "#f5cd30", torso: "#0284c7", arms: "#f5cd30", legs: "#1e293b", accent: "#facc15", hat: "#facc15" },
        scientist: { head: "#f5cd30", torso: "#f1f5f9", arms: "#f1f5f9", legs: "#334155", accent: "#38bdf8", hat: "#0f172a" },
      }[role] || { head: "#f5cd30", torso: "#2563eb", arms: "#f5cd30", legs: "#22c55e", accent: "#facc15", hat: "#ef4444" };

      const plastic = (col, rough = 0.34) => this.mat(col, { roughness: rough, metalness: 0.04 });

      // Crisp Roblox face canvas decal (clean classic eyes + confident smirk/smile, zero baby blush)
      const makeRobloxFace = () => {
        const fc = document.createElement("canvas");
        fc.width = 256; fc.height = 256;
        const fctx = fc.getContext("2d");
        fctx.fillStyle = palette.head;
        fctx.fillRect(0, 0, 256, 256);
        // Classic oval Roblox eyes (slightly tilted confident look)
        fctx.fillStyle = "#111827";
        for (const ex of [92, 164]) {
          fctx.beginPath();
          fctx.ellipse(ex, 110, 12, 18, 0, 0, Math.PI * 2);
          fctx.fill();
          // Tiny crisp highlight
          fctx.fillStyle = "#ffffff";
          fctx.beginPath();
          fctx.arc(ex - 4, 102, 4, 0, Math.PI * 2);
          fctx.fill();
          fctx.fillStyle = "#111827";
        }
        // Subtle eyebrows for expression
        fctx.strokeStyle = "#1f2937";
        fctx.lineWidth = 6;
        fctx.lineCap = "round";
        fctx.beginPath(); fctx.moveTo(74, 82); fctx.quadraticCurveTo(92, 74, 108, 82); fctx.stroke();
        fctx.beginPath(); fctx.moveTo(148, 82); fctx.quadraticCurveTo(164, 74, 182, 82); fctx.stroke();
        // Iconic Roblox confident smile
        fctx.lineWidth = 9;
        fctx.beginPath();
        fctx.arc(128, 134, 34, 0.18 * Math.PI, 0.82 * Math.PI);
        fctx.stroke();
        const tex = new THREE.CanvasTexture(fc);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      };

      // Soft contact shadow
      const sh = new THREE.Mesh(
        new THREE.CircleGeometry(0.50, 24),
        new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.30 })
      );
      sh.rotation.x = -Math.PI / 2;
      sh.position.y = 0.01;
      ch.add(sh);

      const bodyWrap = new THREE.Group();
      ch.add(bodyWrap);

      // --- 1. ICONIC ROBLOX CYLINDER HEAD (with rounded top/bottom caps + face decal) ---
      const headWrap = new THREE.Group();
      headWrap.position.y = 1.56;
      bodyWrap.add(headWrap);

      const headCyl = new THREE.Mesh(
        new THREE.CylinderGeometry(0.27, 0.27, 0.34, 28),
        plastic(palette.head, 0.32)
      );
      headCyl.castShadow = true;
      const headCapTop = new THREE.Mesh(new THREE.SphereGeometry(0.27, 24, 14, 0, Math.PI * 2, 0, Math.PI * 0.5), plastic(palette.head, 0.32));
      headCapTop.scale.y = 0.32;
      headCapTop.position.y = 0.17;
      const headCapBot = new THREE.Mesh(new THREE.SphereGeometry(0.27, 24, 14, 0, Math.PI * 2, Math.PI * 0.5, Math.PI * 0.5), plastic(palette.head, 0.32));
      headCapBot.scale.y = 0.28;
      headCapBot.position.y = -0.17;
      const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.12, 16), plastic(palette.head, 0.36));
      neck.position.y = -0.22;
      headWrap.add(headCyl, headCapTop, headCapBot, neck);

      // Curved front face plane hugging cylinder
      const facePlane = new THREE.Mesh(
        new THREE.CylinderGeometry(0.274, 0.274, 0.32, 20, 1, true, -Math.PI * 0.36, Math.PI * 0.72),
        new THREE.MeshStandardMaterial({ map: makeRobloxFace(), roughness: 0.32, metalness: 0.02 })
      );
      headWrap.add(facePlane);

      // Role-specific Roblox Hat / Accessories
      if (role === "astronaut") {
        // Glass space helmet cube-dome over classic Roblox head (so face is still visible inside!)
        const visorBox = this.roundedBox(0.68, 0.62, 0.64, 0.14, "#93c5fd", { opacity: 0.36, roughness: 0.12 });
        visorBox.position.y = 0.02;
        const rim = new THREE.Mesh(new THREE.TorusGeometry(0.28, 0.045, 10, 24), plastic(palette.accent));
        rim.rotation.x = Math.PI / 2;
        rim.position.y = -0.22;
        const antenna = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.26, 8), plastic("#cbd5e1"));
        antenna.position.set(0.32, 0.26, -0.05);
        const tip = new THREE.Mesh(new THREE.SphereGeometry(0.045, 10, 8), this.glowMat("#facc15", 1.5));
        tip.position.set(0.32, 0.40, -0.05);
        headWrap.add(visorBox, rim, antenna, tip);
      } else if (role === "pilot") {
        // Classic blocky Roblox Captain Hat + Gold Emblem
        const capCrown = this.roundedBox(0.60, 0.18, 0.58, 0.04, palette.hat);
        capCrown.position.y = 0.28;
        const capBand = this.roundedBox(0.56, 0.06, 0.55, 0.02, palette.accent);
        capBand.position.y = 0.19;
        const capVisor = this.roundedBox(0.46, 0.04, 0.24, 0.015, "#0f172a");
        capVisor.position.set(0, 0.17, 0.30);
        headWrap.add(capCrown, capBand, capVisor);
      } else if (role === "mechanic") {
        // Roblox Yellow Construction Hardhat
        const hardHat = new THREE.Mesh(new THREE.SphereGeometry(0.31, 22, 14, 0, Math.PI * 2, 0, Math.PI * 0.52), plastic(palette.hat, 0.28));
        hardHat.position.y = 0.12;
        const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.04, 24), plastic(palette.hat, 0.28));
        brim.position.y = 0.13;
        headWrap.add(hardHat, brim);
      } else {
        // Blocky Scientist Hair + Cool Glasses
        const hairTop = this.roundedBox(0.58, 0.16, 0.56, 0.05, "#3b2314");
        hairTop.position.set(0, 0.26, -0.02);
        const hairBack = this.roundedBox(0.56, 0.28, 0.14, 0.04, "#3b2314");
        hairBack.position.set(0, 0.10, -0.24);
        for (const gx of [-0.10, 0.10]) {
          const lens = this.roundedBox(0.14, 0.10, 0.04, 0.02, "#38bdf8", { opacity: 0.45 });
          lens.position.set(gx, 0.02, 0.29);
          const frame = new THREE.Mesh(new THREE.BoxGeometry(0.155, 0.115, 0.02), plastic("#0f172a"));
          frame.position.set(gx, 0.02, 0.285);
          headWrap.add(frame, lens);
        }
        headWrap.add(hairTop, hairBack);
      }

      // --- 2. BLOCKY ROBLOX TORSO (2x2x1 proportion) + LOGO/TIE/BACKPACK ---
      const torso = this.roundedBox(0.68, 0.68, 0.36, 0.035, palette.torso, { roughness: 0.34 });
      torso.position.y = 0.98;
      bodyWrap.add(torso);

      // Iconic Roblox circular studs on top of torso shoulders
      for (const sx of [-0.22, 0.22]) {
        const stud = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.065, 0.035, 14), plastic(palette.torso, 0.30));
        stud.position.set(sx, 1.335, 0);
        bodyWrap.add(stud);
      }

      if (role === "astronaut") {
        // Blocky Space Jetpack
        const pack = this.roundedBox(0.52, 0.56, 0.24, 0.04, "#cbd5e1");
        pack.position.set(0, 1.00, -0.28);
        const chestBox = this.roundedBox(0.32, 0.22, 0.06, 0.02, "#1e293b");
        chestBox.position.set(0, 1.02, 0.19);
        const btn1 = this.roundedBox(0.08, 0.08, 0.03, 0.01, "#ef4444");
        btn1.position.set(-0.07, 1.02, 0.22);
        const btn2 = this.roundedBox(0.08, 0.08, 0.03, 0.01, "#22c55e");
        btn2.position.set(0.07, 1.02, 0.22);
        bodyWrap.add(pack, chestBox, btn1, btn2);
      } else {
        // Crisp blocky tie / vest stripe / badge
        const tie = this.roundedBox(0.11, 0.42, 0.04, 0.015, palette.accent);
        tie.position.set(0, 1.00, 0.19);
        const belt = this.roundedBox(0.70, 0.09, 0.38, 0.02, "#0f172a");
        belt.position.y = 0.68;
        const buckle = this.roundedBox(0.14, 0.09, 0.04, 0.015, "#facc15");
        buckle.position.set(0, 0.68, 0.195);
        bodyWrap.add(tie, belt, buckle);
      }

      // --- 3. BLOCKY ROBLOX ARMS (1x2x1 rectangular blocks pivoting from shoulders) ---
      const armL = new THREE.Group(); armL.position.set(-0.49, 1.24, 0);
      const armR = new THREE.Group(); armR.position.set(0.49, 1.24, 0);
      for (const grp of [armL, armR]) {
        const limb = this.roundedBox(0.28, 0.66, 0.30, 0.032, palette.arms, { roughness: 0.34 });
        limb.position.y = -0.26;
        // Top shoulder stud
        const aStud = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.03, 14), plastic(palette.arms, 0.30));
        aStud.position.y = 0.085;
        // Sleeve cuff if shirt != yellow skin
        if (palette.arms !== palette.head) {
          const handBlk = this.roundedBox(0.285, 0.18, 0.305, 0.03, role === "astronaut" ? "#e2e8f0" : palette.head);
          handBlk.position.y = -0.50;
          grp.add(handBlk);
        }
        grp.add(limb, aStud);
      }
      bodyWrap.add(armL, armR);

      // --- 4. BLOCKY ROBLOX LEGS (classic paired rectangular blocks) ---
      const legs = [];
      for (const [lx, phase] of [[-0.175, 0], [0.175, Math.PI]]) {
        const legG = new THREE.Group();
        legG.position.set(lx, 0.62, 0);
        const leg = this.roundedBox(0.32, 0.62, 0.34, 0.032, palette.legs, { roughness: 0.36 });
        leg.position.y = -0.31;
        const shoe = this.roundedBox(0.33, 0.14, 0.36, 0.025, "#0f172a");
        shoe.position.set(0, -0.55, 0.01);
        legG.add(leg, shoe);
        bodyWrap.add(legG);
        legs.push({ legG, phase });
      }

      // --- 5. SIGNATURE ROBLOX AVATAR ANIMATION (snappy R6 swing, jump, point, float) ---
      const applyPose = (timeS) => {
        const idleBob = Math.abs(Math.sin(timeS * 3.4)) * 0.04;
        bodyWrap.position.y = pose === "float" ? (0.35 + Math.sin(timeS * 2.2) * 0.14) : idleBob;
        headWrap.rotation.y = Math.sin(timeS * 2.1) * 0.14;
        headWrap.rotation.z = Math.sin(timeS * 1.7) * 0.05;

        if (pose === "point") {
          armR.rotation.x = -1.45 + Math.sin(timeS * 3.6) * 0.12;
          armR.rotation.z = 0.25;
          armL.rotation.x = Math.sin(timeS * 2.4) * 0.15;
          armL.rotation.z = -0.08;
        } else if (pose === "wave") {
          armR.rotation.z = 2.65 + Math.sin(timeS * 7.2) * 0.28;
          armR.rotation.x = -0.15;
          armL.rotation.z = -0.10;
        } else if (pose === "float") {
          armL.rotation.z = -0.85 + Math.sin(timeS * 2.3) * 0.18;
          armR.rotation.z = 0.85 - Math.sin(timeS * 2.3) * 0.18;
          for (const { legG, phase } of legs) legG.rotation.x = Math.sin(timeS * 2.6 + phase) * 0.22;
          sh.visible = false;
        } else if (pose === "walk") {
          armL.rotation.x = Math.sin(timeS * 6.0 + Math.PI) * 0.65;
          armR.rotation.x = Math.sin(timeS * 6.0) * 0.65;
          for (const { legG, phase } of legs) legG.rotation.x = Math.sin(timeS * 6.0 + phase) * 0.65;
        } else {
          // Confident Roblox talk/explain gesture
          armL.rotation.x = -0.25 + Math.sin(timeS * 3.8) * 0.26;
          armR.rotation.x = -0.35 - Math.sin(timeS * 3.8) * 0.30;
          armL.rotation.z = -0.12;
          armR.rotation.z = 0.12;
        }
      };
      applyPose(t);
      this._animatedChars.push(applyPose);

      ch.position.x = opts.x || 0;
      ch.position.y += opts.y || 0;
      ch.position.z = opts.z || 0;
      ch.rotation.y = (opts.rotY !== undefined ? opts.rotY : 0) * DEG;
      ch.scale.setScalar(opts.scale || 1.0);
      this.scene.add(ch);
      return ch;
    }

    // 3D Glowing Vector / Flow Arrow
    addArrow3D(fromArr, toArr, color = "#f5b82e", radius = 0.04) {
      const a = new THREE.Vector3(...fromArr);
      const b = new THREE.Vector3(...toArr);
      const dir = b.clone().sub(a);
      const len = Math.max(0.2, dir.length());
      const grp = new THREE.Group();
      const mat = this.glowMat(color, 1.3);
      const shaftLen = Math.max(0.08, len - 0.28);
      const shaft = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, shaftLen, 14), mat);
      shaft.position.y = shaftLen / 2;
      const head = new THREE.Mesh(new THREE.ConeGeometry(radius * 2.6, 0.28, 16), mat);
      head.position.y = shaftLen + 0.14;
      grp.add(shaft, head);
      grp.position.copy(a);
      grp.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
      this.scene.add(grp);
      return grp;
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

      // 2. Subtle corner vignette
      const vg = ctx.createRadialGradient(W * 0.5, H * 0.5, H * 0.36, W * 0.5, H * 0.5, H * 0.65);
      vg.addColorStop(0, "rgba(0,0,0,0)");
      vg.addColorStop(1, "rgba(5,7,14,0.34)");
      ctx.fillStyle = vg;
      ctx.fillRect(0, 0, W, H);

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

      // 4. Top-Left Stacked Badges (wertTlCB3X0 dark slate & alert red pills: » LABEL / ! ALERT)
      const badges = Array.isArray(overlaySpec.badges) ? overlaySpec.badges : [];
      let curY = 128;
      for (const b of badges.slice(0, 3)) {
        const raw = typeof b === "string" ? b : (b.text || "");
        if (!raw) continue;
        const isAlert = raw.startsWith("!") || (typeof b === "object" && b.style === "alert");
        const clean = raw.replace(/^[»!]+\s*/, "").trim().toUpperCase();
        const prefix = isAlert ? "! " : "» ";

        ctx.save();
        ctx.font = "800 27px Inter, Segoe UI, Arial, sans-serif";
        const fullTxt = prefix + clean;
        const tw = Math.min(W * 0.84, ctx.measureText(fullTxt).width);
        const pw = tw + 42, ph = 54;
        const bx = 56;

        // Soft drop shadow
        this._drawRoundedRect(ctx, bx, curY + 4, pw, ph, 13);
        ctx.fillStyle = "rgba(0,0,0,0.38)";
        ctx.fill();

        this._drawRoundedRect(ctx, bx, curY, pw, ph, 13);
        ctx.fillStyle = isAlert ? "#c92a2a" : "rgba(22, 24, 44, 0.92)";
        ctx.fill();
        ctx.strokeStyle = isAlert ? "rgba(255,200,200,0.35)" : "rgba(245, 184, 46, 0.35)";
        ctx.lineWidth = 2;
        ctx.stroke();

        ctx.textBaseline = "middle";
        const pWidth = ctx.measureText(prefix).width;
        ctx.fillStyle = isAlert ? "#fde047" : "#f5b82e";
        ctx.fillText(prefix, bx + 20, curY + ph / 2 + 1);
        ctx.fillStyle = "#ffffff";
        ctx.fillText(clean, bx + 20 + pWidth, curY + ph / 2 + 1, W * 0.84 - pWidth);
        ctx.restore();
        curY += ph + 14;
      }

      // 5. Crisp Karaoke Phrase / Word Caption (~74% height, UPPERCASE bold + amber highlight)
      if (overlaySpec.captionTokens && overlaySpec.captionTokens.length) {
        ctx.save();
        let fontSize = 74;
        const tokens = overlaySpec.captionTokens; // [{text, active, hl}]
        const fullLine = tokens.map((t) => t.text.toUpperCase()).join(" ");
        while (fontSize > 42) {
          ctx.font = `900 ${fontSize}px Inter, Segoe UI, Arial, sans-serif`;
          if (ctx.measureText(fullLine).width <= W * 0.88) break;
          fontSize -= 4;
        }
        ctx.font = `900 ${fontSize}px Inter, Segoe UI, Arial, sans-serif`;
        ctx.textBaseline = "middle";
        ctx.lineJoin = "round";

        // Split into max 2 balanced lines if still wide
        const lines = [];
        if (ctx.measureText(fullLine).width > W * 0.88 && tokens.length >= 2) {
          const mid = Math.ceil(tokens.length / 2);
          lines.push(tokens.slice(0, mid), tokens.slice(mid));
        } else {
          lines.push(tokens);
        }

        const baseY = H * 0.745;
        const lineStep = fontSize * 1.24;
        lines.forEach((lnTokens, lIdx) => {
          const spaceW = ctx.measureText(" ").width;
          const widths = lnTokens.map((tk) => ctx.measureText(tk.text.toUpperCase()).width);
          const totalW = widths.reduce((a, b) => a + b, 0) + spaceW * Math.max(0, lnTokens.length - 1);
          let curX = (W - totalW) / 2;
          const y = baseY + (lIdx - (lines.length - 1) / 2) * lineStep;

          lnTokens.forEach((tk, idx) => {
            const up = tk.text.toUpperCase();
            // Deep drop shadow + dark outline
            ctx.strokeStyle = "rgba(0,0,0,0.65)";
            ctx.lineWidth = Math.max(10, fontSize * 0.20);
            ctx.strokeText(up, curX + 3, y + 5);

            ctx.strokeStyle = "#101223";
            ctx.lineWidth = Math.max(9, fontSize * 0.18);
            ctx.strokeText(up, curX, y);

            ctx.fillStyle = (tk.hl || tk.active) ? "#f5b82e" : "#ffffff";
            ctx.fillText(up, curX, y);
            curX += widths[idx] + spaceW;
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
    }

    composeFrame(t, overlaySpec = {}) {
      if (this._animatedChars && this._animatedChars.length) {
        for (const fn of this._animatedChars) fn(t);
      }
      this._drawBackground(t);
      this.renderer.render(this.scene, this.camera);
      this._drawOverlays(overlaySpec);

      this.outCtx.clearRect(0, 0, this.W, this.H);
      this.outCtx.drawImage(this.bgCanvas, 0, 0);
      this.outCtx.drawImage(this.renderer.domElement, 0, 0);
      this.outCtx.drawImage(this.hudCanvas, 0, 0);
      return this.outCanvas;
    }
  }

  window.DioramaStage = DioramaStage;
})();
