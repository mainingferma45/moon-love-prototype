import * as THREE from './libs/three.module.js';
import { GLTFLoader } from './libs/GLTFLoader.js';

/**
 * Game-grade 3D Lunar Monument & Macro Terrain System.
 * Replaces flat 2D sprite decals with sculpted 3D .glb stone monoliths,
 * instanced lunar boulders, cratered macro terrain, and real-time shadows.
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
    Y0_TAUBIN,
    HEART_SCALE
  } = deps;

  const STONE_3D_REV = 'v4';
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
    fallbackMatCache: new Map(),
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

    // Load 6 lunar rock scatter GLBs in parallel
    if (Array.isArray(assets.manifest.rocks)) {
      const rockResults = await Promise.all(
        assets.manifest.rocks.map((rel) =>
          loadGlbGeometry(`stone_3d_glyphs/${rel}?v=${STONE_3D_REV}`).catch(() => null)
        )
      );
      assets.rockGeos = rockResults.filter(Boolean);
    }

    // Priority load glyphs needed for all currently visible plots
    const priorityChars = new Set();
    for (const plot of plots) {
      const norm = normalizeMonumentText(plot.names);
      for (const ch of norm) {
        if (ch !== ' ' && ch !== '\n' && assets.manifest.glyphs[ch]) {
          priorityChars.add(ch);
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

  function normalizeMonumentText(raw) {
    return String(raw || '')
      .toUpperCase()
      .replace(/[\u2012\u2013\u2014\u2015]/g, '-')
      .replace(/\r\n?/g, '\n')
      .split('\n')
      .map((line) => line.replace(/[ \t]+/g, ' ').trim())
      .filter(Boolean)
      .join('\n');
  }

  // ---------------------------------------------------------------------------
  // Deterministic Local 3D Cratered Terrain Model (Shared by Terrain + Letters + Rocks)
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
    // 4 hero craters framing the upper-left, upper-right, and foreground corners
    const heroSlots = [
      [-0.255, 0.165, 0.056, 0.019],
      [0.265, 0.155, 0.048, 0.016],
      [-0.235, -0.155, 0.044, 0.015],
      [0.245, -0.165, 0.052, 0.017]
    ];
    heroSlots.forEach(([bx, by, br, bd], idx) => {
      const jx = (hash2(idx, 11, seed) - 0.5) * 0.055;
      const jy = (hash2(idx, 23, seed) - 0.5) * 0.045;
      craters.push({
        x: bx + jx,
        y: by + jy,
        r: br * (0.85 + hash2(idx, 37, seed) * 0.35),
        d: bd * (0.85 + hash2(idx, 43, seed) * 0.35)
      });
    });

    // 34 medium & small multi-scale impact craters scattered across the expanded patch
    for (let k = 0; k < 48; k++) {
      const x = (hash2(k, 101, seed + 19) - 0.5) * 1.12;
      const y = (hash2(k, 211, seed + 29) - 0.5) * 1.12;
      const r = 0.010 + Math.pow(hash2(k, 307, seed + 37), 1.7) * 0.036;
      const d = r * (0.24 + hash2(k, 409, seed + 47) * 0.12);
      // Avoid large deep craters directly inside the monument text footprint
      const inPad = Math.abs(x) < 0.145 && Math.abs(y) < 0.095;
      if (inPad && r > 0.022) continue;
      craters.push({ x, y, r, d });
    }
    return craters;
  }

  function createPlotTerrainSampler(plot, basis) {
    const seed = hashSeedStr(`${plot.id || ''}_${plot.lat}_${plot.lon}`);
    const craters = generatePlotCraters(seed);

    const sampleReliefOffset = (u, v) => {
      // Gently calm crater amplitude right beneath the inscription letters so letters sit cleanly
      const padDx = Math.max(0.0, Math.abs(u) - 0.132) / 0.075;
      const padDy = Math.max(0.0, Math.abs(v) - 0.078) / 0.065;
      const padDist = Math.hypot(padDx, padDy);
      const padBlend = Math.min(1.0, Math.max(0.14, padDist * padDist * (3.0 - 2.0 * Math.min(1.0, padDist))));

      const macroUndul = (fbm2(u * 10.5, v * 10.5, seed + 13, 3) - 0.5) * (0.0022 + 0.0038 * padBlend);
      const microRegolith = (ridged2(u * 30.0, v * 30.0, seed + 59, 2) - 0.45) * (0.0011 + 0.0016 * padBlend);

      let craterDz = 0.0;
      let bowlDepth = 0.0;
      for (let i = 0; i < craters.length; i++) {
        const c = craters[i];
        const dist = Math.hypot(u - c.x, v - c.y) / c.r;
        if (dist > 1.48) continue;
        if (dist < 1.0) {
          const bowl = Math.pow(1.0 - dist * dist, 1.2) * c.d;
          craterDz -= bowl;
          bowlDepth += bowl;
        }
        if (dist >= 0.80 && dist <= 1.48) {
          const rim = Math.exp(-Math.pow((dist - 1.03) / 0.18, 2)) * (c.d * 0.30);
          craterDz += rim;
        }
      }

      // Keep macro patch cleanly elevated above orbital Moon mesh across full viewport
      const rEdge = Math.hypot(u, v);
      let edgeSink = 0.0165;
      if (rEdge > 0.52) {
        const te = Math.min(1.0, (rEdge - 0.52) / 0.12);
        edgeSink = 0.0165 - te * te * 0.025;
      }

      const rel = edgeSink + macroUndul + microRegolith + craterDz * (0.18 + 0.82 * padBlend);
      return rEdge < 0.52 ? Math.max(0.0025, rel) : rel;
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
      const latPt = Math.asin(Math.max(-1.0, Math.min(1.0, sy))) * (180 / Math.PI);
      const lonPt = Math.atan2(sx, sz) * (180 / Math.PI);
      const baseDisp = (sampleMoonDisplacement(latPt, lonPt) - 0.5) * 0.026;
      const off = baseDisp + sampleReliefOffset(u, v) + extraNormal;

      return {
        point: new THREE.Vector3(
          hx * HEART_SCALE + nx * off,
          (hy - Y0_TAUBIN) * HEART_SCALE + ny * off,
          hz * HEART_SCALE + nz * off
        ),
        normal: new THREE.Vector3(nx, ny, nz).normalize(),
        localOffset: sampleReliefOffset(u, v)
      };
    };

    return { seed, craters, sampleReliefOffset, projectToSurface };
  }

  // ---------------------------------------------------------------------------
  // Macro 3D Cratered Terrain Patch + Instanced Lunar Rocks
  // ---------------------------------------------------------------------------
  function buildMacroTerrainAndRocks(plot, bounds = null) {
    initTextures();
    const b = bounds || computeSectorBounds(parseFloat(plot.lat), parseFloat(plot.lon));
    const group = new THREE.Group();
    const basis = getPlotTangentBasis(b.lat, b.lon);
    const sampler = createPlotTerrainSampler({ ...plot, lat: b.lat, lon: b.lon }, basis);

    const patchSize = 1.28;
    const half = patchSize * 0.5;
    const seg = 112;
    const vertCount = (seg + 1) * (seg + 1);

    const positions = new Float32Array(vertCount * 3);
    const normals = new Float32Array(vertCount * 3);
    const uvs = new Float32Array(vertCount * 2);
    const colors = new Float32Array(vertCount * 3);
    const indices = [];

    // Subtle cool basaltic mineral calibration (12% influence, never pinkish mud)
    const mineral = sampleMoonMineralColor(plot.lat, plot.lon);
    const mLum = Math.max(40, (mineral.r + mineral.g + mineral.b) / 3.0);
    const minMulR = 0.88 + 0.12 * (mineral.r / mLum);
    const minMulG = 0.88 + 0.12 * (mineral.g / mLum);
    const minMulB = 0.88 + 0.12 * (mineral.b / mLum);
    const lumShift = 0.88 + 0.18 * (mLum / 255.0);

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

        uvs[idx * 2] = fu * 10.8;
        uvs[idx * 2 + 1] = fv * 10.8;

        // Ambient occlusion darkening inside crater bowls + faint ejecta brightening on rims
        const ao = Math.min(1.06, Math.max(0.58, 0.94 + (surf.localOffset - 0.0165) * 18.0));
        colors[idx * 3] = ao * minMulR * lumShift;
        colors[idx * 3 + 1] = ao * minMulG * lumShift;
        colors[idx * 3 + 2] = ao * minMulB * lumShift;
      }
    }

    for (let j = 0; j < seg; j++) {
      for (let i = 0; i < seg; i++) {
        const a = j * (seg + 1) + i;
        const b = a + 1;
        const c = a + (seg + 1);
        const d = c + 1;
        indices.push(a, b, c, b, d, c);
      }
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
    geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
    geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    geo.setIndex(indices);
    geo.computeVertexNormals();

    const mat = new THREE.MeshStandardMaterial({
      map: assets.regolithMap,
      normalMap: assets.regolithNormal,
      normalScale: new THREE.Vector2(1.75, 1.75),
      roughnessMap: assets.regolithRoughness,
      roughness: 0.94,
      metalness: 0.0,
      vertexColors: true,
      color: new THREE.Color(0xc2c6cc),
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2
    });

    const terrainMesh = new THREE.Mesh(geo, mat);
    terrainMesh.receiveShadow = true;
    terrainMesh.castShadow = false;
    terrainMesh.userData.sharedTextures = true;
    group.add(terrainMesh);

    // Scatter instanced 3D angular lunar rocks & pebbles onto the terrain
    if (assets.rockGeos.length > 0) {
      const rockMat = new THREE.MeshStandardMaterial({
        map: assets.basaltMap,
        normalMap: assets.basaltNormal,
        normalScale: new THREE.Vector2(1.6, 1.6),
        roughnessMap: assets.basaltRoughness,
        roughness: 0.90,
        metalness: 0.0,
        vertexColors: true,
        color: new THREE.Color(0xc8ccd2)
      });

      const buckets = assets.rockGeos.map(() => []);
      const dummy = new THREE.Object3D();
      const qBasis = new THREE.Quaternion();
      const mBasis = new THREE.Matrix4();

      // 1. Small sharp regolith pebbles scattered around monument margins & foreground (never inside plaque)
      for (let k = 0; k < 56; k++) {
        const u = (hash2(k, 17, sampler.seed + 701) - 0.5) * 0.34;
        const v = (hash2(k, 29, sampler.seed + 709) - 0.5) * 0.24;
        if (Math.abs(u) < 0.115 && v > -0.050 && v < 0.078 && hash2(k, 41, sampler.seed) < 0.80) continue;
        if (Math.abs(u) < 0.105 && v < -0.052 && v > -0.105) continue;
        const s = 0.0014 + Math.pow(hash2(k, 53, sampler.seed + 719), 1.6) * 0.0028;
        const surf = sampler.projectToSurface(u, v, -s * 0.18);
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
          s * (0.65 + hash2(k, 79, sampler.seed) * 0.45)
        );
        dummy.updateMatrix();
        buckets[k % buckets.length].push(dummy.matrix.clone());
      }

      // 2. Angular rocks around crater rims & mid-field terrain
      for (let k = 0; k < 56; k++) {
        const u = (hash2(k, 313, sampler.seed + 809) - 0.5) * (patchSize * 0.80);
        const v = (hash2(k, 331, sampler.seed + 821) - 0.5) * (patchSize * 0.80);
        if (Math.abs(u) < 0.16 && Math.abs(v) < 0.115) continue;
        const s = 0.0028 + Math.pow(hash2(k, 347, sampler.seed + 839), 2.2) * 0.0095;
        const surf = sampler.projectToSurface(u, v, -s * 0.22);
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
          s * (0.60 + hash2(k, 379, sampler.seed) * 0.5)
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
  // 3D Stone Glyph Layout & Basalt Slab Assembly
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

  function layoutMonumentLines(rawNames) {
    const normalized = normalizeMonumentText(rawNames);
    if (!normalized) return [];
    if (normalized.includes('\n')) {
      return normalized.split('\n').filter(Boolean).slice(0, 3);
    }

    const words = normalized.split(' ');
    if (words.length < 2) return [normalized];

    // Check explicit '&' or 'И' split first
    const ampIdx = normalized.search(/\s+[&И]\s+/);
    if (ampIdx > 0 && ampIdx < normalized.length - 2) {
      return [normalized.slice(0, ampIdx).trim(), normalized.slice(ampIdx).trim()];
    }

    // Balanced 2-line split
    let best2 = null;
    let bestDiff = Infinity;
    for (let k = 1; k < words.length; k++) {
      const a = words.slice(0, k).join(' ');
      const b = words.slice(k).join(' ');
      const diff = Math.abs(measureLineWidth(a) - measureLineWidth(b));
      if (diff < bestDiff) {
        bestDiff = diff;
        best2 = [a, b];
      }
    }

    const singleW = measureLineWidth(normalized);
    if (normalized.length <= 9 && singleW < 7.2) {
      return [normalized];
    }

    if (words.length >= 3 && Math.max(measureLineWidth(best2[0]), measureLineWidth(best2[1])) > 6.8) {
      let best3 = null;
      let bestMax = Infinity;
      for (let i = 1; i < words.length - 1; i++) {
        for (let j = i + 1; j < words.length; j++) {
          const a = words.slice(0, i).join(' ');
          const b = words.slice(i, j).join(' ');
          const c = words.slice(j).join(' ');
          const mw = Math.max(measureLineWidth(a), measureLineWidth(b), measureLineWidth(c));
          if (mw < bestMax) {
            bestMax = mw;
            best3 = [a, b, c];
          }
        }
      }
      if (best3) return best3;
    }
    return best2;
  }

  function getBasaltMaterial(style, lat, lon) {
    initTextures();
    const key = `${style || 'silver'}_${Math.round(parseFloat(lat || 0) / 10)}_${Math.round(parseFloat(lon || 0) / 10)}`;
    if (assets.basaltMatCache.has(key)) return assets.basaltMatCache.get(key);

    const stMul = computeStyleMultiplier(style);
    // Crisp cool sunlit lunar basalt palette matching reference stone monoliths
    const baseR = 1.56 * (0.94 + 0.06 * stMul.r);
    const baseG = 1.58 * (0.94 + 0.06 * stMul.g);
    const baseB = 1.62 * (0.94 + 0.06 * stMul.b);

    const mat = new THREE.MeshStandardMaterial({
      map: assets.basaltMap,
      normalMap: assets.basaltNormal,
      normalScale: new THREE.Vector2(1.75, 1.75),
      roughnessMap: assets.basaltRoughness,
      roughness: 0.88,
      metalness: 0.0,
      vertexColors: true,
      color: new THREE.Color(baseR, baseG, baseB)
    });
    assets.basaltMatCache.set(key, mat);
    return mat;
  }

  function createFallbackGlyphGeometry(ch) {
    const canvas = document.createElement('canvas');
    canvas.width = 128;
    canvas.height = 128;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#fff';
    ctx.font = '900 100px "Exo2", sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    // Simple rocky block stand-in while GLB finishes loading or for rare symbols
    const geo = new THREE.BoxGeometry(0.65, 0.95, 0.34, 6, 8, 4);
    geo.translate(0.42, 0.48, 0.14);
    const pos = geo.attributes.position;
    const cols = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      const z = pos.getZ(i);
      const ao = Math.min(1.0, Math.max(0.45, 0.55 + z * 1.4));
      cols[i * 3] = ao;
      cols[i * 3 + 1] = ao;
      cols[i * 3 + 2] = ao;
    }
    geo.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    return geo;
  }

  function buildChiseledBasaltPlaque(plot, basis, sampler) {
    const rawMsg = String(plot.message || '').trim();
    if (!rawMsg) return null;

    const text = `«${rawMsg.toUpperCase()}»`;
    const W = 640;
    const H = 140;
    const c = document.createElement('canvas');
    c.width = W;
    c.height = H;
    const ctx = c.getContext('2d', { willReadFrequently: true });

    // Wrap text cleanly up to 2 lines
    ctx.font = '800 22px "Exo2", "Exo2ExtraBold", sans-serif';
    const words = text.split(/\s+/);
    let lines = [text];
    if (ctx.measureText(text).width > W - 80 && words.length >= 2) {
      let bestK = 1;
      let bestDiff = Infinity;
      for (let k = 1; k < words.length; k++) {
        const a = words.slice(0, k).join(' ');
        const b = words.slice(k).join(' ');
        const diff = Math.abs(ctx.measureText(a).width - ctx.measureText(b).width);
        if (diff < bestDiff) {
          bestDiff = diff;
          bestK = k;
        }
      }
      lines = [words.slice(0, bestK).join(' '), words.slice(bestK).join(' ')];
    }

    let fSize = lines.length === 1 ? 22 : 19;
    while (fSize > 11) {
      ctx.font = `800 ${fSize}px "Exo2", "Exo2ExtraBold", sans-serif`;
      const widest = Math.max(...lines.map((l) => ctx.measureText(l).width));
      if (widest <= W - 76) break;
      fSize -= 1;
    }

    // Build height mask for chiseled V-carved engraving on top of basalt slab
    ctx.fillStyle = '#000000';
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = '#ffffff';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const lh = fSize * 1.24;
    const startY = H * 0.5 - ((lines.length - 1) * lh) * 0.5;
    lines.forEach((line, li) => {
      ctx.fillText(line, W * 0.5, startY + li * lh);
    });

    const maskImg = ctx.getImageData(0, 0, W, H).data;
    const albedoCanvas = document.createElement('canvas');
    albedoCanvas.width = W;
    albedoCanvas.height = H;
    const aCtx = albedoCanvas.getContext('2d');
    if (assets.basaltMap && assets.basaltMap.image) {
      aCtx.drawImage(assets.basaltMap.image, 0, 0, W, H);
    } else {
      aCtx.fillStyle = '#7c8087';
      aCtx.fillRect(0, 0, W, H);
    }
    const albImg = aCtx.getImageData(0, 0, W, H);
    const ad = albImg.data;

    const normCanvas = document.createElement('canvas');
    normCanvas.width = W;
    normCanvas.height = H;
    const nCtx = normCanvas.getContext('2d');
    const normImg = nCtx.createImageData(W, H);
    const nd = normImg.data;

    const gray = new Float32Array(W * H);
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const i = y * W + x;
        const o = i * 4;
        const chisel = maskImg[o] / 255.0;
        const baseL = (ad[o] * 0.3 + ad[o + 1] * 0.59 + ad[o + 2] * 0.11) / 255.0;
        // Sunken dark engraved groove with bright chiseled lip
        gray[i] = baseL * 0.48 - chisel * 0.72;
        const shade = chisel > 0.15 ? 0.22 + (1.0 - chisel) * 0.22 : 1.04;
        ad[o] = Math.round(ad[o] * shade);
        ad[o + 1] = Math.round(ad[o + 1] * shade);
        ad[o + 2] = Math.round(ad[o + 2] * shade);
      }
    }
    aCtx.putImageData(albImg, 0, 0);

    for (let y = 1; y < H - 1; y++) {
      for (let x = 1; x < W - 1; x++) {
        const i = y * W + x;
        const o = i * 4;
        const gx = (gray[i + 1] - gray[i - 1]) * 3.2;
        const gy = (gray[i + W] - gray[i - W]) * 3.2;
        let nx = -gx;
        let ny = gy;
        let nz = 1.0;
        const len = Math.hypot(nx, ny, nz) || 1.0;
        nx /= len;
        ny /= len;
        nz /= len;
        nd[o] = Math.round((nx * 0.5 + 0.5) * 255);
        nd[o + 1] = Math.round((ny * 0.5 + 0.5) * 255);
        nd[o + 2] = Math.round((nz * 0.5 + 0.5) * 255);
        nd[o + 3] = 255;
      }
    }
    nCtx.putImageData(normImg, 0, 0);

    const mapTex = new THREE.CanvasTexture(albedoCanvas);
    mapTex.colorSpace = THREE.SRGBColorSpace;
    mapTex.anisotropy = 8;
    const normTex = new THREE.CanvasTexture(normCanvas);
    normTex.anisotropy = 8;

    // Sculpted 3D fractured basalt stone slab geometry embedded into lunar ground
    const slabW = 0.188;
    const slabH = 0.038;
    const slabD = 0.0085;
    const geo = new THREE.BoxGeometry(slabW, slabH, slabD, 22, 6, 3);
    const pos = geo.attributes.position;
    const cols = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      let x = pos.getX(i);
      let y = pos.getY(i);
      let z = pos.getZ(i);
      const nx = x / (slabW * 0.5);
      const ny = y / (slabH * 0.5);
      const nz = (z + slabD * 0.5) / slabD;
      const edgeF = Math.max(Math.abs(nx), Math.abs(ny));
      const rock = fbm2(x * 42.0, y * 42.0, sampler.seed + 551, 3) - 0.5;
      const chip = ridged2(x * 28.0, y * 28.0, sampler.seed + 577, 2) - 0.5;

      // Taper slightly upward and chip outer rock slab perimeter
      if (edgeF > 0.72) {
        x += nx * rock * 0.009 - nx * nz * 0.005;
        y += ny * rock * 0.006 - ny * nz * 0.003;
      }
      z += (rock * 0.0014 + chip * 0.0012) * (0.3 + 0.7 * nz);
      if (nz > 0.85 && edgeF > 0.88) z -= 0.0018 * (edgeF - 0.88) * 8.0;

      pos.setXYZ(i, x, y, z);
      const ao = Math.min(1.0, Math.max(0.45, 0.50 + nz * 0.52));
      cols[i * 3] = ao;
      cols[i * 3 + 1] = ao;
      cols[i * 3 + 2] = ao;
    }
    geo.setAttribute('color', new THREE.BufferAttribute(cols, 3));
    geo.computeVertexNormals();

    const sideMat = getBasaltMaterial(plot.style, plot.lat, plot.lon);
    const topMat = new THREE.MeshStandardMaterial({
      map: mapTex,
      normalMap: normTex,
      normalScale: new THREE.Vector2(1.4, 1.4),
      roughnessMap: assets.basaltRoughness,
      roughness: 0.90,
      metalness: 0.0,
      vertexColors: true,
      color: new THREE.Color(0xe6e8ec)
    });

    // BoxGeometry material groups: +X, -X, +Y, -Y, +Z (top engraved face), -Z
    const slabMesh = new THREE.Mesh(geo, [sideMat, sideMat, sideMat, sideMat, topMat, sideMat]);
    const surf = sampler.projectToSurface(0.0, -0.078, slabD * 0.20);
    const basisMat = new THREE.Matrix4().makeBasis(basis.tangent, basis.bitangent, surf.normal);
    const qRot = new THREE.Quaternion().setFromRotationMatrix(basisMat);
    const qTilt = new THREE.Quaternion().setFromAxisAngle(basis.tangent, -0.045);
    slabMesh.position.copy(surf.point);
    slabMesh.quaternion.copy(qTilt).multiply(qRot);
    slabMesh.castShadow = true;
    slabMesh.receiveShadow = true;
    slabMesh.userData.disposeTextures = [mapTex, normTex];
    return slabMesh;
  }

  function populatePlot3DMonument(plotGroup, plot, bounds = null) {
    // Clean previous 3D monument children cleanly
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
    const hitGeo = new THREE.PlaneGeometry(0.32, 0.20);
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

    // 2. Sculpted 3D Lunar Stone Letters
    const lines = layoutMonumentLines(plot.names);
    const missingChars = new Set();
    if (lines.length > 0) {
      const tracking = 0.045;
      const lineStep = 1.34;
      const lineWidths = lines.map((l) => measureLineWidth(l, tracking));
      const maxLineW = Math.max(...lineWidths, 1.0);
      const totalUnscaledH = 1.0 + (lines.length - 1) * lineStep;

      const maxWorldW = 0.235;
      const maxWorldH = plot.message ? 0.112 : 0.140;
      const charScale = Math.min(0.058, maxWorldW / maxLineW, maxWorldH / totalUnscaledH);

      const centerV = plot.message ? 0.024 : 0.0;
      const topBaselineV = centerV + (totalUnscaledH * charScale) * 0.5 - charScale;
      const basaltMat = getBasaltMaterial(plot.style, plot.lat, plot.lon);
      const mBasis = new THREE.Matrix4().makeBasis(basis.tangent, basis.bitangent, basis.nVec);
      const qBasis = new THREE.Quaternion().setFromRotationMatrix(mBasis);

      let globalIdx = 0;
      lines.forEach((line, li) => {
        const lw = lineWidths[li] * charScale;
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
            geo = createFallbackGlyphGeometry(ch);
            isShared = false;
            if (assets.manifest && assets.manifest.glyphs[ch]) {
              missingChars.add(ch);
            }
          }

          const uMid = cursorU + (adv * 0.5) * charScale;
          // Sample left, center, right terrain heights along glyph footprint so base stays firmly buried
          const sOrigin = sampler.projectToSurface(cursorU, baseV, 0.0);
          const sLeft = sampler.projectToSurface(cursorU + adv * 0.15 * charScale, baseV + 0.15 * charScale, 0.0);
          const sCenter = sampler.projectToSurface(uMid, baseV + 0.45 * charScale, 0.0);
          const sRight = sampler.projectToSurface(cursorU + adv * 0.85 * charScale, baseV + 0.15 * charScale, 0.0);
          const minOffset = Math.min(sOrigin.localOffset, sLeft.localOffset, sCenter.localOffset, sRight.localOffset);
          const anchorSurf = sampler.projectToSurface(cursorU, baseV, (minOffset - sOrigin.localOffset) - 0.0008);

          // Deterministic subtle per-letter organic variation
          const h1 = hash2(globalIdx, li * 17 + 3, sampler.seed + 31);
          const h2 = hash2(globalIdx, li * 29 + 7, sampler.seed + 67);
          const h3 = hash2(globalIdx, li * 43 + 11, sampler.seed + 97);

          const mesh = new THREE.Mesh(geo, basaltMat);
          mesh.userData.sharedGeometry = isShared;
          mesh.userData.sharedMaterial = true;

          const qYaw = new THREE.Quaternion().setFromAxisAngle(basis.nVec, (h1 - 0.5) * 0.055);
          const qPitch = new THREE.Quaternion().setFromAxisAngle(basis.tangent, (h2 - 0.5) * 0.032);
          mesh.position.copy(anchorSurf.point);
          mesh.quaternion.copy(qYaw).multiply(qPitch).multiply(qBasis);

          const sDepth = charScale * (1.06 + (h3 - 0.5) * 0.22);
          const sXY = charScale * (0.98 + (h1 - 0.5) * 0.04);
          mesh.scale.set(sXY, sXY, sDepth);

          mesh.castShadow = Boolean(plotGroup.userData && plotGroup.userData.castMacroShadow);
          mesh.receiveShadow = false;
          plotGroup.add(mesh);

          cursorU += (adv + tracking) * charScale;
          globalIdx++;
        }
      });
    }

    // 3. Real 3D Fractured Basalt Plaque for Certificate Message
    const plaque = buildChiseledBasaltPlaque(plot, basis, sampler);
    if (plaque) {
      plaque.castShadow = Boolean(plotGroup.userData && plotGroup.userData.castMacroShadow);
      plotGroup.add(plaque);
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
    buildMacroTerrainAndRocks,
    populatePlot3DMonument
  };
}
