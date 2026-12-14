import * as THREE from './libs/three.module.js';
import { GLTFLoader } from './libs/GLTFLoader.js';

/**
 * Game-grade 3D Lunar Monument & Seamless Macro Terrain System.
 * Renders both main names and wish subtitles using sculpted 3D .glb stone letters
 * in the exact local lunar mineral color and surface texture of each coordinate.
 */
export function createLunar3DSystem(deps) {
  const {
    getHeartSurfacePoint,
    getHeartSurfaceNormal,
    getTaubinSurfacePoint,
    getTaubinNormal,
    sampleMoonMineralColor,
    sampleMoonDisplacement,
    computeSectorBounds,
    computeStyleMultiplier,
    getPlanetTextures,
    Y0_TAUBIN,
    HEART_SCALE
  } = deps;

  const STONE_3D_REV = 'v6';
  const gltfLoader = new GLTFLoader();
  const texLoader = new THREE.TextureLoader();

  const assets = {
    manifest: null,
    glyphGeos: new Map(),
    glyphPromises: new Map(),
    rockGeos: [],
    regolithMap: null,
    regolithNormal: null,
    regolithRoughness: null,
    basaltMap: null,
    basaltNormal: null,
    basaltRoughness: null,
    basaltMatCache: new Map(),
    activeTerrainMat: null,
    activeRockMat: null,
    activeMacroPlot: null,
    ready: false
  };

  function hash2(ix, iy, seed) {
    let n = Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041);
    n = (n ^ (n >>> 13)) | 0;
    n = Math.imul(n, 1274126177);
    return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
  }

  function noise2(x, y, seed) {
    const ix = Math.floor(x);
    const iy = Math.floor(y);
    const fx = x - ix;
    const fy = y - iy;
    const ux = fx * fx * (3 - 2 * fx);
    const uy = fy * fy * (3 - 2 * fy);
    const a = hash2(ix, iy, seed);
    const b = hash2(ix + 1, iy, seed);
    const c = hash2(ix, iy + 1, seed);
    const d = hash2(ix + 1, iy + 1, seed);
    return (a * (1 - ux) + b * ux) * (1 - uy) + (c * (1 - ux) + d * ux) * uy;
  }

  function fbm2(x, y, seed, octaves = 4) {
    let sum = 0;
    let amp = 0.5;
    let freq = 1.0;
    let norm = 0;
    for (let o = 0; o < octaves; o++) {
      sum += amp * noise2(x * freq, y * freq, seed + o * 97);
      norm += amp;
      amp *= 0.5;
      freq *= 2.09;
    }
    return sum / norm;
  }

  function ridged2(x, y, seed, octaves = 3) {
    let sum = 0;
    let amp = 0.5;
    let freq = 1.0;
    let norm = 0;
    for (let o = 0; o < octaves; o++) {
      const v = 1.0 - Math.abs(noise2(x * freq, y * freq, seed + o * 131) * 2.0 - 1.0);
      sum += amp * v * v;
      norm += amp;
      amp *= 0.5;
      freq *= 2.13;
    }
    return sum / norm;
  }

  function hashSeedStr(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h = Math.imul(h ^ str.charCodeAt(i), 16777619) >>> 0;
    }
    return h;
  }

  function loadRepeatTex(url, isColor = false) {
    let tex;
    const promise = new Promise((resolve) => {
      tex = texLoader.load(
        url,
        (loaded) => resolve(loaded),
        undefined,
        () => resolve(null)
      );
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.RepeatWrapping;
      tex.anisotropy = 8;
      if (isColor) tex.colorSpace = THREE.SRGBColorSpace;
    });
    return { tex, promise };
  }

  let texInitPromise = null;
  function initTextures() {
    if (texInitPromise) return texInitPromise;
    const rAlb = loadRepeatTex(`textures/game_regolith_albedo.jpg?v=${STONE_3D_REV}`, true);
    const rNorm = loadRepeatTex(`textures/game_regolith_normal.jpg?v=${STONE_3D_REV}`, false);
    const rRough = loadRepeatTex(`textures/game_regolith_roughness.jpg?v=${STONE_3D_REV}`, false);
    const bAlb = loadRepeatTex(`textures/game_basalt_albedo.jpg?v=${STONE_3D_REV}`, true);
    const bNorm = loadRepeatTex(`textures/game_basalt_normal.jpg?v=${STONE_3D_REV}`, false);
    const bRough = loadRepeatTex(`textures/game_basalt_roughness.jpg?v=${STONE_3D_REV}`, false);

    assets.regolithMap = rAlb.tex;
    assets.regolithNormal = rNorm.tex;
    assets.regolithRoughness = rRough.tex;
    assets.basaltMap = bAlb.tex;
    assets.basaltNormal = bNorm.tex;
    assets.basaltRoughness = bRough.tex;

    texInitPromise = Promise.all([
      rAlb.promise, rNorm.promise, rRough.promise,
      bAlb.promise, bNorm.promise, bRough.promise
    ]);
    return texInitPromise;
  }

  function loadGlbGeometry(url) {
    return new Promise((resolve, reject) => {
      gltfLoader.load(
        url,
        (gltf) => {
          let foundGeo = null;
          gltf.scene.traverse((child) => {
            if (!foundGeo && child.isMesh && child.geometry) {
              foundGeo = child.geometry;
            }
          });
          if (foundGeo) {
            if (!foundGeo.attributes.normal) foundGeo.computeVertexNormals();
            resolve(foundGeo);
          } else {
            reject(new Error(`No mesh geometry in ${url}`));
          }
        },
        undefined,
        reject
      );
    });
  }

  function loadGlyph3D(ch) {
    if (assets.glyphGeos.has(ch)) return Promise.resolve(assets.glyphGeos.get(ch));
    if (assets.glyphPromises.has(ch)) return assets.glyphPromises.get(ch);
    const meta = assets.manifest && assets.manifest.glyphs && assets.manifest.glyphs[ch];
    if (!meta) return Promise.resolve(null);

    const p = loadGlbGeometry(`stone_3d_glyphs/${meta.file}?v=${STONE_3D_REV}`)
      .then((geo) => {
        assets.glyphGeos.set(ch, geo);
        return geo;
      })
      .catch(() => null);
    assets.glyphPromises.set(ch, p);
    return p;
  }

  function normalizeMonumentText(raw) {
    return String(raw || '')
      .toUpperCase()
      .replace(/[\u2012\u2013\u2014\u2015]/g, '-')
      .replace(/[«»“”"']/g, (m) => (m === '«' || m === '»' ? m : ''))
      .replace(/;/g, ',')
      .replace(/\r\n?/g, '\n')
      .split('\n')
      .map((line) => line.replace(/[ \t]+/g, ' ').trim())
      .filter(Boolean)
      .join('\n');
  }

  async function preloadAssets(plots, onReadyBatch) {
    const texReady = initTextures();
    try {
      const res = await fetch(`stone_3d_glyphs/manifest.json?v=${STONE_3D_REV}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      assets.manifest = await res.json();
    } catch (e) {
      return;
    }

    await texReady;

    if (Array.isArray(assets.manifest.rocks)) {
      const rockResults = await Promise.all(
        assets.manifest.rocks.map((rel) =>
          loadGlbGeometry(`stone_3d_glyphs/${rel}?v=${STONE_3D_REV}`).catch(() => null)
        )
      );
      assets.rockGeos = rockResults.filter(Boolean);
    }

    const priorityChars = new Set(['«', '»', '.', ',', '!', '?', '-', ':']);
    for (const plot of plots) {
      for (const field of [plot.names, plot.message]) {
        const norm = normalizeMonumentText(field);
        for (const ch of norm) {
          if (ch !== ' ' && ch !== '\n' && assets.manifest.glyphs[ch]) {
            priorityChars.add(ch);
          }
        }
      }
    }

    await Promise.all([...priorityChars].map((ch) => loadGlyph3D(ch)));
    assets.ready = true;
    if (onReadyBatch) onReadyBatch();
  }

  async function ensureTextGlyphs(text) {
    if (!assets.manifest) return false;
    const norm = normalizeMonumentText(text);
    const chars = [...new Set([...norm].filter((c) => c !== ' ' && c !== '\n' && assets.manifest.glyphs[c]))];
    await Promise.all(chars.map((ch) => loadGlyph3D(ch)));
    return true;
  }

  // ---------------------------------------------------------------------------
  // Local Mineral Color Matching (Identical to Moon Surface at Each Coordinate)
  // ---------------------------------------------------------------------------
  function computeLocalStoneColor(lat, lon, style, contrastBoost = 1.12) {
    const mineral = sampleMoonMineralColor(lat, lon);
    const mR = Math.max(0.12, mineral.r / 255.0);
    const mG = Math.max(0.12, mineral.g / 255.0);
    const mB = Math.max(0.12, mineral.b / 255.0);
    const stMul = computeStyleMultiplier(style);

    // game_basalt_albedo.jpg mean luminance is ~0.42; normalize so basalt * color matches surface albedo,
    // then apply gentle contrastBoost so 3D letters stand out naturally in the exact lunar mineral hue
    const normGain = 2.28 * contrastBoost;
    const r = mR * normGain * (0.94 + 0.06 * stMul.r);
    const g = mG * normGain * (0.94 + 0.06 * stMul.g);
    const b = mB * normGain * (0.94 + 0.06 * stMul.b);
    return new THREE.Color(r, g, b);
  }

  function getBasaltMaterial(style, lat, lon) {
    initTextures();
    const key = `${style || 'silver'}_${Math.round(parseFloat(lat || 0) / 4)}_${Math.round(parseFloat(lon || 0) / 4)}`;
    if (assets.basaltMatCache.has(key)) return assets.basaltMatCache.get(key);

    const mat = new THREE.MeshStandardMaterial({
      map: assets.basaltMap,
      normalMap: assets.basaltNormal,
      normalScale: new THREE.Vector2(1.55, 1.55),
      roughnessMap: assets.basaltRoughness,
      roughness: 0.90,
      metalness: 0.0,
      vertexColors: true,
      color: computeLocalStoneColor(lat, lon, style, 1.34)
    });
    mat.userData.colorParams = { style, lat, lon, contrastBoost: 1.34 };
    assets.basaltMatCache.set(key, mat);
    return mat;
  }

  function refreshDynamicColors() {
    for (const mat of assets.basaltMatCache.values()) {
      const p = mat.userData && mat.userData.colorParams;
      if (p) {
        mat.color.copy(computeLocalStoneColor(p.lat, p.lon, p.style, p.contrastBoost));
      }
    }
    if (assets.activeRockMat && assets.activeMacroPlot) {
      assets.activeRockMat.color.copy(
        computeLocalStoneColor(assets.activeMacroPlot.lat, assets.activeMacroPlot.lon, 'silver', 1.08)
      );
    }
    if (assets.activeTerrainMat && getPlanetTextures) {
      const pTex = getPlanetTextures();
      if (pTex.map && assets.activeTerrainMat.map !== pTex.map) {
        assets.activeTerrainMat.map = pTex.map;
        assets.activeTerrainMat.needsUpdate = true;
      }
      if (pTex.normalMap && assets.activeTerrainMat.normalMap !== pTex.normalMap) {
        assets.activeTerrainMat.normalMap = pTex.normalMap;
        assets.activeTerrainMat.needsUpdate = true;
      }
    }
  }

  // ---------------------------------------------------------------------------
  // Deterministic Local 3D Cratered Terrain Model (Seamless with Moon Sphere)
  // ---------------------------------------------------------------------------
  function getPlotTangentBasis(latDeg, lonDeg) {
    const centerLat = parseFloat(latDeg) || 0;
    const centerLon = parseFloat(lonDeg) || 0;
    const cArr = getHeartSurfacePoint(centerLat, centerLon);
    const nArr = getHeartSurfaceNormal(centerLat, centerLon);
    const cPt = new THREE.Vector3(cArr[0], cArr[1], cArr[2]);
    const nVec = new THREE.Vector3(nArr[0], nArr[1], nArr[2]).normalize();
    let up = new THREE.Vector3(0, 1, 0);
    if (Math.abs(nVec.dot(up)) > 0.85) up = new THREE.Vector3(0, 0, 1);
    const tangent = new THREE.Vector3().crossVectors(up, nVec).normalize();
    const bitangent = new THREE.Vector3().crossVectors(nVec, tangent).normalize();
    return { cPt, tangent, bitangent, nVec, centerLat, centerLon };
  }

  function generatePlotCraters(seed) {
    const craters = [];
    const heroSlots = [
      [-0.255, 0.175, 0.048, 0.011],
      [0.265, 0.165, 0.044, 0.010],
      [-0.235, -0.170, 0.042, 0.009],
      [0.245, -0.175, 0.046, 0.010]
    ];
    heroSlots.forEach(([bx, by, br, bd], idx) => {
      const jx = (hash2(idx, 11, seed) - 0.5) * 0.05;
      const jy = (hash2(idx, 23, seed) - 0.5) * 0.04;
      craters.push({
        x: bx + jx,
        y: by + jy,
        r: br * (0.85 + hash2(idx, 37, seed) * 0.30),
        d: bd * (0.85 + hash2(idx, 43, seed) * 0.30)
      });
    });

    for (let k = 0; k < 42; k++) {
      const x = (hash2(k, 101, seed + 19) - 0.5) * 0.86;
      const y = (hash2(k, 211, seed + 29) - 0.5) * 0.86;
      const r = 0.010 + Math.pow(hash2(k, 307, seed + 37), 1.8) * 0.032;
      const d = r * (0.20 + hash2(k, 409, seed + 47) * 0.10);
      const inPad = Math.abs(x) < 0.15 && Math.abs(y) < 0.115;
      if (inPad && r > 0.018) continue;
      craters.push({ x, y, r, d });
    }
    return craters;
  }

  function createPlotTerrainSampler(plot, basis) {
    const seed = hashSeedStr(`${plot.id || ''}_${plot.lat}_${plot.lon}`);
    const craters = generatePlotCraters(seed);

    const sampleReliefOffset = (u, v) => {
      // Calm crater amplitudes beneath both main names and wish lines
      const padDx = Math.max(0.0, Math.abs(u) - 0.140) / 0.08;
      const padDy = Math.max(0.0, Math.abs(v) - 0.105) / 0.07;
      const padDist = Math.hypot(padDx, padDy);
      const padBlend = Math.min(1.0, Math.max(0.14, padDist * padDist * (3.0 - 2.0 * Math.min(1.0, padDist))));

      const rEdge = Math.hypot(u, v);
      // Fade all local relief to 0 near boundary so outer perimeter matches orbital Moon mesh seamlessly
      const fadeOut = 1.0 - Math.min(1.0, Math.max(0.0, (rEdge - 0.36) / 0.18));
      const smoothFade = fadeOut * fadeOut * (3.0 - 2.0 * fadeOut);

      const macroUndul = (fbm2(u * 10.5, v * 10.5, seed + 13, 3) - 0.5) * (0.0020 + 0.0030 * padBlend) * smoothFade;
      const microRegolith = (ridged2(u * 30.0, v * 30.0, seed + 59, 2) - 0.45) * (0.0010 + 0.0014 * padBlend) * smoothFade;

      let craterDz = 0.0;
      for (let i = 0; i < craters.length; i++) {
        const c = craters[i];
        const dist = Math.hypot(u - c.x, v - c.y) / c.r;
        if (dist > 1.48) continue;
        if (dist < 1.0) {
          craterDz -= Math.pow(1.0 - dist * dist, 1.2) * c.d;
        }
        if (dist >= 0.80 && dist <= 1.48) {
          craterDz += Math.exp(-Math.pow((dist - 1.03) / 0.18, 2)) * (c.d * 0.28);
        }
      }

      // Gentle lift in active center (+0.0115) so crater bowls stay above heartMoonMesh, tapering smoothly below it at edge
      let baseLift = 0.0115;
      if (rEdge > 0.44) {
        const te = Math.min(1.0, (rEdge - 0.44) / 0.14);
        baseLift = 0.0115 - te * te * 0.0185;
      }

      const rel = baseLift + macroUndul + microRegolith + craterDz * (0.16 + 0.84 * padBlend) * smoothFade;
      return rEdge < 0.44 ? Math.max(0.0015, rel) : rel;
    };

    const projectToSurface = (u, v, extraNormal = 0.0) => {
      const px = basis.cPt.x + u * basis.tangent.x + v * basis.bitangent.x;
      const py = basis.cPt.y + u * basis.tangent.y + v * basis.bitangent.y;
      const pz = basis.cPt.z + u * basis.tangent.z + v * basis.bitangent.z;

      const rx = px / HEART_SCALE;
      const ry = py / HEART_SCALE;
      const rz = pz / HEART_SCALE;
      const rl = Math.hypot(rx, ry, rz) || 1.0;
      const sx = rx / rl;
      const sy = ry / rl;
      const sz = rz / rl;

      const [hx, hy, hz] = getTaubinSurfacePoint(sx, sy, sz);
      const [nx, ny, nz] = getTaubinNormal(hx, hy, hz);

      // Compute exact spherical Moon UVs matching createHeartGeometry in app.js
      const cx = hx;
      const cy = hy - Y0_TAUBIN;
      const cz = hz;
      const cl = Math.hypot(cx, cy, cz) || 1.0;
      const dx = cx / cl;
      const dy = cy / cl;
      const dz = cz / cl;

      let uSph = (Math.atan2(dx, dz) / (2.0 * Math.PI) + 0.5) % 1.0;
      if (uSph < 0) uSph += 1.0;
      const vSph = Math.asin(Math.max(-1.0, Math.min(1.0, dy))) / Math.PI + 0.5;

      const latPt = Math.asin(Math.max(-1.0, Math.min(1.0, sy))) * (180 / Math.PI);
      const lonPt = Math.atan2(sx, sz) * (180 / Math.PI);
      const baseDisp = (sampleMoonDisplacement(latPt, lonPt) - 0.5) * 0.026;
      const locOff = sampleReliefOffset(u, v);
      const off = baseDisp + locOff + extraNormal;

      return {
        point: new THREE.Vector3(
          hx * HEART_SCALE + nx * off,
          (hy - Y0_TAUBIN) * HEART_SCALE + ny * off,
          hz * HEART_SCALE + nz * off
        ),
        normal: new THREE.Vector3(nx, ny, nz).normalize(),
        localOffset: locOff,
        uSph,
        vSph
      };
    };

    return { seed, craters, sampleReliefOffset, projectToSurface };
  }

  // ---------------------------------------------------------------------------
  // Seamless Macro 3D Cratered Terrain + Native-Colored Lunar Rocks
  // ---------------------------------------------------------------------------
  function buildMacroTerrainAndRocks(plot, bounds = null) {
    initTextures();
    const b = bounds || computeSectorBounds(parseFloat(plot.lat), parseFloat(plot.lon));
    const group = new THREE.Group();
    const basis = getPlotTangentBasis(b.lat, b.lon);
    const sampler = createPlotTerrainSampler({ ...plot, lat: b.lat, lon: b.lon }, basis);

    const patchSize = 1.24;
    const seg = 112;
    const vertCount = (seg + 1) * (seg + 1);

    const positions = new Float32Array(vertCount * 3);
    const normals = new Float32Array(vertCount * 3);
    const uvs = new Float32Array(vertCount * 2);
    const colors = new Float32Array(vertCount * 3);
    const indices = [];

    const centerSurf = sampler.projectToSurface(0.0, 0.0, 0.0);
    const u0 = centerSurf.uSph;

    for (let j = 0; j <= seg; j++) {
      const fv = j / seg;
      const v = (fv - 0.5) * patchSize;
      for (let i = 0; i <= seg; i++) {
        const fu = i / seg;
        const u = (fu - 0.5) * patchSize;
        const idx = j * (seg + 1) + i;

        const surf = sampler.projectToSurface(u, v, 0.0);
        positions[idx * 3] = surf.point.x;
        positions[idx * 3 + 1] = surf.point.y;
        positions[idx * 3 + 2] = surf.point.z;

        normals[idx * 3] = surf.normal.x;
        normals[idx * 3 + 1] = surf.normal.y;
        normals[idx * 3 + 2] = surf.normal.z;

        // Unwrap longitude UV across antimeridian relative to patch center
        let du = surf.uSph - u0;
        if (du > 0.5) du -= 1.0;
        if (du < -0.5) du += 1.0;
        uvs[idx * 2] = u0 + du;
        uvs[idx * 2 + 1] = surf.vSph;

        // Subtle crater bowl AO fading cleanly to 1.0 at outer perimeter so zero border seam exists
        const rEdge = Math.hypot(u, v);
        const aoFade = 1.0 - Math.min(1.0, Math.max(0.0, (rEdge - 0.34) / 0.16));
        const rawAo = Math.min(1.04, Math.max(0.72, 0.98 + (surf.localOffset - 0.0115) * 18.0));
        const ao = 1.0 * (1.0 - aoFade) + rawAo * aoFade;
        colors[idx * 3] = ao;
        colors[idx * 3 + 1] = ao;
        colors[idx * 3 + 2] = ao;
      }
    }

    for (let j = 0; j < seg; j++) {
      for (let i = 0; i < seg; i++) {
        const a = j * (seg + 1) + i;
        const bIdx = a + 1;
        const c = a + (seg + 1);
        const d = c + 1;
        indices.push(a, bIdx, c, bIdx, d, c);
      }
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
    geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
    geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    geo.setIndex(indices);
    geo.computeVertexNormals();

    const pTex = getPlanetTextures ? getPlanetTextures() : {};
    const mat = new THREE.MeshStandardMaterial({
      map: pTex.map || assets.regolithMap,
      normalMap: pTex.normalMap || assets.regolithNormal,
      normalScale: new THREE.Vector2(0.85, 0.85),
      roughness: 0.94,
      metalness: 0.0,
      vertexColors: true,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2
    });

    // Inject identical high-pass regolith grain & normal detail onto the exact local Moon mineral texture
    mat.onBeforeCompile = (shader) => {
      shader.uniforms.uMicroDetailMap = { value: assets.regolithMap };
      shader.uniforms.uMicroNormalMap = { value: assets.regolithNormal };

      shader.fragmentShader = shader.fragmentShader
        .replace(
          '#include <map_pars_fragment>',
          `#include <map_pars_fragment>
          uniform sampler2D uMicroDetailMap;
          uniform sampler2D uMicroNormalMap;`
        )
        .replace(
          '#include <map_fragment>',
          `#include <map_fragment>
          float det1 = texture2D(uMicroDetailMap, vMapUv * vec2(650.0, 325.0)).r - 0.56;
          float det2 = texture2D(uMicroDetailMap, vMapUv * vec2(1750.0, 875.0)).r - 0.56;
          float microAlbedMod = det1 * 0.65 + det2 * 0.50;
          diffuseColor.rgb = clamp(diffuseColor.rgb * (1.0 + microAlbedMod * 0.56), 0.0, 1.0);`
        )
        .replace(
          '#include <normal_fragment_maps>',
          `#ifdef USE_NORMALMAP_TANGENTSPACE
            vec3 mapN = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
            mapN.xy *= normalScale;
            vec3 mn1 = texture2D(uMicroNormalMap, vNormalMapUv * vec2(650.0, 325.0)).xyz * 2.0 - 1.0;
            vec3 mn2 = texture2D(uMicroNormalMap, vNormalMapUv * vec2(1750.0, 875.0)).xyz * 2.0 - 1.0;
            mapN.xy += (mn1.xy * 0.72 + mn2.xy * 0.65) * 1.55;
            normal = normalize( tbn * mapN );
          #else
            #include <normal_fragment_maps>
          #endif`
        );
    };

    assets.activeTerrainMat = mat;
    const terrainMesh = new THREE.Mesh(geo, mat);
    terrainMesh.receiveShadow = true;
    terrainMesh.castShadow = false;
    terrainMesh.userData.sharedTextures = true;
    group.add(terrainMesh);

    // Scatter instanced 3D angular lunar rocks & pebbles colored identically to local Moon soil
    if (assets.rockGeos.length > 0) {
      assets.activeMacroPlot = { lat: b.lat, lon: b.lon };
      const rockMat = new THREE.MeshStandardMaterial({
        map: assets.basaltMap,
        normalMap: assets.basaltNormal,
        normalScale: new THREE.Vector2(1.5, 1.5),
        roughnessMap: assets.basaltRoughness,
        roughness: 0.92,
        metalness: 0.0,
        vertexColors: true,
        color: computeLocalStoneColor(b.lat, b.lon, 'silver', 1.08)
      });
      assets.activeRockMat = rockMat;

      const buckets = assets.rockGeos.map(() => []);
      const dummy = new THREE.Object3D();
      const qBasis = new THREE.Quaternion();
      const mBasis = new THREE.Matrix4();

      // 1. Tiny regolith pebbles around outer margins of inscription & foreground
      for (let k = 0; k < 56; k++) {
        const u = (hash2(k, 17, sampler.seed + 701) - 0.5) * 0.36;
        const v = (hash2(k, 29, sampler.seed + 709) - 0.5) * 0.28;
        if (Math.abs(u) < 0.135 && v > -0.105 && v < 0.095 && hash2(k, 41, sampler.seed) < 0.85) continue;
        const s = 0.0012 + Math.pow(hash2(k, 53, sampler.seed + 719), 1.6) * 0.0024;
        const surf = sampler.projectToSurface(u, v, -s * 0.30);
        mBasis.makeBasis(basis.tangent, basis.bitangent, surf.normal);
        qBasis.setFromRotationMatrix(mBasis);
        const qSpin = new THREE.Quaternion().setFromAxisAngle(
          surf.normal,
          hash2(k, 61, sampler.seed) * Math.PI * 2
        );
        dummy.position.copy(surf.point);
        dummy.quaternion.copy(qSpin).multiply(qBasis);
        dummy.scale.set(
          s * (0.85 + hash2(k, 71, sampler.seed) * 0.4),
          s * (0.85 + hash2(k, 73, sampler.seed) * 0.4),
          s * (0.60 + hash2(k, 79, sampler.seed) * 0.45)
        );
        dummy.updateMatrix();
        buckets[k % buckets.length].push(dummy.matrix.clone());
      }

      // 2. Angular lunar rocks scattered along outer crater rims & field
      for (let k = 0; k < 54; k++) {
        const u = (hash2(k, 313, sampler.seed + 809) - 0.5) * 0.90;
        const v = (hash2(k, 331, sampler.seed + 821) - 0.5) * 0.90;
        if (Math.abs(u) < 0.17 && Math.abs(v) < 0.135) continue;
        const s = 0.0020 + Math.pow(hash2(k, 347, sampler.seed + 839), 2.2) * 0.0042;
        const surf = sampler.projectToSurface(u, v, -s * 0.34);
        mBasis.makeBasis(basis.tangent, basis.bitangent, surf.normal);
        qBasis.setFromRotationMatrix(mBasis);
        const qSpin = new THREE.Quaternion().setFromAxisAngle(
          surf.normal,
          hash2(k, 353, sampler.seed) * Math.PI * 2
        );
        dummy.position.copy(surf.point);
        dummy.quaternion.copy(qSpin).multiply(qBasis);
        dummy.scale.set(
          s * (0.85 + hash2(k, 367, sampler.seed) * 0.4),
          s * (0.85 + hash2(k, 373, sampler.seed) * 0.4),
          s * (0.55 + hash2(k, 379, sampler.seed) * 0.45)
        );
        dummy.updateMatrix();
        buckets[(k + 2) % buckets.length].push(dummy.matrix.clone());
      }

      buckets.forEach((mats, bi) => {
        if (!mats.length) return;
        const inst = new THREE.InstancedMesh(assets.rockGeos[bi], rockMat, mats.length);
        mats.forEach((mtx, mi) => inst.setMatrixAt(mi, mtx));
        inst.instanceMatrix.needsUpdate = true;
        inst.castShadow = true;
        inst.receiveShadow = true;
        inst.userData.sharedGeometry = true;
        inst.userData.sharedTextures = true;
        inst.userData.sharedMaterial = true;
        group.add(inst);
      });
    }

    return group;
  }

  // ---------------------------------------------------------------------------
  // 3D Stone Glyph Layout (Shared Engine for Main Names + Smaller Wish Lines)
  // ---------------------------------------------------------------------------
  function getGlyphAdvance(ch) {
    const manifest = assets.manifest;
    if (ch === ' ') return manifest ? manifest.space_advance : 0.31;
    const meta = manifest && manifest.glyphs && manifest.glyphs[ch];
    if (meta) return meta.advance_x;
    return 0.85;
  }

  function measureLineWidth(lineStr, tracking = 0.045) {
    let w = 0;
    const chars = [...lineStr];
    for (let i = 0; i < chars.length; i++) {
      w += getGlyphAdvance(chars[i]);
      if (i < chars.length - 1) w += tracking;
    }
    return w;
  }

  function splitWordsBalanced(words, numLines, tracking) {
    if (words.length <= numLines) return words.map((w) => w);
    if (numLines === 2) {
      let best = null;
      let bestDiff = Infinity;
      for (let k = 1; k < words.length; k++) {
        const a = words.slice(0, k).join(' ');
        const b = words.slice(k).join(' ');
        const diff = Math.abs(measureLineWidth(a, tracking) - measureLineWidth(b, tracking));
        if (diff < bestDiff) {
          bestDiff = diff;
          best = [a, b];
        }
      }
      return best;
    }
    let best3 = null;
    let bestMax = Infinity;
    for (let i = 1; i < words.length - 1; i++) {
      for (let j = i + 1; j < words.length; j++) {
        const a = words.slice(0, i).join(' ');
        const b = words.slice(i, j).join(' ');
        const c = words.slice(j).join(' ');
        const mw = Math.max(
          measureLineWidth(a, tracking),
          measureLineWidth(b, tracking),
          measureLineWidth(c, tracking)
        );
        if (mw < bestMax) {
          bestMax = mw;
          best3 = [a, b, c];
        }
      }
    }
    return best3 || [words.join(' ')];
  }

  function layoutMonumentLines(rawNames, tracking = 0.045) {
    const normalized = normalizeMonumentText(rawNames);
    if (!normalized) return [];
    if (normalized.includes('\n')) {
      return normalized.split('\n').filter(Boolean).slice(0, 3);
    }

    const words = normalized.split(' ');
    if (words.length < 2) return [normalized];

    const ampIdx = normalized.search(/\s+[&И]\s+/);
    if (ampIdx > 0 && ampIdx < normalized.length - 2) {
      return [normalized.slice(0, ampIdx).trim(), normalized.slice(ampIdx).trim()];
    }

    const best2 = splitWordsBalanced(words, 2, tracking);
    const singleW = measureLineWidth(normalized, tracking);
    if (normalized.length <= 9 && singleW < 7.2) {
      return [normalized];
    }

    if (words.length >= 3 && Math.max(measureLineWidth(best2[0], tracking), measureLineWidth(best2[1], tracking)) > 6.8) {
      return splitWordsBalanced(words, 3, tracking);
    }
    return best2;
  }

  function layoutWishLines(rawMessage, maxWorldW, maxWorldH, tracking = 0.055, lineStep = 1.34) {
    const clean = normalizeMonumentText(rawMessage);
    if (!clean) return { lines: [], scale: 0.016 };
    const quoted = `«${clean.replace(/\n+/g, ' ')}»`;
    const words = quoted.split(' ');

    const candidates = [[quoted]];
    if (words.length >= 2) candidates.push(splitWordsBalanced(words, 2, tracking));
    if (words.length >= 3) candidates.push(splitWordsBalanced(words, 3, tracking));

    let bestLines = candidates[0];
    let bestScale = 0;
    for (const lines of candidates) {
      const maxW = Math.max(...lines.map((l) => measureLineWidth(l, tracking)), 1.0);
      const totalH = 1.0 + (lines.length - 1) * lineStep;
      const scale = Math.min(0.0155, maxWorldW / maxW, maxWorldH / totalH);
      if (scale > bestScale) {
        bestScale = scale;
        bestLines = lines;
      }
    }
    return { lines: bestLines, scale: bestScale };
  }

  function createFallbackGlyphGeometry() {
    const geo = new THREE.BoxGeometry(0.62, 0.92, 0.34, 4, 6, 3);
    geo.translate(0.40, 0.46, 0.14);
    const pos = geo.attributes.position;
    const cols = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      const ao = Math.min(1.0, Math.max(0.45, 0.55 + pos.getZ(i) * 1.4));
      cols[i * 3] = ao;
      cols[i * 3 + 1] = ao;
      cols[i * 3 + 2] = ao;
    }
    geo.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    return geo;
  }

  function append3DStoneTextBlock({
    plotGroup,
    lines,
    charScale,
    tracking,
    lineStep,
    centerV,
    depthBoost,
    basis,
    sampler,
    basaltMat,
    castShadow,
    seedSalt,
    missingChars
  }) {
    if (!lines || lines.length === 0) return;

    const totalUnscaledH = 1.0 + (lines.length - 1) * lineStep;
    const topBaselineV = centerV + (totalUnscaledH * charScale) * 0.5 - charScale;
    const mBasis = new THREE.Matrix4().makeBasis(basis.tangent, basis.bitangent, basis.nVec);
    const qBasis = new THREE.Quaternion().setFromRotationMatrix(mBasis);

    let globalIdx = 0;
    lines.forEach((line, li) => {
      const lw = measureLineWidth(line, tracking) * charScale;
      let cursorU = -lw * 0.5;
      const baseV = topBaselineV - li * lineStep * charScale;
      const chars = [...line];

      for (let ci = 0; ci < chars.length; ci++) {
        const ch = chars[ci];
        const adv = getGlyphAdvance(ch);
        if (ch === ' ') {
          cursorU += (adv + tracking) * charScale;
          continue;
        }

        let geo = assets.glyphGeos.get(ch);
        let isShared = Boolean(geo);
        if (!geo) {
          geo = createFallbackGlyphGeometry();
          isShared = false;
          if (assets.manifest && assets.manifest.glyphs[ch]) {
            missingChars.add(ch);
          }
        }

        const uMid = cursorU + (adv * 0.5) * charScale;
        const sOrigin = sampler.projectToSurface(cursorU, baseV, 0.0);
        const sLeft = sampler.projectToSurface(cursorU + adv * 0.15 * charScale, baseV + 0.15 * charScale, 0.0);
        const sCenter = sampler.projectToSurface(uMid, baseV + 0.45 * charScale, 0.0);
        const sRight = sampler.projectToSurface(cursorU + adv * 0.85 * charScale, baseV + 0.15 * charScale, 0.0);
        const minOffset = Math.min(sOrigin.localOffset, sLeft.localOffset, sCenter.localOffset, sRight.localOffset);
        const anchorSurf = sampler.projectToSurface(cursorU, baseV, (minOffset - sOrigin.localOffset) - 0.0007);

        const h1 = hash2(globalIdx, li * 17 + 3, sampler.seed + seedSalt + 31);
        const h2 = hash2(globalIdx, li * 29 + 7, sampler.seed + seedSalt + 67);
        const h3 = hash2(globalIdx, li * 43 + 11, sampler.seed + seedSalt + 97);

        const mesh = new THREE.Mesh(geo, basaltMat);
        mesh.userData.sharedGeometry = isShared;
        mesh.userData.sharedMaterial = true;

        const qYaw = new THREE.Quaternion().setFromAxisAngle(basis.nVec, (h1 - 0.5) * 0.050);
        const qPitch = new THREE.Quaternion().setFromAxisAngle(basis.tangent, (h2 - 0.5) * 0.030);
        mesh.position.copy(anchorSurf.point);
        mesh.quaternion.copy(qYaw).multiply(qPitch).multiply(qBasis);

        const sDepth = charScale * depthBoost * (1.0 + (h3 - 0.5) * 0.20);
        const sXY = charScale * (0.98 + (h1 - 0.5) * 0.04);
        mesh.scale.set(sXY, sXY, sDepth);

        mesh.castShadow = castShadow;
        mesh.receiveShadow = false;
        plotGroup.add(mesh);

        cursorU += (adv + tracking) * charScale;
        globalIdx++;
      }
    });
  }

  function populatePlot3DMonument(plotGroup, plot, bounds = null) {
    while (plotGroup.children.length > 0) {
      const ch = plotGroup.children[0];
      plotGroup.remove(ch);
      if (ch.geometry && !ch.userData.sharedGeometry) ch.geometry.dispose();
      if (ch.userData && Array.isArray(ch.userData.disposeTextures)) {
        ch.userData.disposeTextures.forEach((t) => t && t.dispose());
      }
      if (ch.material && !ch.userData.sharedMaterial) {
        if (Array.isArray(ch.material)) ch.material.forEach((m) => m.dispose());
        else ch.material.dispose();
      }
    }

    const b = bounds || computeSectorBounds(parseFloat(plot.lat), parseFloat(plot.lon));
    const basis = getPlotTangentBasis(b.lat, b.lon);
    const sampler = createPlotTerrainSampler({ ...plot, lat: b.lat, lon: b.lon }, basis);

    // 1. Invisible hit proxy for reliable clicking/hovering from Orbit & Top view
    const hitGeo = new THREE.PlaneGeometry(0.32, 0.24);
    const hitMat = new THREE.MeshBasicMaterial({
      transparent: true,
      opacity: 0.0,
      depthWrite: false,
      side: THREE.DoubleSide
    });
    const hitPlane = new THREE.Mesh(hitGeo, hitMat);
    const hitBasis = new THREE.Matrix4().makeBasis(basis.tangent, basis.bitangent, basis.nVec);
    hitPlane.position.copy(basis.cPt).addScaledVector(basis.nVec, 0.015);
    hitPlane.quaternion.setFromRotationMatrix(hitBasis);
    hitPlane.userData.isHitProxy = true;
    plotGroup.add(hitPlane);

    const basaltMat = getBasaltMaterial(plot.style, b.lat, b.lon);
    const castShadow = Boolean(plotGroup.userData && plotGroup.userData.castMacroShadow);
    const missingChars = new Set();
    const hasMessage = Boolean(String(plot.message || '').trim());

    // 2. Main Sculpted 3D Stone Letters (Names)
    const nameTracking = 0.045;
    const nameLineStep = 1.34;
    const nameLines = layoutMonumentLines(plot.names, nameTracking);
    if (nameLines.length > 0) {
      const maxLineW = Math.max(...nameLines.map((l) => measureLineWidth(l, nameTracking)), 1.0);
      const totalUnscaledH = 1.0 + (nameLines.length - 1) * nameLineStep;
      const maxWorldW = 0.245;
      const maxWorldH = hasMessage ? 0.110 : 0.145;
      const charScale = Math.min(0.056, maxWorldW / maxLineW, maxWorldH / totalUnscaledH);

      append3DStoneTextBlock({
        plotGroup,
        lines: nameLines,
        charScale,
        tracking: nameTracking,
        lineStep: nameLineStep,
        centerV: hasMessage ? 0.036 : 0.0,
        depthBoost: 1.08,
        basis,
        sampler,
        basaltMat,
        castShadow,
        seedSalt: 0,
        missingChars
      });
    }

    // 3. Wish / Message in the EXACT SAME 3D Stone Font at Smaller Size (Directly on Lunar Ground)
    if (hasMessage) {
      const wishTracking = 0.055;
      const wishLineStep = 1.36;
      const { lines: wishLines, scale: wishScale } = layoutWishLines(
        plot.message,
        0.210,
        0.052,
        wishTracking,
        wishLineStep
      );
      if (wishLines.length > 0) {
        append3DStoneTextBlock({
          plotGroup,
          lines: wishLines,
          charScale: wishScale,
          tracking: wishTracking,
          lineStep: wishLineStep,
          centerV: -0.060,
          depthBoost: 1.24,
          basis,
          sampler,
          basaltMat,
          castShadow,
          seedSalt: 913,
          missingChars
        });
      }
    }

    if (missingChars.size > 0) {
      Promise.all([...missingChars].map((ch) => loadGlyph3D(ch))).then(() => {
        if (plotGroup.parent) {
          populatePlot3DMonument(plotGroup, plot, b);
        }
      });
    }
  }

  return {
    assets,
    preloadAssets,
    ensureTextGlyphs,
    refreshDynamicColors,
    buildMacroTerrainAndRocks,
    populatePlot3DMonument
  };
}
