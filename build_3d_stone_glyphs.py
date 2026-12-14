"""Generate sculpted 3D lunar basalt stone glyph and rock boulder GLB assets.

Extracts bold contours from Exo2-Black.ttf, performs boundary-preserving
Delaunay triangulation with adaptive interior mesh refinement, extrudes
multi-ring side walls, applies multi-scale 3D rock fracture displacement,
impact micro-craters, box-projected UVs, and per-vertex ambient occlusion,
and exports binary glTF 2.0 (.glb) meshes for Three.js GLTFLoader.
"""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np
import shapely
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import polygonize, unary_union


BASE_DIR = Path(__file__).resolve().parent
FONT_PATH = BASE_DIR / "fonts" / "Exo2-Black.ttf"
SRC_MANIFEST_PATH = BASE_DIR / "stone_alphabet" / "manifest.json"
OUT_DIR = BASE_DIR / "stone_3d_glyphs"
GLYPHS_OUT_DIR = OUT_DIR / "glyphs"
ROCKS_OUT_DIR = OUT_DIR / "rocks"


class PolyCollectorPen(BasePen):
    """Flatten TTF/OTF glyph contours into sampled polygon rings."""

    def __init__(self, glyph_set, step_len: float = 20.0):
        super().__init__(glyph_set)
        self.contours: list[list[tuple[float, float]]] = []
        self.cur: list[tuple[float, float]] = []
        self.step_len = step_len

    def _moveTo(self, p0):
        if len(self.cur) >= 3:
            self.contours.append(self.cur)
        self.cur = [p0]

    def _lineTo(self, p1):
        p0 = self.cur[-1]
        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        n = max(1, int(math.ceil(dist / self.step_len)))
        for i in range(1, n + 1):
            t = i / n
            self.cur.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))

    def _qCurveToOne(self, p1, p2):
        p0 = self.cur[-1]
        est = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) + math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        n = max(4, int(math.ceil(est / self.step_len)))
        for i in range(1, n + 1):
            t = i / n
            mt = 1.0 - t
            x = mt * mt * p0[0] + 2.0 * mt * t * p1[0] + t * t * p2[0]
            y = mt * mt * p0[1] + 2.0 * mt * t * p1[1] + t * t * p2[1]
            self.cur.append((x, y))

    def _curveToOne(self, p1, p2, p3):
        p0 = self.cur[-1]
        est = (
            math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            + math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            + math.hypot(p3[0] - p2[0], p3[1] - p2[1])
        )
        n = max(6, int(math.ceil(est / self.step_len)))
        for i in range(1, n + 1):
            t = i / n
            mt = 1.0 - t
            x = mt**3 * p0[0] + 3.0 * mt**2 * t * p1[0] + 3.0 * mt * t**2 * p2[0] + t**3 * p3[0]
            y = mt**3 * p0[1] + 3.0 * mt**2 * t * p1[1] + 3.0 * mt * t**2 * p2[1] + t**3 * p3[1]
            self.cur.append((x, y))

    def _closePath(self):
        if len(self.cur) >= 3:
            self.contours.append(self.cur)
        self.cur = []

    def _endPath(self):
        self._closePath()


# ---------------------------------------------------------------------------
# Deterministic 3D Noise & Rock Fracture Helpers (Vectorized with NumPy)
# ---------------------------------------------------------------------------
def _hash3(ix: np.ndarray, iy: np.ndarray, iz: np.ndarray, seed: int) -> np.ndarray:
    n = (
        ix.astype(np.int64) * 374761393
        + iy.astype(np.int64) * 668265263
        + iz.astype(np.int64) * 2147483647
        + int(seed) * 1442695041
    )
    n = (n ^ (n >> 13)) * 1274126177
    n = (n ^ (n >> 16)) & 0xFFFFFFFF
    return n.astype(np.float64) / 4294967295.0


def value_noise_3d(x: np.ndarray, y: np.ndarray, z: np.ndarray, seed: int) -> np.ndarray:
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    iz = np.floor(z).astype(np.int64)
    fx = x - ix
    fy = y - iy
    fz = z - iz
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    uz = fz * fz * (3.0 - 2.0 * fz)

    c000 = _hash3(ix, iy, iz, seed)
    c100 = _hash3(ix + 1, iy, iz, seed)
    c010 = _hash3(ix, iy + 1, iz, seed)
    c110 = _hash3(ix + 1, iy + 1, iz, seed)
    c001 = _hash3(ix, iy, iz + 1, seed)
    c101 = _hash3(ix + 1, iy, iz + 1, seed)
    c011 = _hash3(ix, iy + 1, iz + 1, seed)
    c111 = _hash3(ix + 1, iy + 1, iz + 1, seed)

    c00 = c000 * (1.0 - ux) + c100 * ux
    c10 = c010 * (1.0 - ux) + c110 * ux
    c01 = c001 * (1.0 - ux) + c101 * ux
    c11 = c011 * (1.0 - ux) + c111 * ux

    c0 = c00 * (1.0 - uy) + c10 * uy
    c1 = c01 * (1.0 - uy) + c11 * uy
    return c0 * (1.0 - uz) + c1 * uz


def fbm_3d(x: np.ndarray, y: np.ndarray, z: np.ndarray, seed: int, octaves: int = 4) -> np.ndarray:
    total = np.zeros_like(x, dtype=np.float64)
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for o in range(octaves):
        total += amp * value_noise_3d(x * freq, y * freq, z * freq, seed + o * 97)
        norm += amp
        amp *= 0.5
        freq *= 2.07
    return total / norm


def ridged_3d(x: np.ndarray, y: np.ndarray, z: np.ndarray, seed: int, octaves: int = 3) -> np.ndarray:
    total = np.zeros_like(x, dtype=np.float64)
    amp = 0.5
    freq = 1.0
    norm = 0.0
    for o in range(octaves):
        v = 1.0 - np.abs(value_noise_3d(x * freq, y * freq, z * freq, seed + o * 131) * 2.0 - 1.0)
        total += amp * (v * v)
        norm += amp
        amp *= 0.5
        freq *= 2.13
    return total / norm


# ---------------------------------------------------------------------------
# 2D Constrained Triangulation + Red-Green Refinement (Zero T-junctions)
# ---------------------------------------------------------------------------
def _dedup_ring(coords: list[tuple[float, float]], eps: float = 1e-5) -> list[tuple[float, float]]:
    pts = list(coords)
    if len(pts) >= 2 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < eps:
        pts = pts[:-1]
    clean = []
    for p in pts:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) >= eps:
            clean.append(p)
    if len(clean) >= 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < eps:
        clean = clean[:-1]
    return clean


def triangulate_polygon_refined(poly: Polygon, seg_step: float = 0.036, max_edge: float = 0.052):
    """Triangulate polygon with holes while keeping boundary rings exact."""
    poly = orient(poly.segmentize(seg_step), sign=1.0)

    verts: list[tuple[float, float]] = []
    vmap: dict[tuple[int, int], int] = {}

    def get_vid(pt: tuple[float, float]) -> int:
        key = (round(pt[0] * 100000), round(pt[1] * 100000))
        vid = vmap.get(key)
        if vid is None:
            vid = len(verts)
            verts.append((float(pt[0]), float(pt[1])))
            vmap[key] = vid
        return vid

    rings: list[tuple[list[int], bool]] = []
    ext = _dedup_ring(list(poly.exterior.coords))
    if len(ext) < 3:
        return None
    rings.append(([get_vid(p) for p in ext], False))

    for interior in poly.interiors:
        hole = _dedup_ring(list(interior.coords))
        if len(hole) >= 3:
            rings.append(([get_vid(p) for p in hole], True))

    # Build boundary edge set so refinement never splits boundary edges
    boundary_edges: set[tuple[int, int]] = set()
    for r_ids, _ in rings:
        n = len(r_ids)
        for i in range(n):
            a, b = r_ids[i], r_ids[(i + 1) % n]
            boundary_edges.add((min(a, b), max(a, b)))

    cdt = shapely.constrained_delaunay_triangles(poly)
    tris: list[tuple[int, int, int]] = []
    for g in cdt.geoms:
        rc = _dedup_ring(list(g.exterior.coords))
        if len(rc) != 3:
            continue
        i0, i1, i2 = get_vid(rc[0]), get_vid(rc[1]), get_vid(rc[2])
        if len({i0, i1, i2}) < 3:
            continue
        # Ensure CCW
        x0, y0 = verts[i0]
        x1, y1 = verts[i1]
        x2, y2 = verts[i2]
        cross = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
        if cross < 0:
            i1, i2 = i2, i1
        tris.append((i0, i1, i2))

    # Red-Green adaptive refinement of interior edges longer than max_edge
    for _ in range(3):
        edge_mid: dict[tuple[int, int], int] = {}
        for a, b, c in tris:
            for u, v in ((a, b), (b, c), (c, a)):
                ek = (min(u, v), max(u, v))
                if ek in boundary_edges or ek in edge_mid:
                    continue
                d = math.hypot(verts[u][0] - verts[v][0], verts[u][1] - verts[v][1])
                if d > max_edge:
                    mx = 0.5 * (verts[u][0] + verts[v][0])
                    my = 0.5 * (verts[u][1] + verts[v][1])
                    edge_mid[ek] = len(verts)
                    verts.append((mx, my))

        if not edge_mid:
            break

        new_tris: list[tuple[int, int, int]] = []
        for i0, i1, i2 in tris:
            m01 = edge_mid.get((min(i0, i1), max(i0, i1)))
            m12 = edge_mid.get((min(i1, i2), max(i1, i2)))
            m20 = edge_mid.get((min(i2, i0), max(i2, i0)))
            cnt = (m01 is not None) + (m12 is not None) + (m20 is not None)
            if cnt == 0:
                new_tris.append((i0, i1, i2))
            elif cnt == 3:
                new_tris.extend([
                    (i0, m01, m20),
                    (m01, i1, m12),
                    (m20, m12, i2),
                    (m01, m12, m20),
                ])
            elif cnt == 2:
                # Rotate so i0 is between the two split edges
                if m01 is None:
                    i0, i1, i2 = i2, i0, i1
                    m01, m12, m20 = m20, m01, m12
                elif m20 is None:
                    i0, i1, i2 = i1, i2, i0
                    m01, m12, m20 = m12, m20, m01
                # Now m01 and m20 are split, opposite edge i1-i2 is unsplit
                new_tris.append((i0, m01, m20))
                d1 = math.hypot(verts[m01][0] - verts[i2][0], verts[m01][1] - verts[i2][1])
                d2 = math.hypot(verts[m20][0] - verts[i1][0], verts[m20][1] - verts[i1][1])
                if d1 <= d2:
                    new_tris.extend([(m01, i1, i2), (m01, i2, m20)])
                else:
                    new_tris.extend([(m01, i1, m20), (m20, i1, i2)])
            else:
                # cnt == 1
                if m12 is not None:
                    i0, i1, i2 = i1, i2, i0
                    m01 = m12
                elif m20 is not None:
                    i0, i1, i2 = i2, i0, i1
                    m01 = m20
                new_tris.extend([(i0, m01, i2), (m01, i1, i2)])
        tris = new_tris

    return np.array(verts, dtype=np.float64), np.array(tris, dtype=np.int32), rings, poly


# ---------------------------------------------------------------------------
# 3D Sculpting of Glyph Monoliths & Lunar Boulders
# ---------------------------------------------------------------------------
def _compute_vertex_normals(pos: np.ndarray, idx: np.ndarray) -> np.ndarray:
    normals = np.zeros_like(pos, dtype=np.float64)
    v0 = pos[idx[:, 0]]
    v1 = pos[idx[:, 1]]
    v2 = pos[idx[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    np.add.at(normals, idx[:, 0], fn)
    np.add.at(normals, idx[:, 1], fn)
    np.add.at(normals, idx[:, 2], fn)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    lengths = np.where(lengths < 1e-10, 1.0, lengths)
    return normals / lengths


def _pick_craters(verts_2d: np.ndarray, dists: np.ndarray, seed: int):
    rng = np.random.default_rng(seed)
    cands = np.where(dists > 0.055)[0]
    if len(cands) == 0:
        return []
    craters = []
    for _ in range(3):
        if len(cands) == 0:
            break
        pick = int(rng.choice(cands))
        cx, cy = verts_2d[pick]
        max_r = min(0.11, float(dists[pick]) * 0.92)
        if max_r < 0.040:
            continue
        cr = float(rng.uniform(0.036, max_r))
        # Avoid overlapping previous craters
        if any(math.hypot(cx - ox, cy - oy) < (cr + orad) * 1.15 for ox, oy, orad, _ in craters):
            continue
        depth = float(rng.uniform(0.022, 0.038))
        craters.append((cx, cy, cr, depth))
    return craters


def _apply_craters(x: np.ndarray, y: np.ndarray, craters) -> np.ndarray:
    dz = np.zeros_like(x, dtype=np.float64)
    for cx, cy, r, depth in craters:
        d = np.hypot(x - cx, y - cy) / r
        inside = d < 1.0
        rim = (d >= 0.85) & (d < 1.38)
        dz[inside] -= depth * (1.0 - d[inside] * d[inside]) ** 1.15
        dz[rim] += (depth * 0.28) * np.exp(-((d[rim] - 1.02) / 0.16) ** 2)
    return dz


def build_sculpted_glyph_mesh(char: str, geom, seed_base: int):
    """Build combined 3D sculpted stone mesh for one glyph (MultiPolygon/Polygon)."""
    polys = (
        list(geom.geoms)
        if isinstance(geom, MultiPolygon)
        else ([geom] if isinstance(geom, Polygon) else [g for g in geom.geoms if isinstance(g, Polygon)])
    )
    if not polys:
        return None

    all_pos = []
    all_norm = []
    all_uv = []
    all_col = []
    all_idx = []
    vert_offset = 0

    z_levels = np.array([-0.075, 0.0, 0.115, 0.245, 0.340], dtype=np.float64)
    n_rings = len(z_levels)

    for p_idx, poly in enumerate(polys):
        if poly.area < 1e-5:
            continue
        tri_res = triangulate_polygon_refined(poly, seg_step=0.056, max_edge=0.082)
        if tri_res is None:
            continue
        verts_2d, tris_2d, rings, poly_oriented = tri_res
        seed = seed_base + p_idx * 919

        # Signed distance to boundary for safe displacement scaling
        boundary_geom = poly_oriented.boundary
        dists = np.array([shapely.distance(Point(px, py), boundary_geom) for px, py in verts_2d], dtype=np.float64)

        # Compute smoothed outward normal for each ring vertex
        ring_outward: dict[int, tuple[float, float]] = {}
        ring_is_hole: dict[int, bool] = {}
        for r_ids, is_hole in rings:
            nr = len(r_ids)
            for k in range(nr):
                ip = r_ids[(k - 1) % nr]
                ic = r_ids[k]
                inext = r_ids[(k + 1) % nr]
                dx = verts_2d[inext][0] - verts_2d[ip][0]
                dy = verts_2d[inext][1] - verts_2d[ip][1]
                ln = math.hypot(dx, dy) or 1.0
                # Outward normal for CCW outer / CW hole is (dy, -dx)
                ox, oy = dy / ln, -dx / ln
                ring_outward[ic] = (ox, oy)
                ring_is_hole[ic] = is_hole

        # Estimate local safe stroke clearance per boundary vertex (ray-like small step probe)
        ring_safe_in: dict[int, float] = {}
        for ic, (ox, oy) in ring_outward.items():
            px, py = verts_2d[ic]
            # Check inward probe at 0.045 and 0.025
            if poly_oriented.contains(Point(px - ox * 0.045, py - oy * 0.045)):
                ring_safe_in[ic] = 0.024
            elif poly_oriented.contains(Point(px - ox * 0.024, py - oy * 0.024)):
                ring_safe_in[ic] = 0.013
            else:
                ring_safe_in[ic] = 0.006

        # Precompute deformed coordinates for each boundary ring vertex across z_levels
        craters = _pick_craters(verts_2d, dists, seed + 17)

        def eval_top_z(xv: np.ndarray, yv: np.ndarray, d_edge: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            zv = np.full_like(xv, z_levels[-1], dtype=np.float64)
            macro_slope = (fbm_3d(xv * 2.0, yv * 2.0, np.full_like(xv, 0.34), seed + 11, 2) - 0.5) * 0.068
            crags = (ridged_3d(xv * 4.6, yv * 4.6, np.full_like(xv, 0.9), seed + 29, 2) - 0.45) * 0.036
            edge_chip = (ridged_3d(xv * 5.8, yv * 5.8, np.full_like(xv, 2.3), seed + 61, 2) - 0.62) * 0.028
            edge_mask = np.clip(1.0 - d_edge / 0.060, 0.0, 1.0)
            crater_dz = _apply_craters(xv, yv, craters)
            dz = macro_slope + crags * (0.55 + 0.45 * (1.0 - edge_mask)) + edge_chip * edge_mask + crater_dz
            zv = np.clip(zv + dz, 0.265, 0.410)
            return zv, dz

        # Compute ring vertex 3D positions for each contour ring
        wall_pos_list = []
        wall_uv_list = []
        wall_col_list = []
        wall_idx_list = []
        wall_v_count = 0

        # Track top rim 3D positions so top cap matches wall top rim identically (watertight!)
        top_rim_xyz: dict[int, tuple[float, float, float]] = {}
        top_rim_ao: dict[int, float] = {}

        for r_ids, is_hole in rings:
            nr = len(r_ids)
            ring_x0 = np.array([verts_2d[ic][0] for ic in r_ids], dtype=np.float64)
            ring_y0 = np.array([verts_2d[ic][1] for ic in r_ids], dtype=np.float64)
            ring_ox = np.array([ring_outward[ic][0] for ic in r_ids], dtype=np.float64)
            ring_oy = np.array([ring_outward[ic][1] for ic in r_ids], dtype=np.float64)
            ring_safe = np.array([ring_safe_in[ic] for ic in r_ids], dtype=np.float64)

            # Cumulative perimeter arc length for continuous horizontal wall UVs
            cum_s = np.zeros(nr + 1, dtype=np.float64)
            for k in range(nr):
                kn = (k + 1) % nr
                cum_s[k + 1] = cum_s[k] + math.hypot(ring_x0[kn] - ring_x0[k], ring_y0[kn] - ring_y0[k])

            # Pre-evaluate top z on ring
            top_zv, top_dz = eval_top_z(ring_x0, ring_y0, np.zeros(nr, dtype=np.float64))

            ring_grid_ids = np.zeros((n_rings, nr + 1), dtype=np.int32)
            for rk, z_val in enumerate(z_levels):
                t_z = (z_val - z_levels[0]) / (z_levels[-1] - z_levels[0])
                # Taper outward at buried rock base, chamfer inward gently at top rock shoulder
                base_flare = max(0.0, (0.09 - z_val) / 0.165) * (0.042 if not is_hole else 0.014)
                top_chamfer = max(0.0, (z_val - 0.24) / 0.10) * 0.42
                z_arr = np.full(nr, z_val, dtype=np.float64)
                if rk == n_rings - 1:
                    z_arr = top_zv
                elif rk == n_rings - 2:
                    z_arr = np.minimum(top_zv - 0.025, z_val + (fbm_3d(ring_x0 * 7.0, ring_y0 * 7.0, z_arr * 5.0, seed + 71, 2) - 0.5) * 0.022)

                rock_disp = (
                    (fbm_3d(ring_x0 * 7.5, ring_y0 * 7.5, z_arr * 5.5, seed + 101, 3) - 0.48) * 1.15
                    + (ridged_3d(ring_x0 * 12.0, ring_y0 * 12.0, z_arr * 8.0, seed + 137, 2) - 0.5) * 0.65
                )
                # Clamp inward movement strictly by ring_safe; allow slightly bolder outward rocky jut
                in_limit = ring_safe * (0.95 if not is_hole else 0.70)
                out_limit = 0.028 if not is_hole else ring_safe * 0.65
                offset = np.where(rock_disp >= 0.0, rock_disp * out_limit, rock_disp * in_limit)
                offset = offset + base_flare - top_chamfer * ring_safe

                px = ring_x0 + ring_ox * offset
                py = ring_y0 + ring_oy * offset
                pz = z_arr

                # Ambient occlusion along vertical wall: dark contact at buried soil + darker inside holes
                soil_ao = np.clip(0.36 + (pz + 0.02) / 0.12 * 0.58, 0.34, 0.96)
                hole_mul = 0.80 if is_hole else 1.0
                crevice_ao = np.clip(0.88 + rock_disp * 0.18, 0.72, 1.04)
                ao = np.clip(soil_ao * hole_mul * crevice_ao, 0.30, 1.02)

                if rk == n_rings - 1:
                    for k, ic in enumerate(r_ids):
                        top_rim_xyz[ic] = (float(px[k]), float(py[k]), float(pz[k]))
                        top_rim_ao[ic] = float(ao[k])

                # Duplicate seam vertex k==nr with cum_s[nr] for wrap-free UV on closed loop
                for k in range(nr + 1):
                    ks = k % nr
                    wall_pos_list.append((float(px[ks]), float(py[ks]), float(pz[ks])))
                    wall_uv_list.append((float(cum_s[k] * 1.15), float((pz[ks] - z_levels[0]) * 1.35)))
                    c_val = float(ao[ks])
                    wall_col_list.append((c_val, c_val, c_val))
                    ring_grid_ids[rk, k] = wall_v_count
                    wall_v_count += 1

            for rk in range(n_rings - 1):
                for k in range(nr):
                    a = ring_grid_ids[rk, k]
                    b = ring_grid_ids[rk, k + 1]
                    c = ring_grid_ids[rk + 1, k + 1]
                    d = ring_grid_ids[rk + 1, k]
                    wall_idx_list.append((a, b, c))
                    wall_idx_list.append((a, c, d))

        wall_pos = np.array(wall_pos_list, dtype=np.float64)
        wall_uv = np.array(wall_uv_list, dtype=np.float64)
        wall_col = np.array(wall_col_list, dtype=np.float64)
        wall_idx = np.array(wall_idx_list, dtype=np.int32)
        wall_norm = _compute_vertex_normals(wall_pos, wall_idx)

        # Build Top Cap mesh (matching top_rim_xyz exactly on boundary!)
        vx = verts_2d[:, 0].copy()
        vy = verts_2d[:, 1].copy()
        # Subtle organic xy jitter strictly on interior vertices
        interior_mask = dists > 0.025
        jx = (fbm_3d(vx * 14.0, vy * 14.0, np.ones_like(vx) * 3.1, seed + 211, 2) - 0.5) * 0.012
        jy = (fbm_3d(vx * 14.0, vy * 14.0, np.ones_like(vx) * 5.7, seed + 223, 2) - 0.5) * 0.012
        jitter_scale = np.clip((dists - 0.020) / 0.030, 0.0, 1.0)
        vx[interior_mask] += jx[interior_mask] * jitter_scale[interior_mask]
        vy[interior_mask] += jy[interior_mask] * jitter_scale[interior_mask]

        vz, top_dz = eval_top_z(vx, vy, dists)
        top_ao = np.clip(0.96 + top_dz * 1.45, 0.84, 1.04)

        for ic, (rx, ry, rz) in top_rim_xyz.items():
            vx[ic] = rx
            vy[ic] = ry
            vz[ic] = rz
            top_ao[ic] = min(top_ao[ic], top_rim_ao[ic] + 0.05)

        top_pos = np.stack([vx, vy, vz], axis=-1)
        top_uv = np.stack([vx * 1.15, vy * 1.15], axis=-1)
        top_col = np.stack([top_ao, top_ao, top_ao], axis=-1)
        top_idx = tris_2d.copy()
        top_norm = _compute_vertex_normals(top_pos, top_idx)

        # Merge wall + top cap for this polygon
        all_pos.append(wall_pos)
        all_norm.append(wall_norm)
        all_uv.append(wall_uv)
        all_col.append(wall_col)
        all_idx.append(wall_idx + vert_offset)
        vert_offset += len(wall_pos)

        all_pos.append(top_pos)
        all_norm.append(top_norm)
        all_uv.append(top_uv)
        all_col.append(top_col)
        all_idx.append(top_idx + vert_offset)
        vert_offset += len(top_pos)

    if not all_pos:
        return None

    return (
        np.vstack(all_pos).astype(np.float32),
        np.vstack(all_norm).astype(np.float32),
        np.vstack(all_uv).astype(np.float32),
        np.vstack(all_col).astype(np.float32),
        np.vstack(all_idx).astype(np.uint32),
    )


def build_lunar_boulder_mesh(seed: int):
    """Build a sharp angular fractured lunar basalt rock/pebble for instanced scatter."""
    # Subdivided icosahedron (1 subdivision -> 42 verts, 80 crisp angular facets)
    t = (1.0 + math.sqrt(5.0)) / 2.0
    verts = [
        (-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0),
        (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
        (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1),
    ]
    verts = [(x / math.sqrt(x*x+y*y+z*z), y / math.sqrt(x*x+y*y+z*z), z / math.sqrt(x*x+y*y+z*z)) for x, y, z in verts]
    faces = [
        (0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),
        (1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
        (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),
        (4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1),
    ]
    mid_cache = {}
    def get_mid(a, b):
        k = (min(a, b), max(a, b))
        if k in mid_cache:
            return mid_cache[k]
        vx = 0.5 * (verts[a][0] + verts[b][0])
        vy = 0.5 * (verts[a][1] + verts[b][1])
        vz = 0.5 * (verts[a][2] + verts[b][2])
        ln = math.sqrt(vx*vx + vy*vy + vz*vz) or 1.0
        idx = len(verts)
        verts.append((vx / ln, vy / ln, vz / ln))
        mid_cache[k] = idx
        return idx
    new_faces = []
    for a, b, c in faces:
        ab = get_mid(a, b)
        bc = get_mid(b, c)
        ca = get_mid(c, a)
        new_faces.extend([(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)])
    faces = new_faces

    pos = np.array(verts, dtype=np.float64)
    idx = np.array(faces, dtype=np.int32)
    rng = np.random.default_rng(seed)

    # Slice with 6 random fracture planes so rocks have sharp broken basalt faces, not smooth eggs
    sx, sy, sz = rng.uniform(0.85, 1.38), rng.uniform(0.75, 1.25), rng.uniform(0.45, 0.78)
    for _ in range(6):
        pn = rng.normal(size=3)
        pn /= np.linalg.norm(pn) + 1e-9
        d_cut = rng.uniform(0.46, 0.72)
        proj = pos @ pn
        mask = proj > d_cut
        pos[mask] -= pn * (proj[mask] - d_cut)[:, None] * 0.85

    x, y, z = pos[:, 0], pos[:, 1], pos[:, 2]
    n2 = ridged_3d(x * 3.2, y * 3.2, z * 3.2, seed + 47, 2)
    rad = 0.82 + n2 * 0.28
    pos[:, 0] = x * rad * sx
    pos[:, 1] = y * rad * sy
    pos[:, 2] = z * rad * sz
    pos[:, 2] = np.where(pos[:, 2] < -0.18, pos[:, 2] * 0.45 - 0.10, pos[:, 2])
    pos[:, 2] += 0.14

    # Split triangles for crisp flat/chipped basalt facets
    flat_pos = pos[idx.reshape(-1)]
    flat_idx = np.arange(len(flat_pos), dtype=np.uint32).reshape(-1, 3)
    norm = _compute_vertex_normals(flat_pos, flat_idx)
    u = np.arctan2(flat_pos[:, 1], flat_pos[:, 0]) / (2.0 * math.pi) + 0.5
    v = (flat_pos[:, 2] + 0.5) * 0.9
    uv = np.stack([u * 1.4, v * 1.4], axis=-1)
    ao = np.clip(0.50 + (flat_pos[:, 2] + 0.12) * 0.95, 0.46, 1.02)
    col = np.stack([ao, ao, ao], axis=-1)
    return flat_pos.astype(np.float32), norm.astype(np.float32), uv.astype(np.float32), col.astype(np.float32), flat_idx.astype(np.uint32)


def write_glb(path: Path, pos: np.ndarray, norm: np.ndarray, uv: np.ndarray, col: np.ndarray, idx: np.ndarray):
    """Write a single-mesh binary glTF 2.0 (.glb) file."""
    use_u16 = len(pos) < 65535
    idx_arr = idx.astype(np.uint16 if use_u16 else np.uint32).reshape(-1)
    idx_component_type = 5123 if use_u16 else 5125

    b_idx = idx_arr.tobytes()
    b_pos = pos.astype(np.float32).tobytes()
    b_norm = norm.astype(np.float32).tobytes()
    b_uv = uv.astype(np.float32).tobytes()
    b_col = col.astype(np.float32).tobytes()

    def pad4(b: bytes) -> bytes:
        rem = len(b) % 4
        return b if rem == 0 else b + b"\x00" * (4 - rem)

    parts = []
    views = []
    offset = 0
    for chunk_bytes, target in [
        (b_idx, 34963),
        (b_pos, 34962),
        (b_norm, 34962),
        (b_uv, 34962),
        (b_col, 34962),
    ]:
        views.append({
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(chunk_bytes),
            "target": target,
        })
        padded = pad4(chunk_bytes)
        parts.append(padded)
        offset += len(padded)

    bin_blob = b"".join(parts)
    pos_min = [float(v) for v in pos.min(axis=0)]
    pos_max = [float(v) for v in pos.max(axis=0)]

    gltf = {
        "asset": {"version": "2.0", "generator": "MoonOfLove-3D-Stone-Sculptor"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{
            "primitives": [{
                "attributes": {
                    "POSITION": 1,
                    "NORMAL": 2,
                    "TEXCOORD_0": 3,
                    "COLOR_0": 4,
                },
                "indices": 0,
                "mode": 4,
            }]
        }],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": views,
        "accessors": [
            {
                "bufferView": 0,
                "componentType": idx_component_type,
                "count": int(idx_arr.size),
                "type": "SCALAR",
            },
            {
                "bufferView": 1,
                "componentType": 5126,
                "count": int(len(pos)),
                "type": "VEC3",
                "min": pos_min,
                "max": pos_max,
            },
            {
                "bufferView": 2,
                "componentType": 5126,
                "count": int(len(norm)),
                "type": "VEC3",
            },
            {
                "bufferView": 3,
                "componentType": 5126,
                "count": int(len(uv)),
                "type": "VEC2",
            },
            {
                "bufferView": 4,
                "componentType": 5126,
                "count": int(len(col)),
                "type": "VEC3",
            },
        ],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    json_chunk = struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
    bin_chunk = struct.pack("<II", len(bin_blob), 0x004E4942) + bin_blob

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + json_chunk + bin_chunk)


def _winding_number(px: float, py: float, contours: list[list[tuple[float, float]]]) -> int:
    w = 0
    for ring in contours:
        n = len(ring)
        for i in range(n):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % n]
            if y1 <= py:
                if y2 > py and (x2 - x1) * (py - y1) - (px - x1) * (y2 - y1) > 0:
                    w += 1
            else:
                if y2 <= py and (x2 - x1) * (py - y1) - (px - x1) * (y2 - y1) < 0:
                    w -= 1
    return w


def build_glyph_geometry_nonzero(contours: list[list[tuple[float, float]]], cap_h: float):
    """Resolve overlapping TrueType strokes accurately using the non-zero winding rule."""
    rings = [[(x / cap_h, y / cap_h) for (x, y) in c] for c in contours if len(c) >= 3]
    lines = [LineString(r + [r[0]]) for r in rings]
    noded = unary_union(lines)
    kept = []
    for f in polygonize(noded):
        if f.area < 1e-6:
            continue
        px, py = f.representative_point().coords[0]
        if _winding_number(px, py, rings) != 0:
            kept.append(f)
    return unary_union(kept).buffer(0)


def main():
    font = TTFont(str(FONT_PATH))
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    hmtx = font["hmtx"].metrics

    # Exact cap_height from Cyrillic 'Н'
    cap_pen = PolyCollectorPen(gs, step_len=20.0)
    gs[cmap[ord("Н")]].draw(cap_pen)
    ys = [p[1] for c in cap_pen.contours for p in c]
    cap_h = max(ys) - min(ys)

    src_manifest = json.loads(SRC_MANIFEST_PATH.read_text(encoding="utf-8"))
    chars = list(src_manifest["glyphs"].keys())

    manifest = {
        "version": 1,
        "font_family": "Exo2-Black Lunar Basalt 3D",
        "cap_height": 1.0,
        "space_advance": float(hmtx[cmap[ord(" ")]][0] / cap_h),
        "line_height": 1.24,
        "glyphs": {},
        "rocks": [],
    }

    total_tris = 0
    for ch in chars:
        cp = ord(ch)
        gname = cmap[cp]
        adv_x = float(hmtx[gname][0] / cap_h)

        pen = PolyCollectorPen(gs, step_len=cap_h * 0.055)
        gs[gname].draw(pen)

        geom = build_glyph_geometry_nonzero(pen.contours, cap_h)

        mesh = build_sculpted_glyph_mesh(ch, geom, seed_base=cp * 131 + 7)
        assert mesh is not None, f"Failed mesh for {ch}"
        pos, norm, uv, col, idx = mesh
        total_tris += len(idx)

        hex_id = f"U_{cp:04X}"
        rel_file = f"glyphs/{hex_id}.glb"
        write_glb(GLYPHS_OUT_DIR / f"{hex_id}.glb", pos, norm, uv, col, idx)

        minx, miny, maxx, maxy = geom.bounds
        manifest["glyphs"][ch] = {
            "char": ch,
            "codepoint": cp,
            "hex": hex_id,
            "file": rel_file,
            "advance_x": round(adv_x, 4),
            "bbox": [round(minx, 4), round(miny, 4), round(maxx, 4), round(maxy, 4)],
            "triangles": int(len(idx)),
        }

    for r_i in range(6):
        pos, norm, uv, col, idx = build_lunar_boulder_mesh(seed=9001 + r_i * 313)
        rel_rock = f"rocks/rock_{r_i}.glb"
        write_glb(ROCKS_OUT_DIR / f"rock_{r_i}.glb", pos, norm, uv, col, idx)
        manifest["rocks"].append(rel_rock)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Built {len(manifest['glyphs'])} 3D glyph GLBs + {len(manifest['rocks'])} rock GLBs ({total_tris} total glyph tris)")


if __name__ == "__main__":
    main()
