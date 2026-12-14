import * as THREE from './libs/three.module.js';
import { OrbitControls } from './libs/OrbitControls.js';

// ============================================================================
// 1. Gabriel Taubin 3D Algebraic Heart Surface (Approved & Fixed)
// ============================================================================
// F(x, y, z) = (x^2 + 2.25 z^2 + y^2 - 1)^3 - x^2 y^3 - 0.1125 z^2 y^3 = 0
const Y0_TAUBIN = 0.15;
const HEART_SCALE = 3.8;
const STORAGE_KEY = 'moon_of_love_plots_v15';

// CADASTRAL SECTOR GRID CONSTANTS
const TOTAL_ROWS = 1000;
const TOTAL_COLS = 1000;
const TOTAL_PLOTS = TOTAL_ROWS * TOTAL_COLS;
const LAT_MIN = -80.0;
const LAT_MAX = 80.0;
const LON_MIN = -180.0;
const LON_MAX = 180.0;
const SECTOR_D_LAT = 4.0; // 4 degrees latitude per visible sector
const SECTOR_D_LON = 8.0; // 8 degrees longitude per visible sector

function F_taubin(x, y, z) {
  const a = x * x + 2.25 * z * z + y * y - 1.0;
  const y3 = y * y * y;
  return a * a * a - x * x * y3 - 0.1125 * z * z * y3;
}

// Ray-intersection from center (0, Y0_TAUBIN, 0)
function getTaubinSurfacePoint(dx, dy, dz) {
  let r_lo = 0.0, r_hi = 2.5;
  for (let step = 0; step < 20; step++) {
    const mid = 0.5 * (r_lo + r_hi);
    if (F_taubin(dx * mid, Y0_TAUBIN + dy * mid, dz * mid) < 0) {
      r_lo = mid;
    } else {
      r_hi = mid;
    }
  }
  const r = 0.5 * (r_lo + r_hi);
  return [dx * r, Y0_TAUBIN + dy * r, dz * r];
}

// Exact analytic surface normal with smooth bottom tip blending
function getTaubinNormal(x, y, z) {
  const val = x * x + 2.25 * z * z + y * y - 1.0;
  const val2 = val * val;
  const y2 = y * y;
  const y3 = y2 * y;
  let nx = 6.0 * val2 * x - 2.0 * x * y3;
  let ny = 6.0 * val2 * y - 3.0 * x * x * y2 - 0.3375 * z * z * y2;
  let nz = 13.5 * val2 * z - 0.225 * z * y3;
  const len = Math.sqrt(nx * nx + ny * ny + nz * nz);
  if (len > 0.00001) {
    nx /= len; ny /= len; nz /= len;
  } else {
    nx = 0; ny = 1; nz = 0;
  }

  // Smooth blending near bottom tip
  if (y < -0.5) {
    const rx = x;
    const ry = y - Y0_TAUBIN;
    const rz = z;
    const rlen = Math.sqrt(rx * rx + ry * ry + rz * rz);
    const rdx = rx / rlen;
    const rdy = ry / rlen;
    const rdz = rz / rlen;

    const blend = Math.min(1.0, (-0.5 - y) / 0.45) * 0.45;
    nx = nx * (1.0 - blend) + rdx * blend;
    ny = ny * (1.0 - blend) + rdy * blend;
    nz = nz * (1.0 - blend) + rdz * blend;
    const fl = Math.sqrt(nx * nx + ny * ny + nz * nz);
    nx /= fl; ny /= fl; nz /= fl;
  }

  return [nx, ny, nz];
}

// Convert Lunar Latitude/Longitude to exact 3D coordinates on the Heart-Moon
function getHeartSurfacePoint(latDeg, lonDeg, scale = HEART_SCALE) {
  const latRad = latDeg * (Math.PI / 180);
  const lonRad = lonDeg * (Math.PI / 180);
  const cosLat = Math.cos(latRad);
  const sx = cosLat * Math.sin(lonRad);
  const sy = Math.sin(latRad);
  const sz = cosLat * Math.cos(lonRad);

  const [hx, hy, hz] = getTaubinSurfacePoint(sx, sy, sz);
  return [hx * scale, (hy - Y0_TAUBIN) * scale, hz * scale];
}

function getHeartSurfaceNormal(latDeg, lonDeg) {
  const latRad = latDeg * (Math.PI / 180);
  const lonRad = lonDeg * (Math.PI / 180);
  const cosLat = Math.cos(latRad);
  const sx = cosLat * Math.sin(lonRad);
  const sy = Math.sin(latRad);
  const sz = cosLat * Math.cos(lonRad);

  const [hx, hy, hz] = getTaubinSurfacePoint(sx, sy, sz);
  return getTaubinNormal(hx, hy, hz);
}

// ============================================================================
// 2. 1,000,000 Cadastral Plot Mathematics & Cell Boundary Calibration
// ============================================================================
function computeSectorBounds(lat, lon) {
  const row = Math.floor((lat - LAT_MIN) / SECTOR_D_LAT);
  const col = Math.floor((lon - LON_MIN) / SECTOR_D_LON);

  const lat0 = LAT_MIN + row * SECTOR_D_LAT;
  const lat1 = lat0 + SECTOR_D_LAT;
  const lon0 = LON_MIN + col * SECTOR_D_LON;
  const lon1 = lon0 + SECTOR_D_LON;

  const centerLat = 0.5 * (lat0 + lat1);
  const centerLon = 0.5 * (lon0 + lon1);

  // Exact 4 corner 3D points of this sector on the lunar rock
  const pBL = getHeartSurfacePoint(lat0, lon0);
  const pBR = getHeartSurfacePoint(lat0, lon1);
  const pTR = getHeartSurfacePoint(lat1, lon1);
  const pTL = getHeartSurfacePoint(lat1, lon0);
  const pCenter = getHeartSurfacePoint(centerLat, centerLon);

  const plotNum = Math.abs(row * 1000 + col + 1);
  const quadId = centerLat >= 0
    ? (centerLon >= 0 ? 'AMORE' : 'CUPID')
    : (centerLon >= 0 ? 'VENUS' : 'AURA');
  const plotId = `SEC-${quadId.substring(0, 2)}-${String(plotNum).padStart(7, '0')}`;

  return {
    plotId,
    row,
    col,
    quadrant: `SECTOR-${quadId}`,
    lat: centerLat.toFixed(2),
    lon: centerLon.toFixed(2),
    lat0, lat1, lon0, lon1,
    corners: [pBL, pBR, pTR, pTL],
    pos: pCenter
  };
}

function computeParcel3x3Bounds(lat, lon) {
  const row = Math.floor((lat - LAT_MIN) / SECTOR_D_LAT);
  const col = Math.floor((lon - LON_MIN) / SECTOR_D_LON);

  const lat0 = LAT_MIN + (row - 1) * SECTOR_D_LAT;
  const lat1 = LAT_MIN + (row + 2) * SECTOR_D_LAT;
  const lon0 = LON_MIN + (col - 1) * SECTOR_D_LON;
  const lon1 = LON_MIN + (col + 2) * SECTOR_D_LON;

  const centerLat = 0.5 * (lat0 + lat1);
  const centerLon = 0.5 * (lon0 + lon1);
  const pCenter = getHeartSurfacePoint(centerLat, centerLon);

  return {
    row,
    col,
    lat0,
    lat1,
    lon0,
    lon1,
    centerLat,
    centerLon,
    pos: pCenter
  };
}

function calculateCoordsFromPoint(point) {
  const hx = point.x / HEART_SCALE;
  const hy = point.y / HEART_SCALE + Y0_TAUBIN;
  const hz = point.z / HEART_SCALE;

  const rx = hx;
  const ry = hy - Y0_TAUBIN;
  const rz = hz;
  const rl = Math.sqrt(rx * rx + ry * ry + rz * rz);
  const dx = rx / rl;
  const dy = ry / rl;
  const dz = rz / rl;

  const lat = Math.asin(Math.max(-1.0, Math.min(1.0, dy))) * (180 / Math.PI);
  let lon = Math.atan2(dx, dz) * (180 / Math.PI);
  if (lon < -180) lon += 360;
  if (lon > 180) lon -= 360;

  return computeSectorBounds(lat, lon);
}

function generateRandomCoords() {
  const lat = Math.random() * 140 - 70;
  const lon = Math.random() * 350 - 175;
  return computeSectorBounds(lat, lon);
}

// Spherified Cube Mesh Generator (No pole singularities, uniform quads, seamless UVs)
function createHeartGeometry(subdiv = 36, scale = HEART_SCALE) {
  const faces = [
    { n: [0, 0, 1], u: [0, 1, 0], r: [1, 0, 0] },   // +Z (front)
    { n: [0, 0, -1], u: [0, 1, 0], r: [-1, 0, 0] }, // -Z (back)
    { n: [1, 0, 0], u: [0, 1, 0], r: [0, 0, -1] },  // +X (right)
    { n: [-1, 0, 0], u: [0, 1, 0], r: [0, 0, 1] },  // -X (left)
    { n: [0, 1, 0], u: [0, 0, -1], r: [1, 0, 0] },  // +Y (top)
    { n: [0, -1, 0], u: [0, 0, 1], r: [1, 0, 0] }   // -Y (bottom)
  ];

  const positions = [];
  const normals = [];
  const uvs = [];
  const indices = [];

  let vertCount = 0;

  for (const face of faces) {
    for (let j = 0; j < subdiv; j++) {
      const v0_f = (j / subdiv) * 2.0 - 1.0;
      const v1_f = ((j + 1) / subdiv) * 2.0 - 1.0;

      for (let i = 0; i < subdiv; i++) {
        const u0_f = (i / subdiv) * 2.0 - 1.0;
        const u1_f = ((i + 1) / subdiv) * 2.0 - 1.0;

        const quadCorners = [
          [u0_f, v0_f], // 0: Bottom-Left
          [u1_f, v0_f], // 1: Bottom-Right
          [u0_f, v1_f], // 2: Top-Left
          [u1_f, v1_f]  // 3: Top-Right
        ];

        const pts = [];
        const nms = [];
        const uvsArr = [];

        let poleCornerIdx = -1;
        for (let k = 0; k < 4; k++) {
          const [uc, vc] = quadCorners[k];
          const cx = face.n[0] + face.r[0] * uc + face.u[0] * vc;
          const cy = face.n[1] + face.r[1] * uc + face.u[1] * vc;
          const cz = face.n[2] + face.r[2] * uc + face.u[2] * vc;

          const invLen = 1.0 / Math.sqrt(cx * cx + cy * cy + cz * cz);
          const sx = cx * invLen;
          const sy = cy * invLen;
          const sz = cz * invLen;

          const [hx, hy, hz] = getTaubinSurfacePoint(sx, sy, sz);
          const [nx, ny, nz] = getTaubinNormal(hx, hy, hz);

          // Spherical mapping matching prime meridian on +Z, aligned with exact cadastral geometry:
          const rx = hx;
          const ry = hy - Y0_TAUBIN;
          const rz = hz;
          const rl = Math.sqrt(rx * rx + ry * ry + rz * rz);
          const dx = rx / Math.max(0.0001, rl);
          const dy = ry / Math.max(0.0001, rl);
          const dz = rz / Math.max(0.0001, rl);

          const r_xz = Math.sqrt(dx * dx + dz * dz);
          let u, v;
          if (r_xz < 0.0005) {
            poleCornerIdx = k;
            u = 0.0;
            v = dy > 0 ? 1.0 : 0.0;
          } else {
            u = (Math.atan2(dx, dz) / (2.0 * Math.PI) + 0.5) % 1.0;
            if (u < 0) u += 1.0;
            v = Math.asin(Math.max(-1.0, Math.min(1.0, dy))) / Math.PI + 0.5;
          }

          pts.push([hx * scale, (hy - Y0_TAUBIN) * scale, hz * scale]);
          nms.push([nx, ny, nz]);
          uvsArr.push([u, v]);
        }

        // If a corner is at the exact pole, blend its u from the other 3 corners of this quad
        if (poleCornerIdx >= 0) {
          const otherUs = [];
          for (let k = 0; k < 4; k++) {
            if (k !== poleCornerIdx) otherUs.push(uvsArr[k][0]);
          }
          if (Math.max(...otherUs) - Math.min(...otherUs) > 0.5) {
            for (let k = 0; k < otherUs.length; k++) {
              if (otherUs[k] < 0.5) otherUs[k] += 1.0;
            }
          }
          let avgU = (otherUs[0] + otherUs[1] + otherUs[2]) / 3.0;
          if (avgU >= 1.0) avgU -= 1.0;
          uvsArr[poleCornerIdx][0] = avgU;
        }

        // Seam fix on back face and antimeridian crossing
        const uVals = [uvsArr[0][0], uvsArr[1][0], uvsArr[2][0], uvsArr[3][0]];
        if (Math.max(...uVals) - Math.min(...uVals) > 0.5) {
          for (const uv of uvsArr) {
            if (uv[0] < 0.5) uv[0] += 1.0;
          }
        }

        // 2 Triangles: (0, 1, 2) and (1, 3, 2)
        const quadIdxs = [0, 1, 2, 1, 3, 2];
        for (const idx of quadIdxs) {
          positions.push(...pts[idx]);
          normals.push(...nms[idx]);
          uvs.push(...uvsArr[idx]);
          indices.push(vertCount++);
        }
      }
    }
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);

  return geometry;
}

// ============================================================================
// 3. Default Seed Plots & Storage
// ============================================================================
const DEFAULT_PLOTS = [
  {
    id: 'SEC-LV-0000001',
    names: 'Я тебя люблю',
    message: 'Вечное каменное признание на поверхности Луны.',
    lat: '2.0',
    lon: '0.0',
    date: '2026-02-14',
    style: 'gold'
  },
  {
    id: 'SEC-AM-0588563',
    names: 'Алексей & Мария',
    message: 'Наша любовь ярче всех звезд галактики.',
    lat: '5.0',
    lon: '15.0',
    date: '2026-03-08',
    style: 'gold'
  },
  {
    id: 'SEC-CU-0653406',
    names: 'Данил & Катя',
    message: 'Вместе навсегда в бесконечной вселенной.',
    lat: '-8.0',
    lon: '20.0',
    date: '2026-04-12',
    style: 'silver'
  },
  {
    id: 'SEC-VE-0387635',
    names: 'Сергей & Анна',
    message: 'Гравировка в лунном базальте на миллиарды лет.',
    lat: '-4.0',
    lon: '-25.0',
    date: '2026-05-01',
    style: 'gold'
  },
  {
    id: 'SEC-AU-0346406',
    names: 'Максим & Елена',
    message: 'Космическое счастье и бесконечная любовь.',
    lat: '10.0',
    lon: '-15.0',
    date: '2026-06-12',
    style: 'silver'
  }
];

let plots = [];
try {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved) {
    const parsed = JSON.parse(saved);
    DEFAULT_PLOTS.forEach(dp => {
      if (!parsed.some(p => p.id === dp.id)) {
        parsed.push(dp);
      }
    });
    plots = parsed;
  } else {
    plots = DEFAULT_PLOTS.slice();
  }
} catch (e) {
  plots = DEFAULT_PLOTS.slice();
}

// Ensure accurate 3D surface points and sector bounds for all plots
plots.forEach(plot => {
  const bounds = computeSectorBounds(parseFloat(plot.lat), parseFloat(plot.lon));
  if (!plot.id) plot.id = bounds.plotId;
  plot.pos = bounds.pos;
  plot.corners = bounds.corners;
  plot.row = bounds.row;
  plot.col = bounds.col;
});

// ============================================================================
// 4. Scene & 3D Master Surface Setup
// ============================================================================
let scene, camera, renderer, controls;
let heartMoonMesh, pinsGroup, gridLinesGroup, microGridGroup, selectionMarker;
let activeCellBorder = null;
let isSelectingPlot = false;
let selectedCoordinates = null;
let currentCameraTarget = null;
let activePlotForCard = null;
let isGridVisible = false;
let currentZoomMode = 'orbit'; // 'orbit' | 'macro' | 'top'

// Planet Earth in celestial background
let earthGroup, earthMesh, earthCloudsMesh;

// Dynamic macro stage elements (Rover tracks & surface lighting)
let macroStageGroup = null;
let groundSpotLight = null;
let haloMesh = null;

// Preload authentic monolithic stone monument textures
const MONUMENT_REV = 'v20';
const stoneMonumentImages = {
  'SEC-LV-0000001': new Image(),
  'SEC-AM-0588563': new Image(),
  'SEC-CU-0653406': new Image(),
  'SEC-VE-0387635': new Image(),
  'SEC-AU-0346406': new Image()
};
const STONE_MONUMENT_SRCS = {
  'SEC-LV-0000001': 'assembled_ya_tebya_lyublyu.png?v=' + MONUMENT_REV,
  'SEC-AM-0588563': 'assembled_alexey_maria.png?v=' + MONUMENT_REV,
  'SEC-CU-0653406': 'assembled_danil_katya.png?v=' + MONUMENT_REV,
  'SEC-VE-0387635': 'assembled_sergey_anna.png?v=' + MONUMENT_REV,
  'SEC-AU-0346406': 'assembled_maxim_elena.png?v=' + MONUMENT_REV
};
for (const [plotId, img] of Object.entries(stoneMonumentImages)) {
  img.onload = () => {
    updatePlotDecal(plotId);
  };
  img.onerror = () => {
    img.datasetFailed = '1';
    updatePlotDecal(plotId);
  };
  img.src = STONE_MONUMENT_SRCS[plotId];
}

// Non-blocking preload of modular lunar rock alphabet atlas (stone_alphabet/)
const STONE_ALPHABET_REV = 'v3';
const stoneAlphabet = {
  manifest: null,
  images: new Map(),
  loadedCount: 0,
  totalCount: 0,
  fullyLoaded: false
};
let customStoneRefreshTimer = null;

function getHeroMonumentImage(plot) {
  if (!plot || !stoneMonumentImages) return null;
  let stoneImg = stoneMonumentImages[plot.id] || null;
  if (!stoneImg) {
    const upperNames = (plot.names || '').toUpperCase();
    if (upperNames.includes('Я ТЕБЯ ЛЮБЛЮ')) stoneImg = stoneMonumentImages['SEC-LV-0000001'];
    else if (upperNames.includes('АЛЕКСЕЙ') && upperNames.includes('МАРИЯ')) stoneImg = stoneMonumentImages['SEC-AM-0588563'];
    else if (upperNames.includes('ДАНИЛ') && upperNames.includes('КАТЯ')) stoneImg = stoneMonumentImages['SEC-CU-0653406'];
    else if (upperNames.includes('СЕРГЕЙ') && upperNames.includes('АННА')) stoneImg = stoneMonumentImages['SEC-VE-0387635'];
    else if (upperNames.includes('МАКСИМ') && upperNames.includes('ЕЛЕНА')) stoneImg = stoneMonumentImages['SEC-AU-0346406'];
  }
  return stoneImg;
}

function scheduleCustomStoneRefresh() {
  if (customStoneRefreshTimer) clearTimeout(customStoneRefreshTimer);
  customStoneRefreshTimer = setTimeout(() => {
    customStoneRefreshTimer = null;
    if (!pinsGroup || !Array.isArray(plots)) return;
    plots.forEach(plot => {
      const heroImg = getHeroMonumentImage(plot);
      if (heroImg && heroImg.complete && heroImg.naturalWidth > 0) return;
      updatePlotDecal(plot.id);
    });
  }, 120);
}

function preloadStoneAlphabet() {
  fetch(`stone_alphabet/manifest.json?v=${STONE_ALPHABET_REV}`)
    .then(res => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json();
    })
    .then(manifest => {
      if (!manifest || !manifest.glyphs) return;
      stoneAlphabet.manifest = manifest;
      const entries = Object.entries(manifest.glyphs);
      stoneAlphabet.totalCount = entries.length;
      if (entries.length === 0) {
        stoneAlphabet.fullyLoaded = true;
        return;
      }

      let finished = 0;
      const markFinished = () => {
        finished++;
        if (finished >= entries.length) {
          stoneAlphabet.fullyLoaded = true;
        }
        scheduleCustomStoneRefresh();
      };

      for (const [ch, meta] of entries) {
        const img = new Image();
        img.decoding = 'async';
        const record = { img, loaded: false, failed: false, shadowCanvas: null, stoneCanvas: null };
        stoneAlphabet.images.set(ch, record);
        img.onload = () => {
          record.loaded = true;
          stoneAlphabet.loadedCount++;
          markFinished();
        };
        img.onerror = () => {
          record.failed = true;
          markFinished();
        };
        img.src = `stone_alphabet/${meta.file}?v=${STONE_ALPHABET_REV}`;
      }
    })
    .catch(() => {
      // Keep procedural drawDynamicStoneInscription fallback silently active
    });
}
setTimeout(preloadStoneAlphabet, 250);

// Lightweight micro-regolith grain source for procedural carved lunar rock
let lunarMicroGrainData = null;
const lunarMicroGrainImg = new Image();
lunarMicroGrainImg.src = 'textures/lunar_micro_detail.jpg';
lunarMicroGrainImg.onload = () => {
  const w = 512;
  const h = 512;
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const cctx = c.getContext('2d');
  cctx.drawImage(lunarMicroGrainImg, 0, 0, w, h);
  lunarMicroGrainData = { w, h, data: cctx.getImageData(0, 0, w, h).data };
  schedulePinsRefresh();
};

// Cached samplers for Moon mineral palette & elevation displacement
let moonMineralBuffer = null;
let moonDispBuffer = null;
let pinsRefreshTimer = null;

function schedulePinsRefresh() {
  if (pinsRefreshTimer) clearTimeout(pinsRefreshTimer);
  pinsRefreshTimer = setTimeout(() => {
    pinsRefreshTimer = null;
    if (typeof createPins === 'function') createPins();
  }, 140);
}

function sampleMoonMineralColor(latDeg, lonDeg) {
  const lat = parseFloat(latDeg) || 0;
  const lon = parseFloat(lonDeg) || 0;
  if (!moonMineralBuffer) return { r: 142, g: 122, b: 120 };
  const { w, h, data } = moonMineralBuffer;
  const u = ((lon / 360.0 + 0.5) % 1.0 + 1.0) % 1.0;
  const v = THREE.MathUtils.clamp(lat / 180.0 + 0.5, 0.0, 1.0);
  const cx = Math.floor(u * (w - 1));
  const cy = Math.floor((1.0 - v) * (h - 1));
  let sr = 0, sg = 0, sb = 0, cnt = 0;
  for (let dy = -2; dy <= 2; dy++) {
    const yy = THREE.MathUtils.clamp(cy + dy, 0, h - 1);
    for (let dx = -3; dx <= 3; dx++) {
      const xx = (cx + dx + w) % w;
      const idx = (yy * w + xx) * 4;
      sr += data[idx];
      sg += data[idx + 1];
      sb += data[idx + 2];
      cnt++;
    }
  }
  return { r: sr / cnt, g: sg / cnt, b: sb / cnt };
}

function sampleMoonDisplacement(latDeg, lonDeg) {
  if (!moonDispBuffer) return 0.5;
  const { w, h, data } = moonDispBuffer;
  const u = ((lonDeg / 360.0 + 0.5) % 1.0 + 1.0) % 1.0;
  const v = THREE.MathUtils.clamp(latDeg / 180.0 + 0.5, 0.0, 1.0);
  const fx = u * (w - 1);
  const fy = (1.0 - v) * (h - 1);
  const x0 = Math.floor(fx);
  const y0 = Math.floor(fy);
  const x1 = (x0 + 1) % w;
  const y1 = Math.min(h - 1, y0 + 1);
  const tx = fx - x0;
  const ty = fy - y0;
  const g00 = data[(y0 * w + x0) * 4] / 255.0;
  const g10 = data[(y0 * w + x1) * 4] / 255.0;
  const g01 = data[(y1 * w + x0) * 4] / 255.0;
  const g11 = data[(y1 * w + x1) * 4] / 255.0;
  return (g00 * (1 - tx) + g10 * tx) * (1 - ty) + (g01 * (1 - tx) + g11 * tx) * ty;
}

function updatePlotDecal(plotId) {
  if (!pinsGroup) return;
  pinsGroup.children.forEach(group => {
    if (group.userData && group.userData.id === plotId) {
      const mesh = group.children.find(c => c.isMesh && !c.userData.isHitProxy);
      if (mesh && mesh.material) {
        if (mesh.material.map) mesh.material.map.dispose();
        if (mesh.material.normalMap) mesh.material.normalMap.dispose();
        if (mesh.material.displacementMap) mesh.material.displacementMap.dispose();
        const maps = createGroundEngravingMaps(group.userData);
        mesh.material.map = maps.map;
        mesh.material.normalMap = maps.normalMap;
        mesh.material.displacementMap = maps.displacementMap;
        mesh.material.needsUpdate = true;
      }
    }
  });
}

// Moon Material
let nasaMaterial;
const raycaster = new THREE.Raycaster();
const mouse = new THREE.Vector2();

function initScene() {
  const container = document.getElementById('canvas-container');

  scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x0a0b10, 0.012);

  camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 0.01, 1000);
  camera.position.set(0, 0, 16);

  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.95;
  container.appendChild(renderer.domElement);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.05;
  controls.minDistance = 5.0;
  controls.maxDistance = 35.0;
  controls.autoRotate = true;
  controls.autoRotateSpeed = -0.45;

  setupLighting();
  createStarfield();
  createPlanetEarth();
  initMaterialsAndHeartMoon();
  createSectorGrid();
  createPins();
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(() => {
      schedulePinsRefresh();
    });
  }
  setupEventListeners();

  animate();
  updateStats();

  // Handle URL deep links (e.g. ?plot=SEC-AM-#0588438 or ?grid=1)
  const urlParams = new URLSearchParams(window.location.search);
  if (urlParams.get('grid') === '1') {
    toggleSectorGrid();
  }
  if (urlParams.get('view') === 'top') {
    setTimeout(resetToTopView, 150);
  } else if (urlParams.get('view') === 'macro') {
    setTimeout(focusRandomPlot, 250);
  } else if (urlParams.get('view') === 'back') {
    camera.position.set(0, 0, -16);
    camera.lookAt(0, 0, 0);
    controls.target.set(0, 0, 0);
  }
  const targetPlotId = urlParams.get('plot');
  if (targetPlotId) {
    const foundPlot = plots.find(p => p.id === targetPlotId || p.id.includes(targetPlotId));
    if (foundPlot) {
      const isInstant = urlParams.get('instant') === '1';
      if (isInstant) {
        showLoveCard(foundPlot);
        focusPlot(foundPlot, true);
      } else {
        setTimeout(() => {
          showLoveCard(foundPlot);
          focusPlot(foundPlot);
        }, 200);
      }
    }
  }
}

function setupLighting() {
  // Balanced ambient & hemisphere lighting preserving crater contrast and preventing highlight washout
  const hemiLight = new THREE.HemisphereLight(0xe8f0fc, 0x181a24, 0.32);
  scene.add(hemiLight);

  const ambientLight = new THREE.AmbientLight(0xd0d8e6, 0.22);
  scene.add(ambientLight);

  // Grazing key light for front hemisphere: produces deep shadows in craters
  const frontKeyLight = new THREE.DirectionalLight(0xfffaee, 1.65);
  frontKeyLight.position.set(34, 12, 24);
  scene.add(frontKeyLight);

  const frontFillLight = new THREE.DirectionalLight(0x98b4d8, 0.55);
  frontFillLight.position.set(-28, -10, 22);
  scene.add(frontFillLight);

  // Grazing raking lights for back hemisphere: ensures farside is well lit with sharp crater relief and no blowout
  const backKeyLight = new THREE.DirectionalLight(0xf0f5ff, 1.45);
  backKeyLight.position.set(-36, 12, -22);
  scene.add(backKeyLight);

  const backFillLight = new THREE.DirectionalLight(0x90a8c8, 0.45);
  backFillLight.position.set(30, -12, -26);
  scene.add(backFillLight);

  // Top lighting for upper lobes and cleft
  const topCrownLight = new THREE.DirectionalLight(0xffffff, 0.90);
  topCrownLight.position.set(0, 30, 6);
  topCrownLight.target.position.set(0, 0, 0);
  scene.add(topCrownLight);
  scene.add(topCrownLight.target);

  // Bottom tip fill
  const bottomLight = new THREE.DirectionalLight(0x9eb2cc, 0.50);
  bottomLight.position.set(0, -28, 0);
  scene.add(bottomLight);
}

function createStarfield() {
  const starCount = 3800;
  const starGeo = new THREE.BufferGeometry();
  const positions = new Float32Array(starCount * 3);
  const colors = new Float32Array(starCount * 3);

  // Circular star texture with sharp core and smooth glow falloff
  const starCanvas = document.createElement('canvas');
  starCanvas.width = 64;
  starCanvas.height = 64;
  const sCtx = starCanvas.getContext('2d');
  const grad = sCtx.createRadialGradient(32, 32, 0, 32, 32, 32);
  grad.addColorStop(0, 'rgba(255, 255, 255, 1)');
  grad.addColorStop(0.15, 'rgba(255, 255, 255, 0.9)');
  grad.addColorStop(0.4, 'rgba(220, 235, 255, 0.45)');
  grad.addColorStop(0.8, 'rgba(160, 200, 255, 0.12)');
  grad.addColorStop(1, 'rgba(0, 0, 0, 0)');
  sCtx.fillStyle = grad;
  sCtx.beginPath();
  sCtx.arc(32, 32, 32, 0, Math.PI * 2);
  sCtx.fill();
  const starTexture = new THREE.CanvasTexture(starCanvas);

  // Authentic spectral class color definitions (Planckian temperatures)
  // O/B: Ice-blue, A: Pure white, F/G: Light yellow-cream, K: Warm amber, M: Red dwarf
  const spectralPalette = [
    [0.72, 0.85, 1.0],  // O/B
    [0.95, 0.98, 1.0],  // A
    [1.0, 0.96, 0.88],  // F/G
    [1.0, 0.82, 0.62],  // K
    [1.0, 0.68, 0.52]   // M
  ];

  // Galactic plane orientation: tilted by 62 degrees relative to Y axis
  const cosTilt = Math.cos(62 * Math.PI / 180);
  const sinTilt = Math.sin(62 * Math.PI / 180);

  for (let i = 0; i < starCount; i++) {
    const isMilkyWay = i < 2400;
    const radius = 190 + Math.random() * 220;

    let px, py, pz;
    if (isMilkyWay) {
      // Clustered along galactic disc with Gaussian elevation falloff
      const theta = Math.random() * Math.PI * 2;
      const discWidth = (Math.random() - 0.5) * 0.28 + (Math.random() - 0.5) * 0.28;
      const lx = Math.cos(theta);
      const ly = discWidth;
      const lz = Math.sin(theta);
      const len = Math.sqrt(lx * lx + ly * ly + lz * lz);
      // Rotate by galactic tilt
      const rx = lx / len;
      const ry = (ly * cosTilt - lz * sinTilt) / len;
      const rz = (ly * sinTilt + lz * cosTilt) / len;
      px = rx * radius;
      py = ry * radius;
      pz = rz * radius;
    } else {
      // Isotropic celestial field
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(Math.random() * 2 - 1);
      px = radius * Math.sin(phi) * Math.cos(theta);
      py = radius * Math.sin(phi) * Math.sin(theta);
      pz = radius * Math.cos(phi);
    }

    positions[i * 3] = px;
    positions[i * 3 + 1] = py;
    positions[i * 3 + 2] = pz;

    // Pick spectral class based on authentic stellar population frequency
    const rPick = Math.random();
    let sc = spectralPalette[1]; // A (default white)
    if (rPick < 0.12) sc = spectralPalette[0];      // O/B
    else if (rPick < 0.38) sc = spectralPalette[1]; // A
    else if (rPick < 0.78) sc = spectralPalette[2]; // F/G
    else if (rPick < 0.92) sc = spectralPalette[3]; // K
    else sc = spectralPalette[4];                   // M

    // Subtle magnitude dimming variation
    const mag = 0.55 + Math.random() * 0.45;
    colors[i * 3] = sc[0] * mag;
    colors[i * 3 + 1] = sc[1] * mag;
    colors[i * 3 + 2] = sc[2] * mag;
  }

  starGeo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  starGeo.setAttribute('color', new THREE.BufferAttribute(colors, 3));

  const starMat = new THREE.PointsMaterial({
    size: 2.2,
    map: starTexture,
    vertexColors: true,
    transparent: true,
    opacity: 0.95,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    fog: false
  });

  const stars = new THREE.Points(starGeo, starMat);
  scene.add(stars);

  // Bright Anchor Navigation Stars with subtle 4-point cross diffraction spikes
  createAnchorStars();
}

function createAnchorStars() {
  const spikeCanvas = document.createElement('canvas');
  spikeCanvas.width = 64;
  spikeCanvas.height = 64;
  const ctx = spikeCanvas.getContext('2d');

  // Radial core
  const g = ctx.createRadialGradient(32, 32, 0, 32, 32, 14);
  g.addColorStop(0, 'rgba(255, 255, 255, 1.0)');
  g.addColorStop(0.3, 'rgba(235, 245, 255, 0.8)');
  g.addColorStop(1, 'rgba(0, 0, 0, 0)');
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(32, 32, 14, 0, Math.PI * 2);
  ctx.fill();

  // Subtle 4-point diffraction spike lines
  ctx.strokeStyle = 'rgba(220, 240, 255, 0.45)';
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.moveTo(32, 2); ctx.lineTo(32, 62);
  ctx.moveTo(2, 32); ctx.lineTo(62, 32);
  ctx.stroke();

  const spikeTex = new THREE.CanvasTexture(spikeCanvas);
  const count = 75;
  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);

  for (let i = 0; i < count; i++) {
    const r = 210 + Math.random() * 150;
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(Math.random() * 2 - 1);
    pos[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    pos[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
    pos[i * 3 + 2] = r * Math.cos(phi);

    const cPick = Math.random();
    if (cPick > 0.6) {
      col[i * 3] = 0.85; col[i * 3 + 1] = 0.95; col[i * 3 + 2] = 1.0;
    } else if (cPick > 0.3) {
      col[i * 3] = 1.0; col[i * 3 + 1] = 0.95; col[i * 3 + 2] = 0.88;
    } else {
      col[i * 3] = 1.0; col[i * 3 + 1] = 0.78; col[i * 3 + 2] = 0.55;
    }
  }

  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));

  const mat = new THREE.PointsMaterial({
    size: 5.2,
    map: spikeTex,
    vertexColors: true,
    transparent: true,
    opacity: 0.92,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    fog: false
  });

  const anchorStars = new THREE.Points(geo, mat);
  scene.add(anchorStars);
}

// Distant Photorealistic Planet Earth in Celestial Sky
function createPlanetEarth() {
  earthGroup = new THREE.Group();
  earthGroup.position.set(33, 13, -65);

  const textureLoader = new THREE.TextureLoader();

  // Load 4K photorealistic textures
  const dayMap = textureLoader.load('textures/earth_hd/earth_day_4k.jpg');
  dayMap.colorSpace = THREE.SRGBColorSpace;

  const roughnessMap = textureLoader.load('textures/earth_hd/earth_roughness_4k.jpg');

  const cloudsMap = textureLoader.load('textures/earth_hd/earth_clouds_smooth_4k.png');

  const sunWorldDir = new THREE.Vector3(40, 20, 45).normalize();

  // 1. Earth Surface PBR Shader (Daylight + Ocean Soft Sheen + Cosmic Deep Black Night)
  const earthGeo = new THREE.SphereGeometry(7.2, 128, 128);
  const earthMat = new THREE.ShaderMaterial({
    uniforms: {
      uDayMap: { value: dayMap },
      uRoughnessMap: { value: roughnessMap },
      uSunDirWorld: { value: sunWorldDir }
    },
    vertexShader: `
      varying vec3 vNormal;
      varying vec3 vViewPosition;
      varying vec3 vSunDirView;
      varying vec2 vUv;
      uniform vec3 uSunDirWorld;

      void main() {
        vUv = uv;
        vNormal = normalize(normalMatrix * normal);
        vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
        vViewPosition = -mvPosition.xyz;
        vSunDirView = normalize((viewMatrix * vec4(uSunDirWorld, 0.0)).xyz);
        gl_Position = projectionMatrix * mvPosition;
      }
    `,
    fragmentShader: `
      uniform sampler2D uDayMap;
      uniform sampler2D uRoughnessMap;

      varying vec3 vNormal;
      varying vec3 vViewPosition;
      varying vec3 vSunDirView;
      varying vec2 vUv;

      void main() {
        vec3 normal = normalize(vNormal);
        vec3 viewDir = normalize(vViewPosition);
        vec3 sunDir = normalize(vSunDirView);

        vec3 dayColor = texture2D(uDayMap, vUv).rgb;
        float roughness = texture2D(uRoughnessMap, vUv).r;

        float nDotL = dot(normal, sunDir);

        // Day illumination: smooth physical cosine falloff
        float dayFactor = smoothstep(-0.02, 0.20, nDotL);

        // Soft ocean sheen: only on water (roughness < 0.85)
        float isWater = smoothstep(0.92, 0.70, roughness);
        vec3 halfVec = normalize(sunDir + viewDir);
        float nDotH = max(0.0, dot(normal, halfVec));
        float specTerm = pow(nDotH, 32.0) * 0.30 * isWater * smoothstep(0.0, 0.15, nDotL);
        vec3 oceanGlint = vec3(0.85, 0.94, 1.0) * specTerm;

        vec3 dayLit = dayColor * (0.01 + 1.25 * max(0.0, nDotL)) + oceanGlint;

        // Clean, deep cosmic black on night crescent (no noisy flickering speckles)
        vec3 finalColor = dayLit * dayFactor;
        gl_FragColor = vec4(finalColor, 1.0);
      }
    `,
    fog: false
  });
  earthMesh = new THREE.Mesh(earthGeo, earthMat);
  earthMesh.rotation.z = 23.4 * (Math.PI / 180); // Earth axial tilt
  earthMesh.rotation.y = -0.55;
  earthGroup.add(earthMesh);

  // 2. High-Resolution Dynamic Clouds Layer (Smooth, non-granular cloud deck with soft feathering)
  const cloudsGeo = new THREE.SphereGeometry(7.222, 128, 128);
  const cloudsMat = new THREE.ShaderMaterial({
    uniforms: {
      uCloudsMap: { value: cloudsMap },
      uSunDirWorld: { value: sunWorldDir }
    },
    vertexShader: `
      varying vec3 vNormal;
      varying vec3 vSunDirView;
      varying vec2 vUv;
      uniform vec3 uSunDirWorld;

      void main() {
        vUv = uv;
        vNormal = normalize(normalMatrix * normal);
        vSunDirView = normalize((viewMatrix * vec4(uSunDirWorld, 0.0)).xyz);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform sampler2D uCloudsMap;
      varying vec3 vNormal;
      varying vec3 vSunDirView;
      varying vec2 vUv;

      void main() {
        vec3 normal = normalize(vNormal);
        vec3 sunDir = normalize(vSunDirView);
        vec4 cloudSample = texture2D(uCloudsMap, vUv);

        float nDotL = dot(normal, sunDir);
        float light = 1.20 * max(0.0, nDotL);
        vec3 cloudColor = vec3(0.97, 0.98, 1.0) * light;

        float dayFactor = smoothstep(-0.02, 0.18, nDotL);
        float alpha = cloudSample.a * 0.88 * dayFactor;
        gl_FragColor = vec4(cloudColor, alpha);
      }
    `,
    transparent: true,
    blending: THREE.NormalBlending,
    depthWrite: false,
    fog: false
  });
  earthCloudsMesh = new THREE.Mesh(cloudsGeo, cloudsMat);
  earthCloudsMesh.rotation.z = 23.4 * (Math.PI / 180);
  earthCloudsMesh.rotation.y = -0.55;
  earthGroup.add(earthCloudsMesh);

  // 3. Physical Rayleigh Atmospheric Scattering Shell (Atmospheric blue limb glow on sunlit horizon)
  const atmosGeo = new THREE.SphereGeometry(7.242, 128, 128);
  const atmosMat = new THREE.ShaderMaterial({
    uniforms: {
      uSunDirWorld: { value: sunWorldDir }
    },
    vertexShader: `
      varying vec3 vNormal;
      varying vec3 vViewDir;
      varying vec3 vSunDirView;
      uniform vec3 uSunDirWorld;

      void main() {
        vNormal = normalize(normalMatrix * normal);
        vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
        vViewDir = normalize(-mvPosition.xyz);
        vSunDirView = normalize((viewMatrix * vec4(uSunDirWorld, 0.0)).xyz);
        gl_Position = projectionMatrix * mvPosition;
      }
    `,
    fragmentShader: `
      varying vec3 vNormal;
      varying vec3 vViewDir;
      varying vec3 vSunDirView;

      void main() {
        vec3 normal = normalize(vNormal);
        vec3 viewDir = normalize(vViewDir);
        vec3 sunDir = normalize(vSunDirView);

        // Thin, delicate Rayleigh limb falloff
        float rim = 1.0 - max(0.0, dot(normal, viewDir));
        float atmosphere = pow(rim, 3.6);

        // Illumination: strictly illuminated crescent, absolute black on night hemisphere
        float sunDot = max(0.0, dot(normal, sunDir));
        float dayFactor = smoothstep(0.02, 0.30, sunDot);

        vec3 dayAtmosphereColor = vec3(0.24, 0.62, 1.0);
        float alpha = atmosphere * dayFactor * 0.90;

        gl_FragColor = vec4(dayAtmosphereColor, alpha);
      }
    `,
    transparent: true,
    blending: THREE.AdditiveBlending,
    side: THREE.FrontSide,
    depthWrite: false,
    fog: false
  });
  const atmosMesh = new THREE.Mesh(atmosGeo, atmosMat);
  earthGroup.add(atmosMesh);

  scene.add(earthGroup);
}

// Initialize Master Mineral 3D Moon (Artemis 2 Mineral Calibrated Surface with Physical Relief)
function initMaterialsAndHeartMoon() {
  // Higher tessellation (subdiv = 64) for smooth 3D displacement relief across the heart geometry
  const geometry = createHeartGeometry(64, HEART_SCALE);
  const textureLoader = new THREE.TextureLoader();

  const syncMineralBuffer = (img) => {
    if (!img) return;
    const cw = 512, ch = 256;
    const c = document.createElement('canvas');
    c.width = cw; c.height = ch;
    const cctx = c.getContext('2d');
    cctx.drawImage(img, 0, 0, cw, ch);
    moonMineralBuffer = { w: cw, h: ch, data: cctx.getImageData(0, 0, cw, ch).data };
    schedulePinsRefresh();
  };

  // Master Artemis 2 Mineral Color Mosaic (progressive 1K instant load -> seamless 4K upgrade)
  const moonMineral1k = textureLoader.load('textures/moon_mineral_1k.jpg', (tex) => {
    syncMineralBuffer(tex.image);
  });
  moonMineral1k.colorSpace = THREE.SRGBColorSpace;
  moonMineral1k.wrapS = THREE.RepeatWrapping;
  moonMineral1k.wrapT = THREE.ClampToEdgeWrapping;

  textureLoader.load('textures/moon_mineral_4k.jpg', (tex4k) => {
    tex4k.colorSpace = THREE.SRGBColorSpace;
    tex4k.wrapS = THREE.RepeatWrapping;
    tex4k.wrapT = THREE.ClampToEdgeWrapping;
    if (nasaMaterial) {
      nasaMaterial.map = tex4k;
      nasaMaterial.needsUpdate = true;
    }
    syncMineralBuffer(tex4k.image);
  });

  const makeFlatPlaceholderTex = (r, g, b, a = 255) => {
    const tex = new THREE.DataTexture(new Uint8Array([r, g, b, a]), 1, 1, THREE.RGBAFormat);
    tex.needsUpdate = true;
    return tex;
  };
  const neutralNormalTex = makeFlatPlaceholderTex(128, 128, 255, 255);
  const neutralDispTex = makeFlatPlaceholderTex(128, 128, 128, 255);
  let nasaShaderUniforms = null;

  textureLoader.load('textures/moon_normal_clean.jpg', (tex) => {
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
    if (nasaMaterial) {
      nasaMaterial.normalMap = tex;
      nasaMaterial.needsUpdate = true;
    }
  });

  textureLoader.load('textures/moon_displacement_clean.jpg', (tex) => {
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
    if (nasaMaterial) {
      nasaMaterial.displacementMap = tex;
      nasaMaterial.needsUpdate = true;
    }
    const img = tex.image;
    if (img) {
      const cw = 1024, ch = 512;
      const c = document.createElement('canvas');
      c.width = cw; c.height = ch;
      const cctx = c.getContext('2d');
      cctx.drawImage(img, 0, 0, cw, ch);
      moonDispBuffer = { w: cw, h: ch, data: cctx.getImageData(0, 0, cw, ch).data };
      schedulePinsRefresh();
    }
  });

  let loadedMicroDetail = neutralDispTex;
  textureLoader.load('textures/lunar_micro_detail.jpg', (tex) => {
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.anisotropy = 16;
    loadedMicroDetail = tex;
    if (nasaShaderUniforms) nasaShaderUniforms.uMicroDetailMap.value = tex;
  });

  let loadedMicroNormal = neutralNormalTex;
  textureLoader.load('textures/lunar_micro_normal.jpg', (tex) => {
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.anisotropy = 16;
    loadedMicroNormal = tex;
    if (nasaShaderUniforms) nasaShaderUniforms.uMicroNormalMap.value = tex;
  });

  nasaMaterial = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    roughness: 0.94,
    metalness: 0.0,
    map: moonMineral1k,
    normalMap: neutralNormalTex,
    normalScale: new THREE.Vector2(0.85, 0.85),
    displacementMap: neutralDispTex,
    displacementScale: 0.026,
    displacementBias: -0.013
  });

  // Seamless distance-adaptive macro micro-regolith shader:
  // Preserves 100% approved Artemis 2 look from orbit, resolves crisp micro-craters & pebbles on macro zoom
  nasaMaterial.onBeforeCompile = (shader) => {
    nasaShaderUniforms = shader.uniforms;
    shader.uniforms.uMicroDetailMap = { value: loadedMicroDetail };
    shader.uniforms.uMicroNormalMap = { value: loadedMicroNormal };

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
        float macroFadeAlbedo = 1.0 - smoothstep(0.75, 4.2, length(vViewPosition));
        if (macroFadeAlbedo > 0.001) {
          float det1 = texture2D(uMicroDetailMap, vMapUv * vec2(72.0, 36.0)).r - 0.5;
          float det2 = texture2D(uMicroDetailMap, vMapUv * vec2(216.0, 108.0)).r - 0.5;
          float microAlbedMod = (det1 * 0.65 + det2 * 0.55) * macroFadeAlbedo;
          diffuseColor.rgb = clamp(diffuseColor.rgb * (1.0 + microAlbedMod * 0.44), 0.0, 1.0);
        }`
      )
      .replace(
        '#include <normal_fragment_maps>',
        `#ifdef USE_NORMALMAP_TANGENTSPACE
          vec3 mapN = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
          mapN.xy *= normalScale;
          float macroFadeNorm = 1.0 - smoothstep(0.75, 4.2, length(vViewPosition));
          if (macroFadeNorm > 0.001) {
            vec3 mn1 = texture2D(uMicroNormalMap, vNormalMapUv * vec2(72.0, 36.0)).xyz * 2.0 - 1.0;
            vec3 mn2 = texture2D(uMicroNormalMap, vNormalMapUv * vec2(216.0, 108.0)).xyz * 2.0 - 1.0;
            mapN.xy += (mn1.xy * 0.62 + mn2.xy * 0.58) * macroFadeNorm * 0.92;
          }
          normal = normalize( tbn * mapN );
        #else
          #include <normal_fragment_maps>
        #endif`
      );
  };

  heartMoonMesh = new THREE.Mesh(geometry, nasaMaterial);
  scene.add(heartMoonMesh);

  // Atmospheric Heart Glow Halo
  const haloGeo = createHeartGeometry(24, HEART_SCALE * 1.025);
  const haloMat = new THREE.MeshBasicMaterial({
    color: 0x5fa8e5,
    transparent: true,
    opacity: 0.06,
    side: THREE.BackSide,
    blending: THREE.AdditiveBlending
  });
  haloMesh = new THREE.Mesh(haloGeo, haloMat);
  scene.add(haloMesh);

  // Selection marker
  const markerGeo = new THREE.RingGeometry(0.12, 0.16, 32);
  const markerMat = new THREE.MeshBasicMaterial({
    color: 0xe5b95f,
    side: THREE.DoubleSide,
    transparent: true,
    opacity: 0.95
  });
  selectionMarker = new THREE.Mesh(markerGeo, markerMat);
  selectionMarker.visible = false;
  scene.add(selectionMarker);

  // Micro-grid group for Macro parcel inspection
  microGridGroup = new THREE.Group();
  scene.add(microGridGroup);
}

// ============================================================================
// 5. Cadastral Sectors Coordinate Grid (Global & Macro Local Grid)
// ============================================================================
function createSectorGrid() {
  gridLinesGroup = new THREE.Group();
  const linePoints = [];

  // Parallels every 4 degrees from -72 to 72 (matching cadastral sectors)
  for (let lat = -72; lat <= 72; lat += 4) {
    for (let lon = -180; lon < 180; lon += 4) {
      const p1 = getHeartSurfacePoint(lat, lon);
      const p2 = getHeartSurfacePoint(lat, lon + 4);
      const n1 = getHeartSurfaceNormal(lat, lon);
      const n2 = getHeartSurfaceNormal(lat, lon + 4);

      linePoints.push(
        p1[0] + n1[0] * 0.012, p1[1] + n1[1] * 0.012, p1[2] + n1[2] * 0.012,
        p2[0] + n2[0] * 0.012, p2[1] + n2[1] * 0.012, p2[2] + n2[2] * 0.012
      );
    }
  }

  // Meridians every 8 degrees from -180 to 180
  for (let lon = -180; lon < 180; lon += 8) {
    for (let lat = -72; lat < 72; lat += 4) {
      const p1 = getHeartSurfacePoint(lat, lon);
      const p2 = getHeartSurfacePoint(lat + 4, lon);
      const n1 = getHeartSurfaceNormal(lat, lon);
      const n2 = getHeartSurfaceNormal(lat + 4, lon);

      linePoints.push(
        p1[0] + n1[0] * 0.012, p1[1] + n1[1] * 0.012, p1[2] + n1[2] * 0.012,
        p2[0] + n2[0] * 0.012, p2[1] + n2[1] * 0.012, p2[2] + n2[2] * 0.012
      );
    }
  }

  const gridGeo = new THREE.BufferGeometry();
  gridGeo.setAttribute('position', new THREE.Float32BufferAttribute(linePoints, 3));
  const gridMat = new THREE.LineBasicMaterial({
    color: 0x5fa8e5,
    transparent: true,
    opacity: 0.32,
    blending: THREE.AdditiveBlending
  });

  const gridLines = new THREE.LineSegments(gridGeo, gridMat);
  gridLinesGroup.add(gridLines);
  gridLinesGroup.visible = false;
  scene.add(gridLinesGroup);
}

// In Macro Zoom Mode: Render neighboring cadastral sectors around the active parcel
function renderLocalMicroGrid(bounds) {
  while (microGridGroup.children.length > 0) {
    const obj = microGridGroup.children[0];
    microGridGroup.remove(obj);
    if (obj.geometry) obj.geometry.dispose();
  }

  const r0 = bounds.row - 1;
  const r1 = bounds.row + 1;
  const c0 = bounds.col - 1;
  const c1 = bounds.col + 1;

  const neighborPoints = [];

  for (let r = r0; r <= r1; r++) {
    for (let c = c0; c <= c1; c++) {
      const lat_a = LAT_MIN + r * SECTOR_D_LAT;
      const lat_b = lat_a + SECTOR_D_LAT;
      const lon_a = LON_MIN + c * SECTOR_D_LON;
      const lon_b = lon_a + SECTOR_D_LON;

      const p0 = getHeartSurfacePoint(lat_a, lon_a);
      const p1 = getHeartSurfacePoint(lat_a, lon_b);
      const p2 = getHeartSurfacePoint(lat_b, lon_b);
      const p3 = getHeartSurfacePoint(lat_b, lon_a);

      const n0 = getHeartSurfaceNormal(lat_a, lon_a);
      const n1 = getHeartSurfaceNormal(lat_a, lon_b);
      const n2 = getHeartSurfaceNormal(lat_b, lon_b);
      const n3 = getHeartSurfaceNormal(lat_b, lon_a);

      const off = 0.0052;
      neighborPoints.push(
        p0[0] + n0[0]*off, p0[1] + n0[1]*off, p0[2] + n0[2]*off,
        p1[0] + n1[0]*off, p1[1] + n1[1]*off, p1[2] + n1[2]*off,

        p1[0] + n1[0]*off, p1[1] + n1[1]*off, p1[2] + n1[2]*off,
        p2[0] + n2[0]*off, p2[1] + n2[1]*off, p2[2] + n2[2]*off,

        p2[0] + n2[0]*off, p2[1] + n2[1]*off, p2[2] + n2[2]*off,
        p3[0] + n3[0]*off, p3[1] + n3[1]*off, p3[2] + n3[2]*off,

        p3[0] + n3[0]*off, p3[1] + n3[1]*off, p3[2] + n3[2]*off,
        p0[0] + n0[0]*off, p0[1] + n0[1]*off, p0[2] + n0[2]*off
      );
    }
  }

  const neighGeo = new THREE.BufferGeometry();
  neighGeo.setAttribute('position', new THREE.Float32BufferAttribute(neighborPoints, 3));
  const neighMat = new THREE.LineBasicMaterial({
    color: 0x5fa8e5,
    transparent: true,
    opacity: 0.35,
    blending: THREE.AdditiveBlending
  });
  const neighLines = new THREE.LineSegments(neighGeo, neighMat);
  neighLines.visible = isGridVisible;
  microGridGroup.add(neighLines);
}

// ============================================================================
// 6. Inscriptions Layer (Strictly Calibrated Within Segment Boundaries)
// ============================================================================
// Build compact orthographic tangent-projected 3D mesh (16:9) without spherical bending or polar trapezoid distortion
function createTangentPlotGeometry(latDeg, lonDeg, cellW = 0.36, cellH = 0.2025, subdivU = 48, subdivV = 27) {
  const positions = [];
  const normals = [];
  const uvs = [];
  const indices = [];

  const centerLat = parseFloat(latDeg) || 0;
  const centerLon = parseFloat(lonDeg) || 0;
  const cPt = getHeartSurfacePoint(centerLat, centerLon);
  const cNorm = getHeartSurfaceNormal(centerLat, centerLon);

  const nVec = new THREE.Vector3(cNorm[0], cNorm[1], cNorm[2]).normalize();
  let up = new THREE.Vector3(0, 1, 0);
  if (Math.abs(nVec.dot(up)) > 0.85) up = new THREE.Vector3(0, 0, 1);
  const tangent = new THREE.Vector3().crossVectors(up, nVec).normalize();
  const bitangent = new THREE.Vector3().crossVectors(nVec, tangent).normalize();

  for (let j = 0; j <= subdivV; j++) {
    const v = j / subdivV;
    const dy = (v - 0.5) * cellH;

    for (let i = 0; i <= subdivU; i++) {
      const u = i / subdivU;
      const dx = (u - 0.5) * cellW;

      const px = cPt[0] + dx * tangent.x + dy * bitangent.x;
      const py = cPt[1] + dx * tangent.y + dy * bitangent.y;
      const pz = cPt[2] + dx * tangent.z + dy * bitangent.z;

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
      const dispElev = (sampleMoonDisplacement(latPt, lonPt) - 0.5) * 0.026;
      const off = dispElev + 0.0054;

      positions.push(
        hx * HEART_SCALE + nx * off,
        (hy - Y0_TAUBIN) * HEART_SCALE + ny * off,
        hz * HEART_SCALE + nz * off
      );
      normals.push(nx, ny, nz);
      uvs.push(u, v);
    }
  }

  for (let j = 0; j < subdivV; j++) {
    for (let i = 0; i < subdivU; i++) {
      const a = j * (subdivU + 1) + i;
      const b = j * (subdivU + 1) + (i + 1);
      const c = (j + 1) * (subdivU + 1) + i;
      const d = (j + 1) * (subdivU + 1) + (i + 1);

      indices.push(a, b, c);
      indices.push(b, d, c);
    }
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);
  return geometry;
}

// ============================================================================
// Procedural 3D Lunar Rock Sculpting & Mineral Color Harmony Helpers
// ============================================================================
function hash2D(ix, iy, seed) {
  let n = Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041);
  n = (n ^ (n >>> 13)) | 0;
  n = Math.imul(n, 1274126177);
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
}

function valueNoise2D(x, y, seed) {
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = x - ix;
  const fy = y - iy;
  const ux = fx * fx * (3 - 2 * fx);
  const uy = fy * fy * (3 - 2 * fy);
  const a = hash2D(ix, iy, seed);
  const b = hash2D(ix + 1, iy, seed);
  const c = hash2D(ix, iy + 1, seed);
  const d = hash2D(ix + 1, iy + 1, seed);
  return (a * (1 - ux) + b * ux) * (1 - uy) + (c * (1 - ux) + d * ux) * uy;
}

function fbmRock(x, y, seed, octaves = 4) {
  let sum = 0;
  let amp = 0.5;
  let freq = 1.0;
  let norm = 0;
  for (let o = 0; o < octaves; o++) {
    sum += amp * valueNoise2D(x * freq, y * freq, seed + o * 97);
    norm += amp;
    amp *= 0.5;
    freq *= 2.07;
  }
  return sum / norm;
}

function fbmRidged(x, y, seed, octaves = 3) {
  let sum = 0;
  let amp = 0.5;
  let freq = 1.0;
  let norm = 0;
  for (let o = 0; o < octaves; o++) {
    const v = 1.0 - Math.abs(valueNoise2D(x * freq, y * freq, seed + o * 131) * 2.0 - 1.0);
    sum += amp * v * v;
    norm += amp;
    amp *= 0.5;
    freq *= 2.15;
  }
  return sum / norm;
}

function layoutTextLines(ctx, rawText, fontSpecBuilder, maxW, startSize, minSize, maxLines = 2) {
  const clean = String(rawText || '').trim().replace(/\s+/g, ' ');
  if (!clean) return { lines: [], fontSize: startSize };

  // Prefer natural explicit breaks (& / + / newline) before wrapping
  const trySplitTwo = (str) => {
    const ampIdx = str.search(/\s+[&+и]\s+/i);
    if (ampIdx > 1 && ampIdx < str.length - 3) {
      return [str.slice(0, ampIdx).trim(), str.slice(ampIdx).trim()];
    }
    const words = str.split(' ');
    if (words.length < 2) return [str];
    let bestSplit = 1;
    let bestDiff = Infinity;
    for (let k = 1; k < words.length; k++) {
      const a = words.slice(0, k).join(' ');
      const b = words.slice(k).join(' ');
      const diff = Math.abs(a.length - b.length);
      if (diff < bestDiff) {
        bestDiff = diff;
        bestSplit = k;
      }
    }
    return [words.slice(0, bestSplit).join(' '), words.slice(bestSplit).join(' ')];
  };

  let chosenLines = clean.includes('\n')
    ? clean.split('\n').map(s => s.trim()).filter(Boolean).slice(0, maxLines)
    : null;

  if (!chosenLines) {
    ctx.font = fontSpecBuilder(startSize);
    const singleW = ctx.measureText(clean).width;
    if (maxLines > 1 && (singleW > maxW * 0.92 || (clean.length >= 11 && /\s/.test(clean)))) {
      chosenLines = trySplitTwo(clean);
    } else {
      chosenLines = [clean];
    }
  }

  let fontSize = startSize;
  while (fontSize > minSize) {
    ctx.font = fontSpecBuilder(fontSize);
    const widest = Math.max(...chosenLines.map(l => ctx.measureText(l).width));
    if (widest <= maxW) break;
    fontSize -= 4;
  }
  return { lines: chosenLines, fontSize };
}

function computeStyleMultiplier(style) {
  if (style === 'gold') return { r: 1.06, g: 1.00, b: 0.90 };
  if (style === 'neon') return { r: 0.92, g: 1.03, b: 1.12 };
  return { r: 1.00, g: 1.00, b: 1.00 };
}

function drawDynamicStoneInscription(ctx, plot, centerX, centerY, maxW = 1240, maxH = 580) {
  const upper = String(plot.names || '').toUpperCase().trim();
  if (!upper) return;

  const fontBuilder = (sz) => `900 ${sz}px "Exo2", "Exo2ExtraBold", "Arial Black", sans-serif`;
  const maxLines = 2;
  const startSz = upper.length <= 14 ? 190 : 165;
  const { lines, fontSize: rawSize } = layoutTextLines(ctx, upper, fontBuilder, maxW, startSz, 62, maxLines);
  if (!lines.length) return;

  const lineHeight = Math.round(rawSize * 1.16);
  const blockH = lineHeight * lines.length;
  const fontSize = blockH > maxH ? Math.floor(rawSize * (maxH / blockH)) : rawSize;
  const effLineH = Math.round(fontSize * 1.16);

  // Measure tight padded work box so full native resolution computes cleanly in ~20ms
  ctx.save();
  ctx.font = fontBuilder(fontSize);
  const widest = Math.min(maxW, Math.ceil(Math.max(...lines.map(l => ctx.measureText(l).width))));
  const pad = Math.max(42, Math.round(fontSize * 0.30));
  const bw = Math.min(ctx.canvas.width, widest + pad * 2);
  const bh = Math.min(ctx.canvas.height - 60, effLineH * lines.length + pad * 2);
  ctx.restore();

  const work = document.createElement('canvas');
  work.width = bw;
  work.height = bh;
  const wctx = work.getContext('2d');
  wctx.clearRect(0, 0, bw, bh);
  wctx.font = fontBuilder(fontSize);
  wctx.textAlign = 'center';
  wctx.textBaseline = 'middle';
  wctx.fillStyle = '#ffffff';

  const totalTextH = effLineH * lines.length;
  const startY = bh / 2 - totalTextH / 2 + effLineH / 2 - 4;
  lines.forEach((line, idx) => {
    const lw = wctx.measureText(line).width;
    const scaleX = lw > bw - pad * 1.6 ? (bw - pad * 1.6) / lw : 1.0;
    wctx.save();
    wctx.translate(bw / 2, startY + idx * effLineH);
    wctx.scale(scaleX, 1.0);
    wctx.fillText(line, 0, 0);
    wctx.restore();
  });

  const srcImg = wctx.getImageData(0, 0, bw, bh);
  const src = srcImg.data;
  const N = bw * bh;

  // Deterministic seed per plot
  let seed = 1337;
  for (let i = 0; i < upper.length; i++) seed = (Math.imul(seed ^ upper.charCodeAt(i), 16777619)) >>> 0;

  // 1. Erode letter silhouette with rock fracture crags (eliminates clean digital curves)
  const mask = new Float32Array(N);
  for (let y = 0; y < bh; y++) {
    for (let x = 0; x < bw; x++) {
      const idx = y * bw + x;
      const a = src[idx * 4 + 3] / 255.0;
      if (a <= 0.01) continue;
      // Only perturb perimeter pixels cleanly
      const crack = fbmRock(x * 0.065, y * 0.065, seed + 11, 3);
      const chip = fbmRidged(x * 0.14, y * 0.14, seed + 23, 2);
      const eroded = a + (crack - 0.48) * 0.45 - (1.0 - chip) * 0.18;
      mask[idx] = eroded > 0.34 ? 1.0 : 0.0;
    }
  }

  // 2. Two-pass Chamfer distance-from-edge transform inside rock glyphs
  const dist = new Float32Array(N);
  const INF = 1e4;
  for (let i = 0; i < N; i++) dist[i] = mask[i] > 0.5 ? INF : 0.0;

  for (let y = 1; y < bh - 1; y++) {
    const row = y * bw;
    for (let x = 1; x < bw - 1; x++) {
      const i = row + x;
      if (dist[i] === 0) continue;
      let d = dist[i];
      d = Math.min(d, dist[i - 1] + 1.0, dist[i - bw] + 1.0, dist[i - bw - 1] + 1.414, dist[i - bw + 1] + 1.414);
      dist[i] = d;
    }
  }
  for (let y = bh - 2; y >= 1; y--) {
    const row = y * bw;
    for (let x = bw - 2; x >= 1; x--) {
      const i = row + x;
      if (dist[i] === 0) continue;
      let d = dist[i];
      d = Math.min(d, dist[i + 1] + 1.0, dist[i + bw] + 1.0, dist[i + bw - 1] + 1.414, dist[i + bw + 1] + 1.414);
      dist[i] = d;
    }
  }

  // 3. Build Flat-Topped Quarry Plateau + Voronoi Fracture Heightfield H
  const bevelW = Math.max(9.0, fontSize * 0.115);
  const maxHStone = Math.max(20.0, fontSize * 0.22);
  const height = new Float32Array(N);
  const crackMap = new Float32Array(N);
  const grainMap = new Float32Array(N);

  const gW = lunarMicroGrainData ? lunarMicroGrainData.w : 0;
  const gH = lunarMicroGrainData ? lunarMicroGrainData.h : 0;
  const gPix = lunarMicroGrainData ? lunarMicroGrainData.data : null;

  for (let y = 0; y < bh; y++) {
    for (let x = 0; x < bw; x++) {
      const i = y * bw + x;
      const d = dist[i];
      let grain = 0.5;
      if (gPix) {
        const gx = (x * 2) % gW;
        const gy = (y * 2) % gH;
        grain = gPix[(gy * gW + gx) * 4] / 255.0;
      } else {
        grain = fbmRock(x * 0.25, y * 0.25, seed + 77, 3);
      }
      grainMap[i] = grain;

      if (d <= 0.0) continue;
      const t = Math.min(1.0, d / bevelW);
      // Steep chiseled stone edge -> flat weathered monolith top
      const slabProfile = t * t * (3.0 - 2.0 * t);

      // Deep basalt rock cracks + irregular stone surface bumps
      const ridge = fbmRidged(x * 0.045, y * 0.045, seed + 41, 3);
      const fissure = Math.max(0.0, (ridge - 0.66) * 2.8);
      const macroBump = (fbmRock(x * 0.032, y * 0.032, seed + 59, 3) - 0.5) * 8.5;
      const microPits = (grain - 0.5) * 9.5;

      crackMap[i] = fissure;
      height[i] = Math.max(1.5, slabProfile * maxHStone + (macroBump + microPits - fissure * 9.0) * Math.min(1.0, d / 3.0));
    }
  }

  // 4. Solar Illumination (upper-right sun matching frontKeyLight -> casts shadows bottom-left)
  let lx = 0.62, ly = -0.46, lz = 0.63;
  const lLen = Math.hypot(lx, ly, lz);
  lx /= lLen; ly /= lLen; lz /= lLen;

  const mineral = sampleMoonMineralColor(plot.lat, plot.lon);
  const mLum = Math.max(24, (mineral.r + mineral.g + mineral.b) / 3.0);
  const cR = mineral.r / mLum, cG = mineral.g / mLum, cB = mineral.b / mLum;
  const stMul = computeStyleMultiplier(plot.style);
  const baseScale = Math.min(0.95, Math.max(0.66, 0.44 + (mLum / 255.0) * 0.68));

  const outData = wctx.createImageData(bw, bh);
  const out = outData.data;

  // 5. Render Stone Normals (Lommel-Seeliger Matte Moon Reflectance) + Ray-Marched Ground Shadows
  const maxRaySteps = Math.max(16, Math.round(maxHStone * 1.1));
  const stepPx = 1.45;
  const rxStep = lx / Math.max(0.25, lz) * stepPx;
  const ryStep = ly / Math.max(0.25, lz) * stepPx;

  for (let y = 1; y < bh - 1; y++) {
    for (let x = 1; x < bw - 1; x++) {
      const i = y * bw + x;
      const oIdx = i * 4;
      const d = dist[i];

      if (d > 0.0) {
        // Finite-difference surface normal on sculpted heightfield
        const hx = (height[i + 1] - height[i - 1]) * 0.58;
        const hy = (height[i + bw] - height[i - bw]) * 0.58;
        let nx = -hx, ny = -hy, nz = 1.0;
        const nLen = Math.hypot(nx, ny, nz) || 1.0;
        nx /= nLen; ny /= nLen; nz /= nLen;

        const nDotL = Math.max(0.0, nx * lx + ny * ly + nz * lz);
        // Physical Lommel-Seeliger matte lunar reflectance (zero chrome gloss)
        const lommel = nDotL / (nDotL + Math.max(0.18, nz) * 0.58 + 0.08);
        const edgeRim = d < bevelW ? Math.max(0.0, nDotL) * 0.22 : 0.0;
        const crackDarken = 1.0 - Math.min(0.46, crackMap[i] * 0.52);
        const grainBoost = 0.86 + (grainMap[i] - 0.5) * 0.42;

        // Ambient bounce on shadowed cliff faces (~0.16..0.24)
        const litVal = Math.min(1.38, (0.16 + lommel * 1.32 + edgeRim) * crackDarken * grainBoost);
        const rawIntensity = litVal * 195.0 * baseScale;

        // Dust mixture gently settling near lower rock base
        const rockR = rawIntensity * cR * stMul.r;
        const rockG = rawIntensity * cG * stMul.g;
        const rockB = rawIntensity * cB * stMul.b;

        const edgeAA = d < 1.35 ? Math.min(1.0, d / 1.35) : 1.0;
        out[oIdx] = Math.min(242, Math.max(4, Math.round(rockR)));
        out[oIdx + 1] = Math.min(242, Math.max(4, Math.round(rockG)));
        out[oIdx + 2] = Math.min(242, Math.max(4, Math.round(rockB)));
        out[oIdx + 3] = Math.round(edgeAA * 255);
      } else {
        // Ray-march shadow along solar vector onto lunar regolith
        let shStrength = 0.0;
        for (let s = 1; s <= maxRaySteps; s++) {
          const sx = Math.round(x + rxStep * s);
          const sy = Math.round(y + ryStep * s);
          if (sx < 0 || sx >= bw || sy < 0 || sy >= bh) break;
          const hSample = height[sy * bw + sx];
          const rayZ = s * stepPx * 0.90;
          if (hSample > rayZ) {
            const penumbra = Math.min(1.0, (hSample - rayZ) / 6.0);
            const fade = Math.exp(-s * 0.032);
            shStrength = Math.max(shStrength, penumbra * fade * 0.86);
            if (shStrength > 0.82) break;
          }
        }
        // Tight contact ambient occlusion anchoring base edge to regolith
        let nearRock = 0.0;
        for (let dy = -3; dy <= 3; dy++) {
          const ny = y + dy;
          if (ny < 0 || ny >= bh) continue;
          for (let dx = -3; dx <= 3; dx++) {
            const nx = x + dx;
            if (nx >= 0 && nx < bw && dist[ny * bw + nx] > 0) {
              const dd = Math.hypot(dx, dy);
              nearRock = Math.max(nearRock, Math.max(0, 1.0 - dd / 3.8) * 0.65);
            }
          }
        }
        const totalShadow = Math.min(0.86, Math.max(shStrength, nearRock));
        if (totalShadow > 0.01) {
          out[oIdx] = 0;
          out[oIdx + 1] = 0;
          out[oIdx + 2] = 0;
          out[oIdx + 3] = Math.round(totalShadow * 255);
        }
      }
    }
  }

  wctx.putImageData(outData, 0, 0);

  // Scatter subtle crushed regolith rock chips at lower edges so monument blends naturally into ground
  for (let y = 4; y < bh - 10; y += 5) {
    for (let x = 6; x < bw - 10; x += 6) {
      const i = y * bw + x;
      if (dist[i] === 0 && y > 4 && dist[(y - 4) * bw + x] > 0 && hash2D(x, y, seed + 303) < 0.14) {
        const r = 1.6 + hash2D(x, y, seed + 404) * 2.5;
        const px = x + (hash2D(x, y, seed + 505) - 0.5) * 4;
        const py = y + hash2D(x, y, seed + 606) * 4;
        wctx.fillStyle = 'rgba(0,0,0,0.65)';
        wctx.beginPath();
        wctx.arc(px - 1.2, py + 1.4, r * 1.1, 0, Math.PI * 2);
        wctx.fill();
        const pv = (0.65 + hash2D(x, y, seed + 707) * 0.35) * mLum;
        wctx.fillStyle = `rgb(${Math.round(pv * cR)}, ${Math.round(pv * cG)}, ${Math.round(pv * cB)})`;
        wctx.beginPath();
        wctx.arc(px, py, r, 0, Math.PI * 2);
        wctx.fill();
      }
    }
  }

  const drawX = Math.round(centerX - bw / 2);
  const drawY = Math.round(centerY - bh / 2);
  ctx.drawImage(work, drawX, drawY);
}

function harmonizeStoneLayerWithMoon(ctx, x, y, w, h, plot) {
  const imgData = ctx.getImageData(x, y, w, h);
  const d = imgData.data;
  const mineral = sampleMoonMineralColor(plot.lat, plot.lon);
  const mLum = Math.max(24, (mineral.r + mineral.g + mineral.b) / 3.0);
  const cR = mineral.r / mLum;
  const cG = mineral.g / mLum;
  const cB = mineral.b / mLum;
  const stMul = computeStyleMultiplier(plot.style);

  // Preserve deep dark basalt cliff walls while harmonizing sunlit rock faces with local lunar albedo
  const albedoBoost = Math.min(0.98, Math.max(0.70, 0.50 + (mLum / 255.0) * 0.66));
  const dustBlend = 0.08;

  for (let i = 0; i < d.length; i += 4) {
    const a = d[i + 3];
    if (a < 2) continue;
    const r = d[i], g = d[i + 1], b = d[i + 2];
    const lum = 0.299 * r + 0.587 * g + 0.114 * b;

    if (lum <= 14) {
      // Preserve clean lunar vacuum cast shadow RGB=[0,0,0]
      d[i] = 0; d[i + 1] = 0; d[i + 2] = 0;
      continue;
    }

    const rockFactor = Math.min(1.0, (lum - 14.0) / 14.0);
    const lumContrast = Math.min(240.0, Math.max(12.0, 110.0 + (lum - 110.0) * 1.18));
    const tintedR = lumContrast * albedoBoost * cR * stMul.r * (1.0 - dustBlend) + mineral.r * dustBlend * (lumContrast / 175.0);
    const tintedG = lumContrast * albedoBoost * cG * stMul.g * (1.0 - dustBlend) + mineral.g * dustBlend * (lumContrast / 175.0);
    const tintedB = lumContrast * albedoBoost * cB * stMul.b * (1.0 - dustBlend) + mineral.b * dustBlend * (lumContrast / 175.0);

    d[i] = Math.min(244, Math.max(0, Math.round(tintedR * rockFactor)));
    d[i + 1] = Math.min(244, Math.max(0, Math.round(tintedG * rockFactor)));
    d[i + 2] = Math.min(244, Math.max(0, Math.round(tintedB * rockFactor)));
  }
  ctx.putImageData(imgData, x, y);
}

// ============================================================================
// Modular Stone Alphabet Atlas Assembler (stone_alphabet/manifest.json)
// ============================================================================
function normalizeStoneAtlasText(rawNames) {
  return String(rawNames || '')
    .toUpperCase()
    .replace(/[\u2012\u2013\u2014\u2015]/g, '-')
    .replace(/\r\n?/g, '\n')
    .split('\n')
    .map(line => line.replace(/[ \t]+/g, ' ').trim())
    .filter(Boolean)
    .join('\n');
}

function canRenderStoneAtlasText(normalizedText) {
  if (!normalizedText || !stoneAlphabet.manifest || !stoneAlphabet.manifest.glyphs) return false;
  const glyphs = stoneAlphabet.manifest.glyphs;
  for (const ch of normalizedText) {
    if (ch === ' ' || ch === '\n') continue;
    if (!glyphs[ch]) return false;
    const rec = stoneAlphabet.images.get(ch);
    if (!rec || !rec.loaded || rec.failed || !rec.img || rec.img.naturalWidth <= 0) {
      return false;
    }
  }
  return true;
}

function getSplitStoneGlyphLayers(record) {
  if (record.shadowCanvas && record.stoneCanvas) return record;
  const img = record.img;
  const w = img.naturalWidth;
  const h = img.naturalHeight;

  const tmp = document.createElement('canvas');
  tmp.width = w;
  tmp.height = h;
  const tctx = tmp.getContext('2d', { willReadFrequently: true });
  tctx.drawImage(img, 0, 0, w, h);
  const srcData = tctx.getImageData(0, 0, w, h).data;

  const shadowCanvas = document.createElement('canvas');
  shadowCanvas.width = w;
  shadowCanvas.height = h;
  const shCtx = shadowCanvas.getContext('2d');
  const shImg = shCtx.createImageData(w, h);
  const shD = shImg.data;

  const stoneCanvas = document.createElement('canvas');
  stoneCanvas.width = w;
  stoneCanvas.height = h;
  const stCtx = stoneCanvas.getContext('2d');
  const stImg = stCtx.createImageData(w, h);
  const stD = stImg.data;

  for (let i = 0; i < srcData.length; i += 4) {
    const a = srcData[i + 3];
    if (a === 0) continue;
    const r = srcData[i];
    const g = srcData[i + 1];
    const b = srcData[i + 2];
    const lum = 0.299 * r + 0.587 * g + 0.114 * b;
    if (lum <= 14) {
      shD[i] = 0;
      shD[i + 1] = 0;
      shD[i + 2] = 0;
      shD[i + 3] = a;
    } else {
      stD[i] = r;
      stD[i + 1] = g;
      stD[i + 2] = b;
      stD[i + 3] = a;
    }
  }

  shCtx.putImageData(shImg, 0, 0);
  stCtx.putImageData(stImg, 0, 0);
  record.shadowCanvas = shadowCanvas;
  record.stoneCanvas = stoneCanvas;
  return record;
}

function measureStoneAtlasLine(lineStr, manifest) {
  const capH = manifest.cap_height || 256;
  const spaceAdv = manifest.space_advance || Math.round(capH * 0.42);
  const tracking = manifest.default_tracking || 0;
  const glyphs = manifest.glyphs;

  let penX = 0;
  let minBodyX = Infinity;
  let maxBodyX = -Infinity;
  let aboveBase = capH;
  let belowBase = 0;
  const items = [];

  for (const ch of lineStr) {
    if (ch === ' ') {
      penX += spaceAdv;
      continue;
    }
    const meta = glyphs[ch];
    if (!meta) continue;
    const dx = penX - meta.bearing_x;
    const bx0 = dx + meta.body_bbox[0];
    const by0 = meta.body_bbox[1];
    const bx1 = dx + meta.body_bbox[2];
    const by1 = meta.body_bbox[3];

    minBodyX = Math.min(minBodyX, bx0);
    maxBodyX = Math.max(maxBodyX, bx1);
    aboveBase = Math.max(aboveBase, meta.baseline_y - by0);
    belowBase = Math.max(belowBase, by1 - meta.baseline_y);

    items.push({ ch, meta, dx });
    penX += meta.advance_x + tracking;
  }

  if (minBodyX === Infinity) {
    minBodyX = 0;
    maxBodyX = Math.max(1, penX);
  }
  return {
    text: lineStr,
    items,
    minBodyX,
    maxBodyX,
    visualW: Math.max(1, maxBodyX - minBodyX),
    aboveBase,
    belowBase
  };
}

function fitStoneAtlasCandidate(lineStrings, manifest, maxW, maxH, maxCapPx) {
  const capH = manifest.cap_height || 256;
  const lineRatio = manifest.line_height_ratio || 1.22;
  const measured = lineStrings.map(s => measureStoneAtlasLine(s, manifest));
  const widest = Math.max(...measured.map(m => m.visualW));
  const defaultStep = capH * lineRatio;

  const steps = [];
  for (let i = 0; i < measured.length - 1; i++) {
    const safeClear = measured[i].belowBase + measured[i + 1].aboveBase + capH * 0.14;
    steps.push(Math.max(defaultStep, safeClear));
  }

  const topOffset = measured[0].aboveBase;
  const botOffset = steps.reduce((acc, v) => acc + v, 0) + measured[measured.length - 1].belowBase;
  const totalBodyH = Math.max(1, topOffset + botOffset);

  const scale = Math.min(maxCapPx / capH, maxW / widest, maxH / totalBodyH);
  return { measured, steps, topOffset, totalBodyH, scale, capPx: scale * capH };
}

function splitWordsBalancedByWidth(words, manifest, numLines) {
  if (words.length <= numLines) return words.map(w => w);
  if (numLines === 2) {
    let best = null;
    let bestDiff = Infinity;
    for (let k = 1; k < words.length; k++) {
      const a = words.slice(0, k).join(' ');
      const b = words.slice(k).join(' ');
      const wa = measureStoneAtlasLine(a, manifest).visualW;
      const wb = measureStoneAtlasLine(b, manifest).visualW;
      const diff = Math.abs(wa - wb);
      if (diff < bestDiff) {
        bestDiff = diff;
        best = [a, b];
      }
    }
    return best;
  }

  // 3-line balanced split
  let best = null;
  let bestMax = Infinity;
  for (let i = 1; i < words.length - 1; i++) {
    for (let j = i + 1; j < words.length; j++) {
      const a = words.slice(0, i).join(' ');
      const b = words.slice(i, j).join(' ');
      const c = words.slice(j).join(' ');
      const maxLineW = Math.max(
        measureStoneAtlasLine(a, manifest).visualW,
        measureStoneAtlasLine(b, manifest).visualW,
        measureStoneAtlasLine(c, manifest).visualW
      );
      if (maxLineW < bestMax) {
        bestMax = maxLineW;
        best = [a, b, c];
      }
    }
  }
  return best || [words.join(' ')];
}

function layoutStoneAtlasLines(normalizedText, manifest, maxW, maxH) {
  if (normalizedText.includes('\n')) {
    const explicit = normalizedText.split('\n').filter(Boolean).slice(0, 3);
    const maxCap = explicit.length === 1 ? 220 : (explicit.length === 2 ? 195 : 155);
    return fitStoneAtlasCandidate(explicit, manifest, maxW, maxH, maxCap);
  }

  const singleFit = fitStoneAtlasCandidate([normalizedText], manifest, maxW, maxH, 220);
  const words = normalizedText.split(' ');
  if (words.length < 2) return singleFit;

  const candidates = [];
  const ampIdx = normalizedText.search(/\s+[&И]\s+/);
  if (ampIdx > 0 && ampIdx < normalizedText.length - 2) {
    const ampLines = [normalizedText.slice(0, ampIdx).trim(), normalizedText.slice(ampIdx).trim()];
    candidates.push({ lines: ampLines, fit: fitStoneAtlasCandidate(ampLines, manifest, maxW, maxH, 195), isAmp: true });
  }
  const bal2 = splitWordsBalancedByWidth(words, manifest, 2);
  candidates.push({ lines: bal2, fit: fitStoneAtlasCandidate(bal2, manifest, maxW, maxH, 195), isAmp: false });

  // Prefer natural 2-line split unless phrase is very short and reads better on 1 line
  let bestTwo = candidates[0];
  if (candidates.length > 1) {
    bestTwo = (candidates[0].isAmp && candidates[0].fit.capPx >= candidates[1].fit.capPx * 0.85)
      ? candidates[0]
      : (candidates[1].fit.capPx > candidates[0].fit.capPx ? candidates[1] : candidates[0]);
  }

  if (words.length >= 3 && bestTwo.fit.capPx < 105) {
    const bal3 = splitWordsBalancedByWidth(words, manifest, 3);
    const fit3 = fitStoneAtlasCandidate(bal3, manifest, maxW, maxH, 155);
    if (fit3.capPx > bestTwo.fit.capPx * 1.12) {
      return fit3;
    }
  }

  if (normalizedText.length <= 9 && singleFit.capPx >= 170) {
    return singleFit;
  }
  return singleFit.capPx > bestTwo.fit.capPx * 1.15 && singleFit.capPx >= 165 ? singleFit : bestTwo.fit;
}

function drawStoneAtlasInscription(ctx, plot, centerX, centerY, maxW = 1240, maxH = 560) {
  const normalized = normalizeStoneAtlasText(plot.names);
  if (!canRenderStoneAtlasText(normalized)) return null;

  const manifest = stoneAlphabet.manifest;
  const layout = layoutStoneAtlasLines(normalized, manifest, maxW, maxH);
  const { measured, steps, topOffset, totalBodyH, scale } = layout;
  const capH = manifest.cap_height || 256;

  let phraseSeed = 2166136261;
  for (let i = 0; i < normalized.length; i++) {
    phraseSeed = Math.imul(phraseSeed ^ normalized.charCodeAt(i), 16777619) >>> 0;
  }

  const placements = [];
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;

  let curOffset = 0;
  let globalIdx = 0;
  for (let li = 0; li < measured.length; li++) {
    const line = measured[li];
    const baseLineY = centerY + (-totalBodyH / 2 + topOffset + curOffset) * scale;
    const penStartX = centerX - ((line.minBodyX + line.maxBodyX) / 2) * scale;

    for (const item of line.items) {
      const rec = stoneAlphabet.images.get(item.ch);
      const layers = getSplitStoneGlyphLayers(rec);
      const isTinyPunct = '.,-:«»()!?'.includes(item.ch);
      const h1 = hash2D(globalIdx, li * 17 + 3, phraseSeed);
      const h2 = hash2D(globalIdx, li * 31 + 7, phraseSeed + 97);
      const h3 = hash2D(globalIdx, li * 47 + 11, phraseSeed + 211);

      const rotRad = isTinyPunct ? 0.0 : (h1 - 0.5) * 0.068;
      const jitY = (isTinyPunct ? 0.35 : 1.0) * (h2 - 0.5) * 0.052 * capH * scale;
      const sMul = isTinyPunct ? 1.0 : (0.97 + h3 * 0.06);

      const px = penStartX + item.dx * scale;
      const py = baseLineY - item.meta.baseline_y * scale + jitY;
      const dw = Math.max(1, item.meta.width * scale * sMul);
      const dh = Math.max(1, item.meta.height * scale * sMul);
      const cx = px + (item.meta.width * scale) * 0.5;
      const cy = py + (item.meta.height * scale) * 0.5;

      const bodyW = (item.meta.body_bbox[2] - item.meta.body_bbox[0]) * scale * sMul;
      const footX = px + (item.meta.body_bbox[0] + item.meta.body_bbox[2]) * 0.5 * scale;
      const footY = py + item.meta.body_bbox[3] * scale;

      placements.push({ layers, cx, cy, dw, dh, rotRad, footX, footY, bodyW, isTinyPunct });
      minX = Math.min(minX, cx - dw * 0.62);
      minY = Math.min(minY, cy - dh * 0.62);
      maxX = Math.max(maxX, cx + dw * 0.62);
      maxY = Math.max(maxY, cy + dh * 0.62);
      globalIdx++;
    }

    if (li < steps.length) curOffset += steps[li];
  }

  if (!placements.length) return null;

  const pad = 14;
  const wx0 = Math.max(0, Math.floor(minX) - pad);
  const wy0 = Math.max(0, Math.floor(minY) - pad);
  const wx1 = Math.min(ctx.canvas.width, Math.ceil(maxX) + pad);
  const wy1 = Math.min(ctx.canvas.height, Math.ceil(maxY) + pad);
  const bw = wx1 - wx0;
  const bh = wy1 - wy0;
  if (bw <= 0 || bh <= 0) return null;

  const work = document.createElement('canvas');
  work.width = bw;
  work.height = bh;
  const wctx = work.getContext('2d');
  wctx.imageSmoothingEnabled = true;
  wctx.imageSmoothingQuality = 'high';

  const drawLayer = (img, p) => {
    wctx.save();
    wctx.translate(p.cx - wx0, p.cy - wy0);
    if (p.rotRad !== 0) wctx.rotate(p.rotRad);
    wctx.drawImage(img, -p.dw * 0.5, -p.dh * 0.5, p.dw, p.dh);
    wctx.restore();
  };

  // Pass 1: all grounded lunar cast shadows beneath stone faces
  for (const p of placements) {
    drawLayer(p.layers.shadowCanvas, p);
  }

  // Scattered angular basalt rubble chips along glyph bases before stone pass
  for (let pi = 0; pi < placements.length; pi++) {
    const p = placements[pi];
    if (p.isTinyPunct) continue;
    for (let k = 0; k < 2; k++) {
      if (hash2D(pi * 7 + k, 13, phraseSeed + 409) < 0.35) continue;
      const ox = (hash2D(pi, k * 19 + 1, phraseSeed + 503) - 0.5) * p.bodyW * 0.85;
      const oy = 1.0 + hash2D(pi, k * 23 + 2, phraseSeed + 601) * (5.5 * scale + 2.5);
      const rx = (p.footX - wx0) + ox;
      const ry = (p.footY - wy0) + oy;
      const r = (1.6 + hash2D(pi, k * 31 + 3, phraseSeed + 709) * 2.4) * Math.max(0.5, scale * 1.4);
      // Tiny shadow offset down-left
      wctx.fillStyle = 'rgba(0,0,0,0.72)';
      wctx.beginPath();
      wctx.arc(rx - 1.5, ry + 1.5, r * 1.15, 0, Math.PI * 2);
      wctx.fill();
      // Angular sunlit pebble fragment
      const lum = Math.round(95 + hash2D(pi, k * 41, phraseSeed + 809) * 65);
      wctx.fillStyle = `rgb(${lum},${lum},${lum})`;
      wctx.beginPath();
      for (let v = 0; v < 5; v++) {
        const ang = (Math.PI * 2 * v) / 5 + hash2D(pi + v, k, phraseSeed + 907) * 0.5;
        const rr = r * (0.7 + hash2D(v, pi * 3 + k, phraseSeed + 991) * 0.55);
        const vx = rx + Math.cos(ang) * rr;
        const vy = ry + Math.sin(ang) * rr;
        if (v === 0) wctx.moveTo(vx, vy);
        else wctx.lineTo(vx, vy);
      }
      wctx.closePath();
      wctx.fill();
    }
  }

  // Pass 2: solid carved basalt rock bodies on top of shadows
  for (const p of placements) {
    drawLayer(p.layers.stoneCanvas, p);
  }

  ctx.drawImage(work, wx0, wy0);
  return { x: wx0, y: wy0, w: bw, h: bh };
}

function drawCarvedSubtitleAndSurvey(ctx, plot, W, H) {
  const mineral = sampleMoonMineralColor(plot.lat, plot.lon);
  const mLum = Math.max(28, (mineral.r + mineral.g + mineral.b) / 3.0);
  const cR = mineral.r / mLum, cG = mineral.g / mLum, cB = mineral.b / mLum;
  const stMul = computeStyleMultiplier(plot.style);

  // 1. Carved smaller stone certificate message right beneath main names
  const rawMsg = String(plot.message || '').trim();
  if (rawMsg) {
    const quoted = `«${rawMsg.toUpperCase()}»`;
    const msgFont = (sz) => `800 ${sz}px "Exo2", "Exo2ExtraBold", "Arial Black", sans-serif`;
    const { lines, fontSize } = layoutTextLines(ctx, quoted, msgFont, 1180, 44, 24, 2);

    if (lines.length) {
      const subLH = Math.round(fontSize * 1.24);
      const subCenterY = 835;
      const subW = 1360;
      const subH = 220;
      const subTop = subCenterY - Math.round(subH / 2);

      const subCanvas = document.createElement('canvas');
      subCanvas.width = subW;
      subCanvas.height = subH;
      const sctx = subCanvas.getContext('2d', { willReadFrequently: true });

      const litScale = Math.min(1.22, Math.max(0.85, 0.65 + (mLum / 255.0) * 0.60));
      const hiR = Math.min(235, Math.round(188 * litScale * cR * stMul.r));
      const hiG = Math.min(235, Math.round(188 * litScale * cG * stMul.g));
      const hiB = Math.min(235, Math.round(188 * litScale * cB * stMul.b));
      const loR = Math.round(92 * litScale * cR);
      const loG = Math.round(92 * litScale * cG);
      const loB = Math.round(92 * litScale * cB);

      sctx.save();
      sctx.font = msgFont(fontSize);
      sctx.textAlign = 'center';
      sctx.textBaseline = 'middle';
      sctx.lineJoin = 'round';

      const baseLineY = subH / 2 - ((lines.length - 1) * subLH) / 2;
      lines.forEach((line, idx) => {
        const y = baseLineY + idx * subLH;

        // Ground cast shadow (directional down-left matching main solar key light)
        sctx.save();
        sctx.shadowColor = 'rgba(0, 0, 0, 0.88)';
        sctx.shadowBlur = 6;
        sctx.shadowOffsetX = -5;
        sctx.shadowOffsetY = 6;
        sctx.fillStyle = 'rgba(0, 0, 0, 0.72)';
        sctx.fillText(line, subW / 2, y + 3);
        sctx.restore();

        // Dark basalt lower chisel extrusion rim
        sctx.fillStyle = `rgb(${loR}, ${loG}, ${loB})`;
        sctx.fillText(line, subW / 2 - 2, y + 3);

        // Sunlit mineral rock top bevel
        const grad = sctx.createLinearGradient(0, y - fontSize * 0.45, 0, y + fontSize * 0.45);
        grad.addColorStop(0, `rgba(${hiR}, ${hiG}, ${hiB}, 0.96)`);
        grad.addColorStop(0.55, `rgba(${Math.round(hiR * 0.82)}, ${Math.round(hiG * 0.82)}, ${Math.round(hiB * 0.82)}, 0.95)`);
        grad.addColorStop(1, `rgba(${loR}, ${loG}, ${loB}, 0.92)`);
        sctx.fillStyle = grad;
        sctx.fillText(line, subW / 2, y);
      });
      sctx.restore();

      // Subtle regolith grain modulation across lit carved stone faces (preserves clean readability)
      const sData = sctx.getImageData(0, 0, subW, subH);
      const sd = sData.data;
      const gW = lunarMicroGrainData ? lunarMicroGrainData.w : 0;
      const gH = lunarMicroGrainData ? lunarMicroGrainData.h : 0;
      const gPix = lunarMicroGrainData ? lunarMicroGrainData.data : null;
      for (let py = 0; py < subH; py++) {
        for (let px = 0; px < subW; px++) {
          const i4 = (py * subW + px) * 4;
          if (sd[i4 + 3] < 6) continue;
          const lum = 0.299 * sd[i4] + 0.587 * sd[i4 + 1] + 0.114 * sd[i4 + 2];
          if (lum <= 34) {
            sd[i4] = 0; sd[i4 + 1] = 0; sd[i4 + 2] = 0;
            continue;
          }
          const grain = gPix
            ? gPix[((py * 2) % gH * gW + (px * 2) % gW) * 4] / 255.0
            : fbmRock(px * 0.28, py * 0.28, 91, 2);
          const mod = 0.88 + (grain - 0.5) * 0.34;
          sd[i4] = Math.min(242, Math.max(0, Math.round(sd[i4] * mod)));
          sd[i4 + 1] = Math.min(242, Math.max(0, Math.round(sd[i4 + 1] * mod)));
          sd[i4 + 2] = Math.min(242, Math.max(0, Math.round(sd[i4 + 2] * mod)));
        }
      }
      sctx.putImageData(sData, 0, 0);
      ctx.drawImage(subCanvas, Math.round((W - subW) / 2), subTop);
    }
  }

  // 2. Subtle ground-etched cadastral corner marks & expedition coordinate stamp (no glowing neon!)
  const padX = 290;
  const padY = 135;
  const tickLen = 46;
  const markR = Math.min(220, Math.round(mineral.r * 1.18 + 20));
  const markG = Math.min(220, Math.round(mineral.g * 1.18 + 20));
  const markB = Math.min(220, Math.round(mineral.b * 1.18 + 20));

  ctx.save();
  ctx.strokeStyle = `rgba(${markR}, ${markG}, ${markB}, 0.28)`;
  ctx.lineWidth = 2.5;
  const corners = [
    [padX, padY, 1, 1],
    [W - padX, padY, -1, 1],
    [padX, H - padY, 1, -1],
    [W - padX, H - padY, -1, -1]
  ];
  corners.forEach(([cx, cy, sx, sy]) => {
    ctx.beginPath();
    ctx.moveTo(cx + sx * tickLen, cy);
    ctx.lineTo(cx, cy);
    ctx.lineTo(cx, cy + sy * tickLen);
    ctx.stroke();
  });

  ctx.font = '600 20px "Jura", "Segoe UI", sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = `rgba(${markR}, ${markG}, ${markB}, 0.36)`;
  const latStr = plot.lat !== undefined ? `${plot.lat}° N` : '';
  const lonStr = plot.lon !== undefined ? `${plot.lon}° E` : '';
  const stamp = `${plot.id || ''}  ·  ${latStr}  ${lonStr}  ·  ${plot.date || ''}`;
  ctx.fillText(stamp, W / 2, H - padY + 26);
  ctx.restore();
}

function buildStoneReliefMapsFromCanvas(srcCanvas) {
  const hW = 384;
  const hH = 216;
  const N = hW * hH;

  const hCanvas = document.createElement('canvas');
  hCanvas.width = hW;
  hCanvas.height = hH;
  const hCtx = hCanvas.getContext('2d', { willReadFrequently: true });
  hCtx.clearRect(0, 0, hW, hH);
  hCtx.drawImage(srcCanvas, 0, 0, hW, hH);

  const srcData = hCtx.getImageData(0, 0, hW, hH).data;
  const isRock = new Uint8Array(N);
  const lumNorm = new Float32Array(N);
  const subYLimit = Math.round(hH * 0.66);

  for (let y = 0; y < hH; y++) {
    const isSub = y > subYLimit;
    for (let x = 0; x < hW; x++) {
      const i = y * hW + x;
      if (isSub) continue; // Keep certificate subtitle crisp and flat on surface without vertex stretching
      const o = i * 4;
      const a = srcData[o + 3];
      if (a < 26) continue;
      const lum = 0.299 * srcData[o] + 0.587 * srcData[o + 1] + 0.114 * srcData[o + 2];
      if (lum <= 14.0) continue;
      isRock[i] = 1;
      lumNorm[i] = Math.min(1.0, Math.max(0.0, (lum - 16.0) / 210.0));
    }
  }

  // Two-pass chamfer distance inside main carved stone bodies
  const dist = new Float32Array(N);
  const INF = 1e4;
  for (let i = 0; i < N; i++) dist[i] = isRock[i] ? INF : 0.0;
  for (let y = 1; y < hH - 1; y++) {
    const row = y * hW;
    for (let x = 1; x < hW - 1; x++) {
      const i = row + x;
      if (dist[i] === 0) continue;
      dist[i] = Math.min(dist[i], dist[i - 1] + 1.0, dist[i - hW] + 1.0, dist[i - hW - 1] + 1.414, dist[i - hW + 1] + 1.414);
    }
  }
  for (let y = hH - 2; y >= 1; y--) {
    const row = y * hW;
    for (let x = hW - 2; x >= 1; x--) {
      const i = row + x;
      if (dist[i] === 0) continue;
      dist[i] = Math.min(dist[i], dist[i + 1] + 1.0, dist[i + hW] + 1.0, dist[i + hW - 1] + 1.414, dist[i + hW + 1] + 1.414);
    }
  }

  let height = new Float32Array(N);
  for (let i = 0; i < N; i++) {
    const d = dist[i];
    if (d <= 0.0) continue;
    const ramp = Math.min(1.0, d / 3.8);
    height[i] = Math.min(1.0, Math.max(0.05, ramp * (0.64 + 0.36 * lumNorm[i])));
  }

  // Smooth heightfield transitions cleanly so mesh displacement never spikes vertical edge teeth
  for (let pass = 0; pass < 2; pass++) {
    const nextH = new Float32Array(N);
    for (let y = 1; y < hH - 1; y++) {
      const row = y * hW;
      for (let x = 1; x < hW - 1; x++) {
        const i = row + x;
        nextH[i] = (
          height[i] * 4 +
          height[i - 1] * 2 + height[i + 1] * 2 +
          height[i - hW] * 2 + height[i + hW] * 2 +
          height[i - hW - 1] + height[i - hW + 1] + height[i + hW - 1] + height[i + hW + 1]
        ) / 16.0;
      }
    }
    height = nextH;
  }

  const dispImg = hCtx.createImageData(hW, hH);
  const dispD = dispImg.data;
  for (let i = 0; i < N; i++) {
    const o = i * 4;
    const g = Math.round(height[i] * 255);
    dispD[o] = g; dispD[o + 1] = g; dispD[o + 2] = g; dispD[o + 3] = 255;
  }
  hCtx.putImageData(dispImg, 0, 0);

  const nCanvas = document.createElement('canvas');
  nCanvas.width = hW;
  nCanvas.height = hH;
  const nCtx = nCanvas.getContext('2d');
  const normImg = nCtx.createImageData(hW, hH);
  const normD = normImg.data;
  const strength = 1.75;

  for (let y = 0; y < hH; y++) {
    for (let x = 0; x < hW; x++) {
      const i = y * hW + x;
      const o = i * 4;
      if (height[i] <= 0.01 || x === 0 || x === hW - 1 || y === 0 || y === hH - 1) {
        normD[o] = 128; normD[o + 1] = 128; normD[o + 2] = 255; normD[o + 3] = 255;
        continue;
      }
      const hx = (height[i + 1] - height[i - 1]) * strength;
      const hy = (height[i + hW] - height[i - hW]) * strength;
      let nx = -hx;
      let ny = hy;
      let nz = 1.0;
      const len = Math.hypot(nx, ny, nz) || 1.0;
      nx /= len; ny /= len; nz /= len;
      normD[o] = Math.round(nx * 127.5 + 127.5);
      normD[o + 1] = Math.round(ny * 127.5 + 127.5);
      normD[o + 2] = Math.round(nz * 127.5 + 127.5);
      normD[o + 3] = 255;
    }
  }
  nCtx.putImageData(normImg, 0, 0);

  const displacementMap = new THREE.CanvasTexture(hCanvas);
  displacementMap.anisotropy = 8;
  displacementMap.needsUpdate = true;

  const normalMap = new THREE.CanvasTexture(nCanvas);
  normalMap.anisotropy = 8;
  normalMap.needsUpdate = true;

  return { normalMap, displacementMap };
}

// High-Resolution 3D Lunar Basalt Monolith Monument (Carved Lunar Stone + 3D Relief Maps)
function createGroundEngravingMaps(plot) {
  const canvas = document.createElement('canvas');
  canvas.width = 2048;
  canvas.height = 1152;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });

  // Strictly 100% transparent base: no photo background, no opaque fills!
  ctx.clearRect(0, 0, 2048, 1152);

  const W = 2048;
  const H = 1152;
  const namesCenterY = 455;

  // Monolithic 3D Stone Inscription (Chiseled Lunar Rock Monoliths)
  const stoneImg = getHeroMonumentImage(plot);

  if (stoneImg && stoneImg.complete && stoneImg.naturalWidth > 0) {
    if (stoneImg.naturalWidth === W && stoneImg.naturalHeight === H) {
      ctx.drawImage(stoneImg, 0, 0, W, H);
    } else {
      const sw = stoneImg.naturalWidth;
      const sh = stoneImg.naturalHeight;
      const maxW = 1220;
      const maxH = 600;
      const scale = Math.min(1.0, maxW / sw, maxH / sh);
      const dw = sw * scale;
      const dh = sh * scale;
      ctx.drawImage(stoneImg, W / 2 - dw / 2, namesCenterY - dh / 2, dw, dh);
    }
    harmonizeStoneLayerWithMoon(ctx, 180, 40, W - 360, 760, plot);
  } else {
    const atlasRect = drawStoneAtlasInscription(ctx, plot, W / 2, namesCenterY, 1240, 560);
    if (atlasRect) {
      harmonizeStoneLayerWithMoon(ctx, atlasRect.x, atlasRect.y, atlasRect.w, atlasRect.h, plot);
    } else {
      // Instant sculpted stone fallback while atlas downloads, or when a rare symbol is missing
      drawDynamicStoneInscription(ctx, plot, W / 2, namesCenterY, 1240, 560);
    }
  }

  // Carved certificate message beneath monument + subtle ground survey ticks
  drawCarvedSubtitleAndSurvey(ctx, plot, W, H);

  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 16;
  map.needsUpdate = true;

  const { normalMap, displacementMap } = buildStoneReliefMapsFromCanvas(canvas);
  return { map, normalMap, displacementMap };
}

function createPins() {
  if (pinsGroup) {
    pinsGroup.traverse(obj => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        if (obj.material.map) obj.material.map.dispose();
        if (obj.material.normalMap) obj.material.normalMap.dispose();
        if (obj.material.displacementMap) obj.material.displacementMap.dispose();
        obj.material.dispose();
      }
    });
    scene.remove(pinsGroup);
  }
  pinsGroup = new THREE.Group();

  plots.forEach(plot => {
    const pin = createPlotMeshGroup(plot);
    pinsGroup.add(pin);
  });

  scene.add(pinsGroup);
}

function createCurvedLinePoints(lat0, lon0, lat1, lon1, steps = 16, off = 0.006) {
  const pts = [];
  for (let s = 0; s <= steps; s++) {
    const t = s / steps;
    const lat = lat0 + t * (lat1 - lat0);
    const lon = lon0 + t * (lon1 - lon0);
    const p = getHeartSurfacePoint(lat, lon);
    const n = getHeartSurfaceNormal(lat, lon);
    pts.push(new THREE.Vector3(p[0] + n[0] * off, p[1] + n[1] * off, p[2] + n[2] * off));
  }
  return pts;
}

function createParcelBoundaryGroup(bounds, style = 'gold') {
  const group = new THREE.Group();
  const { lat0, lat1, lon0, lon1 } = bounds;
  const off = 0.0065;
  const bracketOff = 0.0080;

  const isGold = style === 'gold';
  const outerColor = isGold ? 0xffd152 : 0x76c2ff;
  const gridColor = 0x64b5f6;

  // 1. Outer Perimeter Border (Smooth curved rectangle along surface)
  const borderPoints = [];
  borderPoints.push(...createCurvedLinePoints(lat0, lon0, lat0, lon1, 24, off));
  borderPoints.push(...createCurvedLinePoints(lat0, lon1, lat1, lon1, 24, off));
  borderPoints.push(...createCurvedLinePoints(lat1, lon1, lat1, lon0, 24, off));
  borderPoints.push(...createCurvedLinePoints(lat1, lon0, lat0, lon0, 24, off));

  const borderGeo = new THREE.BufferGeometry().setFromPoints(borderPoints);
  const borderMat = new THREE.LineBasicMaterial({
    color: outerColor,
    transparent: true,
    opacity: 0.90,
    blending: THREE.AdditiveBlending
  });
  group.add(new THREE.Line(borderGeo, borderMat));

  // 2. Interior 3x3 Grid Lines (Subdivided 9 cadastral cells)
  const dLat = (lat1 - lat0) / 3.0;
  const dLon = (lon1 - lon0) / 3.0;
  const gridPoints = [];

  for (let k = 1; k <= 2; k++) {
    const latK = lat0 + k * dLat;
    const pts = createCurvedLinePoints(latK, lon0, latK, lon1, 24, off * 0.9);
    for (let i = 0; i < pts.length - 1; i++) {
      gridPoints.push(pts[i], pts[i + 1]);
    }
  }
  for (let k = 1; k <= 2; k++) {
    const lonK = lon0 + k * dLon;
    const pts = createCurvedLinePoints(lat0, lonK, lat1, lonK, 24, off * 0.9);
    for (let i = 0; i < pts.length - 1; i++) {
      gridPoints.push(pts[i], pts[i + 1]);
    }
  }

  const gridGeo = new THREE.BufferGeometry().setFromPoints(gridPoints);
  const gridMat = new THREE.LineBasicMaterial({
    color: gridColor,
    transparent: true,
    opacity: 0.32,
    blending: THREE.AdditiveBlending
  });
  group.add(new THREE.LineSegments(gridGeo, gridMat));

  // 3. Technical Cadastral Corner Brackets (┌ ┐ ┘ └)
  const bFrac = 0.22;
  const bLat = dLat * bFrac;
  const bLon = dLon * bFrac;
  const bracketPoints = [];

  // BL
  bracketPoints.push(...createCurvedLinePoints(lat0 + bLat, lon0, lat0, lon0, 6, bracketOff));
  bracketPoints.push(...createCurvedLinePoints(lat0, lon0, lat0, lon0 + bLon, 6, bracketOff));
  // BR
  bracketPoints.push(...createCurvedLinePoints(lat0, lon1 - bLon, lat0, lon1, 6, bracketOff));
  bracketPoints.push(...createCurvedLinePoints(lat0, lon1, lat0 + bLat, lon1, 6, bracketOff));
  // TR
  bracketPoints.push(...createCurvedLinePoints(lat1 - bLat, lon1, lat1, lon1, 6, bracketOff));
  bracketPoints.push(...createCurvedLinePoints(lat1, lon1, lat1, lon1 - bLon, 6, bracketOff));
  // TL
  bracketPoints.push(...createCurvedLinePoints(lat1, lon0 + bLon, lat1, lon0, 6, bracketOff));
  bracketPoints.push(...createCurvedLinePoints(lat1, lon0, lat1 - bLat, lon0, 6, bracketOff));

  const bracketGeo = new THREE.BufferGeometry().setFromPoints(bracketPoints);
  const bracketMat = new THREE.LineBasicMaterial({
    color: 0xffffff,
    transparent: true,
    opacity: 0.95
  });
  group.add(new THREE.LineSegments(bracketGeo, bracketMat));

  // 4. Cadastral Survey Pins at 4 Corners
  const cornerCoords = [
    [lat0, lon0], [lat0, lon1], [lat1, lon1], [lat1, lon0]
  ];
  cornerCoords.forEach(([cLat, cLon]) => {
    const cp = getHeartSurfacePoint(cLat, cLon);
    const cn = getHeartSurfaceNormal(cLat, cLon);
    const pinGeo = new THREE.SphereGeometry(0.005, 8, 8);
    const pinMat = new THREE.MeshBasicMaterial({ color: outerColor });
    const pinMesh = new THREE.Mesh(pinGeo, pinMat);
    pinMesh.position.set(cp[0] + cn[0] * 0.006, cp[1] + cn[1] * 0.006, cp[2] + cn[2] * 0.006);
    group.add(pinMesh);
  });

  return group;
}

function createPlotMeshGroup(plot) {
  const plotGroup = new THREE.Group();
  plotGroup.userData = plot;

  const bounds = computeSectorBounds(parseFloat(plot.lat), parseFloat(plot.lon));
  // Compact tangent-projected 3D mesh with smooth stone elevation & normal relief (zero edge tearing)
  const groundGeo = createTangentPlotGeometry(bounds.lat, bounds.lon, 0.36, 0.2025, 48, 27);
  const maps = createGroundEngravingMaps(plot);
  const groundMat = new THREE.MeshStandardMaterial({
    map: maps.map,
    normalMap: maps.normalMap,
    normalScale: new THREE.Vector2(0.85, 0.85),
    displacementMap: maps.displacementMap,
    displacementScale: 0.0034,
    displacementBias: 0.0,
    transparent: true,
    alphaTest: 0.015,
    depthWrite: false,
    roughness: 0.96,
    metalness: 0.0,
    polygonOffset: true,
    polygonOffsetFactor: -4,
    polygonOffsetUnits: -4
  });
  const groundMesh = new THREE.Mesh(groundGeo, groundMat);
  plotGroup.add(groundMesh);

  return plotGroup;
}

// ============================================================================
// 7. Moderation System
// ============================================================================
const STOP_WORDS = [
  'казино', 'крипта', 'ставки', '1xbet', 'порно', 'секс', 'реклама', 'купи', 'скидки', 
  'нарко', 'оружие', 'блять', 'сука', 'хуй', 'пизда', 'ебать', 'заработок'
];

function moderateText(names, message) {
  const fullText = (names + ' ' + message).toLowerCase();

  if (names.trim().length < 2) {
    return { ok: false, error: 'Укажите имена дарителя и получателя.' };
  }
  if (message.trim().length < 3) {
    return { ok: false, error: 'Напишите текст признания или пожелания.' };
  }
  if (message.length > 70) {
    return { ok: false, error: 'Текст превышает допустимый лимит (до 70 символов).' };
  }

  for (const word of STOP_WORDS) {
    if (fullText.includes(word)) {
      return { 
        ok: false, 
        error: `Текст содержит недопустимое слово ("${word}"). Разрешены только добрые романтические пожелания.` 
      };
    }
  }

  return { ok: true };
}

// ============================================================================
// 8. Event Listeners & Interactive Controls
// ============================================================================
function setupEventListeners() {
  window.addEventListener('resize', onWindowResize);

  const container = document.getElementById('canvas-container');
  container.addEventListener('pointerdown', onPointerDown);
  container.addEventListener('pointermove', onPointerMove);
  container.addEventListener('dblclick', onDoubleClickLand);

  // Action buttons
  document.getElementById('btn-open-order').addEventListener('click', () => openOrderModal());
  document.getElementById('btn-close-order').addEventListener('click', closeOrderModal);
  document.getElementById('btn-close-cert').addEventListener('click', closeCertModal);
  document.getElementById('btn-random-view').addEventListener('click', focusRandomPlot);
  document.getElementById('btn-print-cert').addEventListener('click', printCertificate);

  // Grid, Top & Orbit view controls
  document.getElementById('btn-toggle-grid').addEventListener('click', toggleSectorGrid);
  document.getElementById('btn-top-view').addEventListener('click', resetToTopView);
  document.getElementById('btn-orbit-view').addEventListener('click', resetToOrbitView);

  // Love Card HUD controls
  document.getElementById('btn-close-love-card').addEventListener('click', hideLoveCard);
  document.getElementById('btn-card-open-cert').addEventListener('click', () => {
    if (activePlotForCard) openCertificate(activePlotForCard);
  });

  // Location selector switch
  document.getElementById('btn-pick-location').addEventListener('click', startPickingLocation);

  // Form input counter
  const msgInput = document.getElementById('input-message');
  msgInput.addEventListener('input', (e) => {
    document.getElementById('char-count').innerText = `${e.target.value.length}/70`;
  });

  // Payment option radio
  document.querySelectorAll('.payment-option').forEach(el => {
    el.addEventListener('click', () => {
      document.querySelectorAll('.payment-option').forEach(p => p.classList.remove('selected'));
      el.classList.add('selected');
    });
  });

  // Submit button
  document.getElementById('btn-submit-order').addEventListener('click', handleOrderSubmission);
}

function onWindowResize() {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
}

function onPointerMove(event) {
  const container = document.getElementById('canvas-container');
  const tooltip = document.getElementById('plot-tooltip');
  if (!pinsGroup || !tooltip || currentZoomMode === 'macro' || isSelectingPlot) {
    if (tooltip) tooltip.classList.remove('visible');
    if (container) container.style.cursor = isSelectingPlot ? 'crosshair' : 'grab';
    return;
  }

  mouse.x = (event.clientX / window.innerWidth) * 2 - 1;
  mouse.y = -(event.clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(mouse, camera);

  const hits = raycaster.intersectObjects(pinsGroup.children, true);
  if (hits.length > 0) {
    let grp = hits[0].object;
    while (grp.parent && !grp.userData.id) grp = grp.parent;
    if (grp && grp.userData && grp.userData.id) {
      container.style.cursor = 'pointer';
      document.getElementById('tooltip-coords').innerText = grp.userData.id;
      document.getElementById('tooltip-names').innerText = grp.userData.names;
      document.getElementById('tooltip-msg').innerText = `«${grp.userData.message}»`;
      tooltip.style.left = `${event.clientX}px`;
      tooltip.style.top = `${event.clientY}px`;
      tooltip.classList.add('visible');
      return;
    }
  }
  tooltip.classList.remove('visible');
  container.style.cursor = 'grab';
}

function onPointerDown(event) {
  if (event.clientY < 90 || event.clientY > window.innerHeight - 90) return;

  mouse.x = (event.clientX / window.innerWidth) * 2 - 1;
  mouse.y = -(event.clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(mouse, camera);

  // 1. Picking a custom plot on the Moon surface
  if (isSelectingPlot) {
    const intersects = raycaster.intersectObject(heartMoonMesh);
    if (intersects.length > 0) {
      const point = intersects[0].point;
      selectedCoordinates = calculateCoordsFromPoint(point);

      const hx = point.x / HEART_SCALE;
      const hy = point.y / HEART_SCALE + Y0_TAUBIN;
      const hz = point.z / HEART_SCALE;
      const [nx, ny, nz] = getTaubinNormal(hx, hy, hz);
      const normal = new THREE.Vector3(nx, ny, nz);

      selectionMarker.position.copy(point).add(normal.clone().multiplyScalar(0.01));
      selectionMarker.lookAt(point.clone().add(normal.clone().multiplyScalar(2.0)));
      selectionMarker.visible = true;

      // Render micro-grid for selected plot
      renderLocalMicroGrid(selectedCoordinates);

      isSelectingPlot = false;
      document.getElementById('picking-hint').style.display = 'none';
      openOrderModal(selectedCoordinates);
    }
    return;
  }

  // 2. Click on existing plot / beacon (disabled in macro mode so dragging on a monument rotates smoothly)
  if (currentZoomMode !== 'macro') {
    const pinIntersects = raycaster.intersectObjects(pinsGroup.children, true);
    if (pinIntersects.length > 0) {
      let clickedGroup = pinIntersects[0].object;
      while (clickedGroup.parent && !clickedGroup.userData.id) {
        clickedGroup = clickedGroup.parent;
      }

      if (clickedGroup && clickedGroup.userData) {
        showLoveCard(clickedGroup.userData);
        focusPlot(clickedGroup.userData);
      }
      return;
    }
  }
  if (!event.target.closest('#love-card') && !event.target.closest('.bottom-controls')) {
    hideLoveCard();
  }
}

// Double click to land anywhere on the moon surface!
function onDoubleClickLand(event) {
  mouse.x = (event.clientX / window.innerWidth) * 2 - 1;
  mouse.y = -(event.clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(mouse, camera);

  // Check if double-click hit a plot pin or ground decal directly
  if (pinsGroup) {
    const pinIntersects = raycaster.intersectObjects(pinsGroup.children, true);
    if (pinIntersects.length > 0) {
      let clickedGroup = pinIntersects[0].object;
      while (clickedGroup.parent && !clickedGroup.userData.id) {
        clickedGroup = clickedGroup.parent;
      }
      if (clickedGroup && clickedGroup.userData) {
        showLoveCard(clickedGroup.userData);
        focusPlot(clickedGroup.userData);
        return;
      }
    }
  }

  const intersects = raycaster.intersectObject(heartMoonMesh);
  if (intersects.length > 0) {
    const point = intersects[0].point;
    const bounds = calculateCoordsFromPoint(point);

    // Check if this cell contains an existing plot
    const matchingPlot = plots.find(p => p.row === bounds.row && p.col === bounds.col);
    if (matchingPlot) {
      showLoveCard(matchingPlot);
      focusPlot(matchingPlot);
      return;
    }

    const hx = point.x / HEART_SCALE;
    const hy = point.y / HEART_SCALE + Y0_TAUBIN;
    const hz = point.z / HEART_SCALE;
    const [nx, ny, nz] = getTaubinNormal(hx, hy, hz);
    const normal = new THREE.Vector3(nx, ny, nz);
    renderLocalMicroGrid(bounds);
    if (gridLinesGroup) gridLinesGroup.visible = false;
    landOnPoint(point, normal, bounds);
  }
}

// ============================================================================
// 9. Cinematic Macro-Zoom System (Ground Level Inspection)
// ============================================================================
// Build 3D Surface Stage (Expedition Floodlight Rigs, Spotlights, and Shimmering Gold & Silver Regolith Dust)
function buildMacroSurfaceStage(plot, bounds, point, normal) {
  if (macroStageGroup) {
    scene.remove(macroStageGroup);
    macroStageGroup.traverse(child => {
      if (child.geometry) child.geometry.dispose();
      if (child.material) {
        if (child.material.map) child.material.map.dispose();
        child.material.dispose();
      }
    });
    macroStageGroup = null;
  }

  macroStageGroup = new THREE.Group();

  const n = normal.clone().normalize();
  let up = new THREE.Vector3(0, 1, 0);
  if (Math.abs(n.dot(up)) > 0.85) up = new THREE.Vector3(0, 0, 1);
  const tangent = new THREE.Vector3().crossVectors(up, n).normalize();
  const bitangent = new THREE.Vector3().crossVectors(n, tangent).normalize();

  const cellW = 0.45;
  const cellH = 0.25;

  // 1. Uniform Raking Solar Key Light aligned with upper-right azimuth (reveals craters cleanly without cone vignette)
  const solarDir = tangent.clone().multiplyScalar(0.72)
    .addScaledVector(bitangent, 0.36)
    .addScaledVector(n, 0.52)
    .normalize();
  const grazingSun = new THREE.DirectionalLight(0xfff7ea, 1.35);
  grazingSun.position.copy(point.clone().addScaledVector(solarDir, 3.0));
  grazingSun.target.position.copy(point);
  macroStageGroup.add(grazingSun);
  macroStageGroup.add(grazingSun.target);

  // Soft lateral regolith fill skimming from shadow side to preserve dark crevice readability
  const lateralFill = new THREE.DirectionalLight(0x9fb4cc, 0.38);
  const fillDir = tangent.clone().multiplyScalar(-0.70).addScaledVector(bitangent, -0.40).addScaledVector(n, 0.32).normalize();
  lateralFill.position.copy(point.clone().addScaledVector(fillDir, 2.0));
  lateralFill.target.position.copy(point);
  macroStageGroup.add(lateralFill);
  macroStageGroup.add(lateralFill.target);

  // Gentle ambient bounce light from sunlit surrounding highlands
  const groundBounce = new THREE.PointLight(0xd2c4ba, 0.28, 3.0);
  groundBounce.position.copy(point).addScaledVector(n, 0.22);
  macroStageGroup.add(groundBounce);

  scene.add(macroStageGroup);
}

function focusPlot(plot, instant = false) {
  // Hide global coarse grid in macro view to avoid scale confusion
  if (gridLinesGroup) gridLinesGroup.visible = false;

  const [x, y, z] = plot.pos;
  const point = new THREE.Vector3(x, y, z);
  const hx = x / HEART_SCALE;
  const hy = y / HEART_SCALE + Y0_TAUBIN;
  const hz = z / HEART_SCALE;
  const [nx, ny, nz] = getTaubinNormal(hx, hy, hz);
  const normal = new THREE.Vector3(nx, ny, nz);

  // Render local micro-grid for this exact cadastral cell
  const bounds = computeSectorBounds(parseFloat(plot.lat), parseFloat(plot.lon));
  renderLocalMicroGrid(bounds);

  // Build the cinematic ground-level stage illumination
  buildMacroSurfaceStage(plot, bounds, point, normal);

  landOnPoint(point, normal, plot, instant);
}

function landOnPoint(targetPoint, normal, plot = null, instant = false) {
  controls.autoRotate = false;
  controls.minDistance = 0.15;
  controls.maxDistance = 35.0;

  const tooltip = document.getElementById('plot-tooltip');
  if (tooltip) tooltip.classList.remove('visible');

  const n = normal.clone().normalize();
  let up = new THREE.Vector3(0, 1, 0);
  if (Math.abs(n.dot(up)) > 0.85) up = new THREE.Vector3(0, 0, 1);
  const tangent = new THREE.Vector3().crossVectors(up, n).normalize();
  const bitangent = new THREE.Vector3().crossVectors(n, tangent).normalize();

  // Frame compact tangent-projected 3D sculpture cleanly clear of right HUD Love Card and bottom controls
  const hasPlotCard = Boolean(plot && plot.id);
  const rightBias = hasPlotCard ? 0.068 : 0.0;

  const targetCamPos = targetPoint.clone()
    .add(n.clone().multiplyScalar(0.265))
    .sub(bitangent.clone().multiplyScalar(0.172))
    .add(tangent.clone().multiplyScalar(rightBias * 0.78));

  const lookTarget = targetPoint.clone()
    .add(tangent.clone().multiplyScalar(rightBias))
    .sub(bitangent.clone().multiplyScalar(0.010));

  if (instant) {
    camera.position.copy(targetCamPos);
    controls.target.copy(lookTarget);
    currentCameraTarget = null;
  } else {
    currentCameraTarget = {
      startCam: camera.position.clone(),
      startLook: controls.target.clone(),
      cameraPos: targetCamPos,
      lookTarget: lookTarget,
      startTime: performance.now(),
      duration: 1500
    };
  }

  currentZoomMode = 'macro';
  document.getElementById('zoom-level-text').innerText = 'Макро (Поверхность)';
  document.getElementById('btn-orbit-view').style.display = 'inline-block';
}

function resetToTopView() {
  if (pinsGroup) {
    pinsGroup.children.forEach(group => {
      group.children.forEach(child => {
        child.visible = true;
      });
    });
  }

  currentCameraTarget = {
    startCam: camera.position.clone(),
    startLook: controls.target.clone(),
    cameraPos: new THREE.Vector3(0, 13.5, 9.5),
    lookTarget: new THREE.Vector3(0, 0.5, 0),
    startTime: performance.now(),
    duration: 1300
  };

  if (macroStageGroup) {
    scene.remove(macroStageGroup);
    macroStageGroup = null;
  }
  while (microGridGroup.children.length > 0) {
    const obj = microGridGroup.children[0];
    microGridGroup.remove(obj);
    if (obj.geometry) obj.geometry.dispose();
  }

  controls.autoRotate = false;
  controls.minDistance = 5.0;
  controls.maxDistance = 35.0;

  currentZoomMode = 'top';
  if (gridLinesGroup) gridLinesGroup.visible = isGridVisible;
  document.getElementById('zoom-level-text').innerText = 'Вид сверху';
  document.getElementById('btn-orbit-view').style.display = 'inline-block';
  hideLoveCard();
}

function resetToOrbitView() {
  if (pinsGroup) {
    pinsGroup.children.forEach(group => {
      group.children.forEach(child => {
        child.visible = true;
      });
    });
  }

  currentCameraTarget = {
    startCam: camera.position.clone(),
    startLook: controls.target.clone(),
    cameraPos: new THREE.Vector3(0, 0, 16),
    lookTarget: new THREE.Vector3(0, 0, 0),
    startTime: performance.now(),
    duration: 1200
  };

  if (macroStageGroup) {
    scene.remove(macroStageGroup);
    macroStageGroup = null;
  }
  while (microGridGroup.children.length > 0) {
    const obj = microGridGroup.children[0];
    microGridGroup.remove(obj);
    if (obj.geometry) obj.geometry.dispose();
  }

  controls.autoRotate = true;
  controls.autoRotateSpeed = -0.45;
  controls.minDistance = 5.0;
  controls.maxDistance = 35.0;

  currentZoomMode = 'orbit';
  if (gridLinesGroup) gridLinesGroup.visible = isGridVisible;
  document.getElementById('zoom-level-text').innerText = 'Орбита';
  document.getElementById('btn-orbit-view').style.display = 'none';
  hideLoveCard();
}

function toggleSectorGrid() {
  isGridVisible = !isGridVisible;
  if (currentZoomMode === 'macro') {
    if (gridLinesGroup) gridLinesGroup.visible = false;
    if (microGridGroup) {
      microGridGroup.children.forEach(child => {
        if (child !== activeCellBorder) {
          child.visible = isGridVisible;
        }
      });
    }
  } else {
    if (gridLinesGroup) gridLinesGroup.visible = isGridVisible;
  }
  const btn = document.getElementById('btn-toggle-grid');
  if (isGridVisible) {
    btn.style.background = 'rgba(95, 168, 229, 0.3)';
    btn.style.borderColor = '#5fa8e5';
  } else {
    btn.style.background = '';
    btn.style.borderColor = '';
  }
}

function focusRandomPlot() {
  if (plots.length === 0) {
    alert('На Луне пока нет зарегистрированных признаний. Нажмите «Оставить след», чтобы зарегистрировать первое признание!');
    return;
  }
  const randomPlot = plots[Math.floor(Math.random() * plots.length)];
  showLoveCard(randomPlot);
  focusPlot(randomPlot);
}

function startPickingLocation() {
  closeOrderModal();
  hideLoveCard();
  isSelectingPlot = true;
  document.getElementById('picking-hint').style.display = 'block';
  controls.autoRotate = false;
}

// ============================================================================
// 10. Floating Love Card HUD & Modals
// ============================================================================
function showLoveCard(plot) {
  activePlotForCard = plot;
  const card = document.getElementById('love-card');
  document.getElementById('card-plot-id').innerText = plot.id;
  document.getElementById('card-names').innerText = plot.names;
  document.getElementById('card-message').innerText = `«${plot.message}»`;
  document.getElementById('card-coords').innerText = `Широта: ${plot.lat}° N | Долгота: ${plot.lon}° E`;
  document.getElementById('card-date').innerText = plot.date;
  card.classList.add('active');
}

function hideLoveCard() {
  document.getElementById('love-card').classList.remove('active');
  activePlotForCard = null;
}

function openOrderModal(coords = null) {
  hideLoveCard();
  const modal = document.getElementById('order-modal');
  modal.classList.add('active');
  controls.autoRotate = false;

  if (!coords) {
    selectedCoordinates = generateRandomCoords();
  } else {
    selectedCoordinates = coords;
  }

  document.getElementById('current-coords-text').innerText = 
    `${selectedCoordinates.plotId} [${selectedCoordinates.lat}° N, ${selectedCoordinates.lon}° E]`;
}

function closeOrderModal() {
  document.getElementById('order-modal').classList.remove('active');
  if (currentZoomMode === 'orbit') {
    controls.minDistance = 5.0;
  }
}

function closeCertModal() {
  document.getElementById('cert-modal').classList.remove('active');
}

function handleOrderSubmission() {
  const names = document.getElementById('input-names').value;
  const message = document.getElementById('input-message').value;
  const style = document.getElementById('select-style').value;
  const disclaimerChecked = document.getElementById('chk-disclaimer').checked;

  const statusEl = document.getElementById('order-status');
  statusEl.style.display = 'block';

  if (!disclaimerChecked) {
    statusEl.innerText = 'Пожалуйста, подтвердите согласие с условиями оферты.';
    statusEl.style.color = '#ef4444';
    return;
  }

  const modResult = moderateText(names, message);
  if (!modResult.ok) {
    statusEl.innerText = modResult.error;
    statusEl.style.color = '#ef4444';
    return;
  }

  const selectedPayOption = document.querySelector('.payment-option.selected').innerText.trim();
  statusEl.innerText = `Подключение к шлюзу (${selectedPayOption})... Оплата...`;
  statusEl.style.color = '#e5b95f';

  const submitBtn = document.getElementById('btn-submit-order');
  submitBtn.disabled = true;

  setTimeout(() => {
    statusEl.innerText = 'Оплата прошла успешно! Гравировка на Луне...';
    statusEl.style.color = '#10b981';

    const newPlot = {
      id: selectedCoordinates.plotId,
      names: names.trim(),
      message: message.trim(),
      style: style,
      lat: selectedCoordinates.lat,
      lon: selectedCoordinates.lon,
      date: new Date().toISOString().split('T')[0],
      pos: selectedCoordinates.pos,
      corners: selectedCoordinates.corners,
      row: selectedCoordinates.row,
      col: selectedCoordinates.col
    };

    plots.unshift(newPlot);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(plots));
    } catch (e) {}

    // Add Ground Decal & Starlight Beacon to scene
    const pin = createPlotMeshGroup(newPlot);
    pinsGroup.add(pin);
    updateStats();

    setTimeout(() => {
      submitBtn.disabled = false;
      closeOrderModal();
      showLoveCard(newPlot);
      focusPlot(newPlot);
      selectionMarker.visible = false;
    }, 900);

  }, 1200);
}

function openCertificate(plot) {
  document.getElementById('cert-id').innerText = plot.id;
  document.getElementById('cert-date').innerText = plot.date;
  document.getElementById('cert-names').innerText = plot.names;
  document.getElementById('cert-msg').innerText = `«${plot.message}»`;
  document.getElementById('cert-coords').innerText = `Широта: ${plot.lat}° N | Долгота: ${plot.lon}° E`;
  document.getElementById('cert-modal').classList.add('active');
}

function printCertificate() {
  window.print();
}

function updateStats() {
  document.getElementById('stats-count').innerText = plots.length;
}

// ============================================================================
// 11. Main Animation Loop
// ============================================================================
function animate() {
  requestAnimationFrame(animate);

  // Atmospheric heart halo (only visible from orbit / top view, hidden in macro view)
  if (haloMesh) {
    haloMesh.visible = (currentZoomMode !== 'macro');
  }

  // Planet Earth rotation & clouds drift in distant celestial background
  if (earthMesh) {
    earthMesh.rotation.y += 0.00040;
  }
  if (earthCloudsMesh) {
    earthCloudsMesh.rotation.y += 0.00041;
  }


  // Smooth camera flight (Cubic Ease-Out)
  if (currentCameraTarget) {
    const elapsed = performance.now() - currentCameraTarget.startTime;
    const progress = Math.min(elapsed / currentCameraTarget.duration, 1);
    const ease = 1 - Math.pow(1 - progress, 3);

    if (currentCameraTarget.startCam && currentCameraTarget.startLook) {
      camera.position.copy(currentCameraTarget.startCam).lerp(currentCameraTarget.cameraPos, ease);
      controls.target.copy(currentCameraTarget.startLook).lerp(currentCameraTarget.lookTarget, ease);
    } else {
      camera.position.lerp(currentCameraTarget.cameraPos, 0.08);
      controls.target.lerp(currentCameraTarget.lookTarget, 0.08);
    }

    if (progress >= 1) {
      camera.position.copy(currentCameraTarget.cameraPos);
      controls.target.copy(currentCameraTarget.lookTarget);
      currentCameraTarget = null;
    }
  }

  controls.update();
  renderer.render(scene, camera);
}

// Launch application
window.addEventListener('DOMContentLoaded', initScene);
