import argparse
import io
import json
import math
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib.tables._g_l_y_f import Glyph as GlyfGlyph
from fontTools.ttLib.tables._s_b_i_x import table__s_b_i_x
from fontTools.ttLib.tables.sbixGlyph import Glyph as SbixGlyph
from fontTools.ttLib.tables.sbixStrike import Strike as SbixStrike


CAP_HEIGHT = 256
SHADOW_DX_RATIO = -0.095  # Compact left throw (~24px) so shadows never collide with previous glyph
SHADOW_DY_RATIO = 0.095

# Characters with slight optical overshoot at top & bottom curves
ROUND_OVERSHOOT_CHARS = set("ЗОСЭЮCGOQS03689&")
# Characters whose disconnected parts must all be preserved
MULTI_COMPONENT_CHARS = set("ЁЙЫ!?:«»")
# Small punctuation that uses 3x3 erosion + single-largest-component filtering (except multi)
SMALL_PUNCT_CHARS = set("ЁЙ.,!?-:«»")
# Single-body glyphs that strictly keep only the single largest connected stone component
SINGLE_BODY_CHARS = set(".,-()")

# Exact 78 required glyphs + 2 bonus parentheses = 80 total
CYRILLIC_CHARS = list("АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ")
LATIN_CHARS = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
DIGIT_CHARS = list("0123456789")
SYMBOL_CHARS = list("&.,!?-:«»()")
ALL_CHARS = CYRILLIC_CHARS + LATIN_CHARS + DIGIT_CHARS + SYMBOL_CHARS

PILOT1_CHARS = list("АБВГДЕЖЗИКЛМНОП&")

SHEET_SPECS = [
    ("pilot_01.jpg", list("АБВГДЕЖЗИКЛМНОП&")),
    ("sheet_02.jpg", list("ЁЙРСТУФХЦЧШЩЪЫЬЭ")),
    ("sheet_03.jpg", list("ЮЯABCDEFGHIJKLMN")),
    ("sheet_04.jpg", list("OPQRSTUVWXYZ0123")),
    ("sheet_05.jpg", list("456789!?.,-:«»()")),
]


def _remove_small_components(mask_bool: np.ndarray, min_area: int = 80) -> np.ndarray:
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask_bool.astype(np.uint8), connectivity=8)
    clean = np.zeros_like(mask_bool, dtype=bool)
    for lbl in range(1, num_labels):
        if stats[lbl, cv2.CC_STAT_AREA] >= min_area:
            clean[labels == lbl] = True
    return clean


def _fill_tiny_holes(mask_bool: np.ndarray, max_hole_area: int = 65) -> np.ndarray:
    """Fill small rock pores without closing real letter counters (А, Б, В, Д, О, &)."""
    inv = (~mask_bool).astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    h, w = mask_bool.shape
    out = mask_bool.copy()
    for lbl in range(1, num_labels):
        x, y, cw, ch, area = stats[lbl]
        touches_border = (x == 0 or y == 0 or x + cw >= w or y + ch >= h)
        if not touches_border and area <= max_hole_area:
            out[labels == lbl] = True
    return out


def _get_enclosed_holes_mask(mask_bool: np.ndarray) -> np.ndarray:
    """Return boolean mask of enclosed counters/holes inside a glyph."""
    inv = (~mask_bool).astype(np.uint8)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    h, w = mask_bool.shape
    holes = np.zeros_like(mask_bool, dtype=bool)
    for lbl in range(1, num_labels):
        x, y, cw, ch, _ = stats[lbl]
        touches_border = (x == 0 or y == 0 or x + cw >= w or y + ch >= h)
        if not touches_border:
            holes[labels == lbl] = True
    return holes


def split_grid_cells(img_rgb: np.ndarray, chars: list[str], rows: int, cols: int) -> list[tuple[str, np.ndarray]]:
    """Split an evenly spaced grid sheet along white-space valleys."""
    gray = img_rgb.mean(axis=2)
    h, w = gray.shape

    row_ink = (gray < 245.0).sum(axis=1)
    hy = [0]
    for r in range(1, rows):
        c = int(round(h * r / float(rows)))
        lo, hi = max(0, c - 70), min(h, c + 70)
        win = row_ink[lo:hi]
        zeros = np.where(win == 0)[0]
        if len(zeros) > 0:
            hy.append(lo + int(round(zeros.mean())))
        else:
            hy.append(lo + int(np.argmin(win)))
    hy.append(h)

    cells = []
    idx = 0
    for r in range(rows):
        ry0, ry1 = hy[r], hy[r + 1]
        col_ink = (gray[ry0:ry1] < 245.0).sum(axis=0)
        vx = [0]
        for col in range(1, cols):
            c = int(round(w * col / float(cols)))
            lo, hi = max(0, c - 80), min(w, c + 80)
            win = col_ink[lo:hi]
            zeros = np.where(win == 0)[0]
            if len(zeros) > 0:
                vx.append(lo + int(round(zeros.mean())))
            else:
                vx.append(lo + int(np.argmin(win)))
        vx.append(w)

        for col in range(cols):
            if idx >= len(chars):
                break
            ch = chars[idx]
            idx += 1
            crop = img_rgb[ry0:ry1, vx[col]:vx[col + 1]].copy()
            cells.append((ch, crop))
    return cells


def _keep_primary_components(mask_bool: np.ndarray, char: str) -> np.ndarray:
    """Break thin shadow/pebble bridges and retain only genuine glyph body components."""
    is_small = char in SMALL_PUNCT_CHARS
    k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3) if is_small else (5, 5))
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    eroded = cv2.erode(mask_bool.astype(np.uint8), k_er, iterations=1) > 0
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(eroded.astype(np.uint8), connectivity=8)
    if num_labels <= 1:
        return mask_bool

    areas = [(lbl, int(stats[lbl, cv2.CC_STAT_AREA])) for lbl in range(1, num_labels)]
    main_lbl, max_area = max(areas, key=lambda x: x[1])
    main_y0 = int(stats[main_lbl, cv2.CC_STAT_TOP])

    core = np.zeros_like(mask_bool, dtype=bool)
    if char in SINGLE_BODY_CHARS:
        core[labels == main_lbl] = True
    elif char in ("Ё", "Й"):
        # Keep main body plus upper diacritic dots/brevis only (strips any stray foot pebbles)
        for lbl, area in areas:
            cy = float(centroids[lbl][1])
            if lbl == main_lbl or (area >= 220 and cy < main_y0 + 12):
                core[labels == lbl] = True
    elif char in MULTI_COMPONENT_CHARS:
        min_keep = 340
        for lbl, area in areas:
            if area >= min_keep:
                core[labels == lbl] = True
    else:
        min_keep = max(420, int(0.14 * max_area))
        for lbl, area in areas:
            if area >= min_keep:
                core[labels == lbl] = True

    dil_iters = 1 if is_small else 2
    grown = cv2.dilate(core.astype(np.uint8), k3, iterations=dil_iters) > 0
    return grown & mask_bool


def extract_stone_mask(cell_rgb: np.ndarray, char: str) -> np.ndarray:
    """
    Separate textured 3D basalt rock + tight dark 3D bevel walls from smooth cast shadows,
    stray raw pebbles/warts, and white-background anti-aliasing fringe.
    """
    arr = cell_rgb.astype(np.float32)
    gray = arr.mean(axis=2)
    gray_u8 = np.clip(gray, 0, 255).astype(np.uint8)

    is_small = char in SMALL_PUNCT_CHARS
    is_white = gray >= 234.0
    is_content = _remove_small_components(~is_white, min_area=90 if is_small else 220)

    med5 = cv2.medianBlur(gray_u8, 5).astype(np.float32)
    med7 = cv2.medianBlur(gray_u8, 7).astype(np.float32)
    rough = np.maximum(np.abs(gray - med5), np.abs(gray - med7) * 0.85)
    rd5 = cv2.boxFilter((rough > 2.2).astype(np.float32), -1, (5, 5))

    # Solid rock core seeds: capture textured stone including smooth sunlit facets up to gray < 208
    rock_seeds = (rough > 1.85) & (rd5 > 0.09) & (gray < 208.0) & is_content
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    rock_seeds = cv2.morphologyEx(rock_seeds.astype(np.uint8), cv2.MORPH_OPEN, k3) > 0
    seed_min = 300 if char in MULTI_COMPONENT_CHARS else (350 if is_small else 520)
    rock_seeds = _remove_small_components(rock_seeds, min_area=seed_min)

    # Close interior rock facets tightly (3x3) + hole-fill so 2px gaps to raw pebbles never bridge
    rock_body = cv2.morphologyEx(rock_seeds.astype(np.uint8), cv2.MORPH_CLOSE, k3) > 0
    rock_body = _fill_tiny_holes(rock_body, max_hole_area=240)
    rock_body = _keep_primary_components(rock_body, char)

    # Build clean sunlit/mid-tone rock core (gray >= 85) with erosion to break 1-3px pebble bridges
    lit_raw = rock_body & (gray >= 85.0)
    lit_eroded = cv2.erode(lit_raw.astype(np.uint8), k3 if is_small else k5, iterations=1) > 0
    num_l, lbl_l, st_l, _ = cv2.connectedComponentsWithStats(lit_eroded.astype(np.uint8), connectivity=8)
    lit_core = np.zeros_like(lit_raw, dtype=bool)
    lit_min = 160 if is_small else 260
    for lbl in range(1, num_l):
        if st_l[lbl, cv2.CC_STAT_AREA] >= lit_min:
            lit_core[lbl_l == lbl] = True
    if lit_core.any():
        lit_main = (cv2.dilate(lit_core.astype(np.uint8), k3 if is_small else k5, iterations=1) > 0) & lit_raw
    else:
        lit_main = rock_body

    # Dark 3D bevel walls extend at most ~4px from lit_main (excludes shadow warts & arch pebbles)
    bevel_reach = cv2.dilate(lit_main.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 0
    near_body_5 = cv2.dilate(rock_body.astype(np.uint8), k5) > 0
    dark_bevels = bevel_reach & near_body_5 & (gray < 60.0) & is_content

    # Crisp outer sunlit rock rim strictly within 1px of lit_main, excluding bright paper fringe (>= 202)
    near_lit_1 = cv2.dilate(lit_main.astype(np.uint8), k3) > 0
    lit_rims = near_lit_1 & (gray < 202.0) & is_content

    stone_raw = ((rock_body & bevel_reach) | dark_bevels | lit_rims) & is_content
    stone_clean = _fill_tiny_holes(stone_raw, max_hole_area=240)
    stone_clean = cv2.morphologyEx(stone_clean.astype(np.uint8), cv2.MORPH_OPEN, k3) > 0
    return _keep_primary_components(stone_clean, char)


def _measure_descender_baseline_y(stone_mask: np.ndarray, y0: int, y1: int) -> float:
    """For Ц, Щ, locate the bottom edge of the lower horizontal U-bar above the hanging tail."""
    ys_sub = stone_mask[y0:y1, :]
    row_widths = ys_sub.sum(axis=1).astype(np.float32)
    max_w = max(1.0, float(row_widths.max()))
    h = len(row_widths)
    start_row = int(h * 0.62)
    bar_rows = np.where(row_widths[start_row:] >= 0.48 * max_w)[0]
    if len(bar_rows) > 0:
        return float(y0 + start_row + int(bar_rows[-1]) + 1)
    return float(y1)


def _compute_target_scale(
    stone_mask: np.ndarray,
    char: str,
    cap_height: int,
    override_scale: float | None = None,
) -> tuple[float, float]:
    """Return (scale_factor, raw_baseline_y_in_crop) calibrated per glyph typography."""
    ys, xs = np.where(stone_mask)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    raw_h = y1 - y0
    raw_w = x1 - x0

    if override_scale is not None:
        scale = float(override_scale)
        mid_y = 0.5 * (y0 + y1)
        if char == ".":
            return scale, float(y1)
        if char == ",":
            return scale, y0 + 0.60 * float(raw_h)
        if char in ("-", ":", "«", "»"):
            return scale, mid_y + (0.45 * cap_height) / scale
        if char in ("(", ")"):
            return scale, mid_y + (0.48 * cap_height) / scale
        return scale, float(y1)

    if char in ("Ё", "Й"):
        # Scale strictly by main Е/И body (largest connected component) so cap_height matches Е/И
        num_labels, _, stats, _ = cv2.connectedComponentsWithStats(stone_mask.astype(np.uint8), connectivity=8)
        if num_labels > 1:
            main_lbl = max(range(1, num_labels), key=lambda l: int(stats[l, cv2.CC_STAT_AREA]))
            my0 = int(stats[main_lbl, cv2.CC_STAT_TOP])
            my1 = my0 + int(stats[main_lbl, cv2.CC_STAT_HEIGHT])
            scale = cap_height / max(16.0, float(my1 - my0))
            return scale, float(my1)

    if char == "Д":
        # Keep Д's top & stroke weight matched to cap_height while legs extend ~9.5% below baseline
        scale = (cap_height * 1.095) / max(16.0, float(raw_h))
        return scale, y0 + cap_height / scale

    if char in ("Ц", "Щ"):
        raw_base = _measure_descender_baseline_y(stone_mask, y0, y1)
        cap_span = max(16.0, raw_base - y0)
        return cap_height / cap_span, raw_base

    if char == "Q":
        # Measure main O-ring bottom from left 62% of width so diagonal tail hangs below baseline
        ring_slice = stone_mask[y0:y1, x0:x0 + max(4, int(round(0.62 * raw_w)))]
        rys, _ = np.where(ring_slice)
        ring_y1 = float(y0 + int(rys.max()) + 1) if len(rys) > 0 else float(y1)
        target_h = cap_height * 1.028
        overshoot = (target_h - cap_height) * 0.5
        scale = target_h / max(16.0, ring_y1 - y0)
        return scale, ring_y1 - overshoot / scale

    if char in ROUND_OVERSHOOT_CHARS:
        target_h = cap_height * 1.028
        overshoot = (target_h - cap_height) * 0.5
        scale = target_h / max(16.0, float(raw_h))
        return scale, y1 - overshoot / scale

    return cap_height / max(16.0, float(raw_h)), float(y1)


def _extrapolate_stone_rgb(lum_2d: np.ndarray, valid_mask: np.ndarray, steps: int = 8) -> np.ndarray:
    """
    Fill exterior pixels with nearest valid interior stone luminance BEFORE resize
    so white/black background never bleeds across the stone perimeter.
    """
    filled = lum_2d.copy()
    known = valid_mask.copy()
    k3 = np.ones((3, 3), dtype=np.uint8)
    for _ in range(steps):
        dil = cv2.dilate(filled, k3)
        dil_mask = cv2.dilate(known.astype(np.uint8), k3) > 0
        sum_val = cv2.boxFilter(np.where(known, filled, 0.0), -1, (3, 3), normalize=False)
        cnt_val = cv2.boxFilter(known.astype(np.float32), -1, (3, 3), normalize=False)
        avg_val = np.where(cnt_val > 0.5, sum_val / np.maximum(cnt_val, 1.0), dil)
        update = dil_mask & (~known)
        filled = np.where(update, avg_val, filled)
        known = dil_mask
    return filled


def _fbm_2d(h: int, w: int, cell_px: float, octaves: int, seed: int) -> np.ndarray:
    """Fast vectorized multi-octave value noise on NumPy + cubic upsampling."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    cur_cell = float(cell_px)
    for _ in range(octaves):
        gh = max(3, int(math.ceil(h / cur_cell)) + 2)
        gw = max(3, int(math.ceil(w / cur_cell)) + 2)
        grid = rng.uniform(0.0, 1.0, size=(gh, gw)).astype(np.float32)
        up = cv2.resize(grid, (w, h), interpolation=cv2.INTER_CUBIC).astype(np.float32)
        acc += up * amp
        norm += amp
        amp *= 0.52
        cur_cell = max(2.5, cur_cell * 0.5)
    return np.clip(acc / max(1e-6, norm), 0.0, 1.0)


def _voronoi_rock_fields(h: int, w: int, cell_px: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """
    Domain-warped Voronoi fracture field: returns (warped_fissures, cell_step_height).
    Domain warping turns straight polygon seams into organic jagged geological rock fractures.
    """
    rng = np.random.default_rng(seed)
    nx = max(3, int(math.ceil(w / cell_px)) + 2)
    ny = max(3, int(math.ceil(h / cell_px)) + 2)

    pts_x = (np.arange(nx, dtype=np.float32)[None, :] + rng.uniform(0.12, 0.88, size=(ny, nx)).astype(np.float32) - 0.5) * cell_px
    pts_y = (np.arange(ny, dtype=np.float32)[:, None] + rng.uniform(0.12, 0.88, size=(ny, nx)).astype(np.float32) - 0.5) * cell_px
    cell_vals = rng.uniform(0.0, 1.0, size=(ny, nx)).astype(np.float32)

    # Organic domain warp bends straight Voronoi borders into natural irregular fractures
    w_amp = max(2.5, cell_px * 0.22)
    wx = (_fbm_2d(h, w, max(6.0, cell_px * 0.35), 2, seed + 301) - 0.5) * 2.0 * w_amp
    wy = (_fbm_2d(h, w, max(6.0, cell_px * 0.35), 2, seed + 307) - 0.5) * 2.0 * w_amp

    yy0, xx0 = np.mgrid[0:h, 0:w].astype(np.float32)
    xx = xx0 + wx
    yy = yy0 + wy
    cy = np.clip((yy / cell_px + 0.5).astype(np.int32), 0, ny - 1)
    cx = np.clip((xx / cell_px + 0.5).astype(np.int32), 0, nx - 1)

    d1 = np.full((h, w), 1e9, dtype=np.float32)
    d2 = np.full((h, w), 1e9, dtype=np.float32)
    nearest_val = np.zeros((h, w), dtype=np.float32)

    for dy in (-1, 0, 1):
        iy = np.clip(cy + dy, 0, ny - 1)
        for dx in (-1, 0, 1):
            ix = np.clip(cx + dx, 0, nx - 1)
            px = pts_x[iy, ix]
            py = pts_y[iy, ix]
            dist2 = (xx - px) ** 2 + (yy - py) ** 2
            better1 = dist2 < d1
            better2 = (~better1) & (dist2 < d2)
            d2 = np.where(better1, d1, np.where(better2, dist2, d2))
            d1 = np.where(better1, dist2, d1)
            nearest_val = np.where(better1, cell_vals[iy, ix], nearest_val)

    edge_dist = (np.sqrt(d2) - np.sqrt(d1)) / max(1.0, cell_px * 0.55)
    fissure = np.clip(1.0 - edge_dist * 4.2, 0.0, 1.0)
    return fissure, nearest_val


def _sculpt_wild_rock_glyph(
    lum_base: np.ndarray,
    bool_base: np.ndarray,
    char: str,
    cap_height: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Transform cutout stone glyph preserving sharp photo-realistic chiseled basalt faces
    while adding slight non-uniform wild rock tilt/warp, bold angular corner chips,
    1-3 sharp structural fractures, crisp sunlit bevel ridges, and base lunar dust.
    """
    ch, cw = bool_base.shape
    is_small = char in SMALL_PUNCT_CHARS
    is_micro = char in (".", ",", "-", ":", "«", "»")
    rng = np.random.default_rng(seed + 701)

    dist_orig = cv2.distanceTransform(bool_base.astype(np.uint8), cv2.DIST_L2, 5).astype(np.float32)
    k_max = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    local_stroke_r = cv2.dilate(dist_orig, k_max)

    # 1. Subtle natural rock warp + slight irregular tilt (breaks robotic perfection without bubbly edges)
    warp_amp = 0.8 if is_micro else (1.8 if is_small else 3.2)
    n_wx = (_fbm_2d(ch, cw, 48.0, 2, seed + 11) - 0.5) * 2.0
    n_wy = (_fbm_2d(ch, cw, 48.0, 2, seed + 23) - 0.5) * 2.0

    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    if not is_small:
        tilt_rad = float(rng.uniform(-0.032, 0.032))
        ys_b, xs_b = np.where(bool_base)
        cx_b = float(xs_b.mean()) if len(xs_b) else cw * 0.5
        cy_b = float(ys_b.mean()) if len(ys_b) else ch * 0.5
        cos_t, sin_t = math.cos(tilt_rad), math.sin(tilt_rad)
        rx = cx_b + (xx - cx_b) * cos_t + (yy - cy_b) * sin_t
        ry = cy_b - (xx - cx_b) * sin_t + (yy - cy_b) * cos_t
    else:
        rx, ry = xx.copy(), yy.copy()

    safe_amp = warp_amp * np.clip(local_stroke_r / 11.0, 0.30, 1.10)
    map_x = np.clip(rx + n_wx * safe_amp, 0.0, cw - 1.0).astype(np.float32)
    map_y = np.clip(ry + n_wy * safe_amp, 0.0, ch - 1.0).astype(np.float32)

    warped_mask_f = cv2.remap(bool_base.astype(np.float32), map_x, map_y, interpolation=cv2.INTER_LINEAR, borderValue=0.0)
    warped_lum = cv2.remap(lum_base.astype(np.float32), map_x, map_y, interpolation=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    wild_bool = warped_mask_f >= 0.48

    # 2. Sparse sharp planar rock-cleave chips on corners & perimeter (straight diagonal facets, not sponge bumps!)
    if not is_micro:
        dist_w = cv2.distanceTransform(wild_bool.astype(np.uint8), cv2.DIST_L2, 5).astype(np.float32)
        ys_edge, xs_edge = np.where((dist_w > 0.5) & (dist_w <= 2.5) & (local_stroke_r >= 9.0))
        if len(xs_edge) > 15:
            n_chips = 2 if is_small else int(rng.integers(3, 7))
            for _ in range(n_chips):
                pick = int(rng.integers(0, len(xs_edge)))
                px, py = float(xs_edge[pick]), float(ys_edge[pick])
                ang = float(rng.uniform(0, 2.0 * math.pi))
                ca, sa = math.cos(ang), math.sin(ang)
                # Straight-ish quarry cleave plane biting 3..6px into corner/edge
                bite = float(rng.uniform(3.2, 6.2 if not is_small else 3.8))
                half_len = float(rng.uniform(9.0, 20.0))
                dxp = xx - px
                dyp = yy - py
                proj_along = np.abs(dxp * ca + dyp * sa)
                proj_perp = np.abs(-dxp * sa + dyp * ca)
                # Diagonal planar notch bounded cleanly within safe stroke depth
                notch = (proj_along < half_len) & (proj_perp < bite * (1.0 - proj_along / half_len))
                safe_notch = notch & (dist_w <= np.maximum(1.5, local_stroke_r * 0.36))
                wild_bool[safe_notch] = False

    wild_bool = _fill_tiny_holes(wild_bool, max_hole_area=65)
    min_comp = 24 if is_micro else (90 if is_small else 160)
    wild_bool = _remove_small_components(wild_bool, min_area=min_comp)
    if not wild_bool.any():
        wild_bool = warped_mask_f >= 0.45

    # 3. Sharp structural cliff relief + sparse organic quarry fractures (no regular polygon spiderwebs)
    dist_final = cv2.distanceTransform(wild_bool.astype(np.uint8), cv2.DIST_L2, 5).astype(np.float32)
    fiss_coarse, block_plane = _voronoi_rock_fields(ch, cw, 76.0 if not is_small else 38.0, seed + 67)
    crack_zone = _fbm_2d(ch, cw, 34.0, 2, seed + 83)
    # Keep only rare deep organic fracture seams (gated by FBM cluster mask)
    major_crack = np.clip((fiss_coarse - 0.76) * 4.0, 0.0, 1.0) * np.clip((crack_zone - 0.52) * 3.5, 0.0, 1.0)
    facet_shade = 1.0 + (block_plane - 0.5) * 0.14

    # Crisp directional bevel edge highlight (top-right) & dark cliff wall (bottom-left)
    gx_m = cv2.Sobel(dist_final, cv2.CV_32F, 1, 0, ksize=5)
    gy_m = cv2.Sobel(dist_final, cv2.CV_32F, 0, 1, ksize=5)
    gn_len = np.sqrt(gx_m * gx_m + gy_m * gy_m) + 1e-6
    gx_n = gx_m / gn_len
    gy_n = gy_m / gn_len

    # Sun direction pointing FROM bottom-left TOWARD top-right -> inward normal dot sun
    sun_dot_edge = gx_n * 0.72 + gy_n * (-0.68)
    edge_band = np.exp(-np.maximum(0.0, dist_final - 1.0) / 4.2) * (dist_final > 0.2)

    lit_rim = np.clip(sun_dot_edge, 0.0, 1.0) * edge_band * 36.0
    dark_cliff = np.clip(-sun_dot_edge, 0.0, 1.0) * edge_band * 48.0

    # Combine crisp photo rock directly with angular facet tilts, sharp sun/cliff edges & rare deep fissures
    rock_lum = warped_lum * facet_shade + lit_rim - dark_cliff
    rock_lum = rock_lum * (1.0 - major_crack * 0.58)

    # Extra carved crater darkening only subtly where needed, preserve high dynamic range
    rock_lum = np.where(wild_bool, rock_lum, 0.0)
    vals = rock_lum[wild_bool]
    if len(vals) > 16:
        p10, p50, p92 = np.percentile(vals, [10, 50, 92])
        # Stretch darks deeper & keep sunlit cleaved edges crisp and bright (~215..232)
        rock_lum = 22.0 + (rock_lum - p10) * (198.0 / max(40.0, p92 - p10))
    rock_lum = np.clip(rock_lum, 16.0, 234.0)

    # 4. Aged lunar regolith dust drifted unevenly at bottom 22% base + inside major cracks
    ys_w, _ = np.where(wild_bool)
    y0_w, y1_w = int(ys_w.min()), int(ys_w.max()) + 1
    rel_y = (yy - y0_w) / max(1.0, float(y1_w - y0_w))
    dust_drift = _fbm_2d(ch, cw, 18.0, 2, seed + 173)
    foot_dust = np.clip((rel_y - (0.72 + (dust_drift - 0.5) * 0.14)) / 0.28, 0.0, 1.0) * 0.24
    crack_dust = major_crack * 0.16 * dust_drift
    dust_grain = 118.0 + (_fbm_2d(ch, cw, 3.5, 2, seed + 191) - 0.5) * 32.0
    total_dust = np.clip(foot_dust + crack_dust, 0.0, 0.28)
    final_lum = rock_lum * (1.0 - total_dust) + dust_grain * total_dust

    return np.clip(final_lum, 16.0, 234.0).astype(np.float32), wild_bool


def _calibrate_stone_luminance(lum: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """
    Preserve full raw dynamic range of basalt stone with deep dark walls & bright ridges
    so _sculpt_wild_rock_glyph gets clean contrast input without crushing highlights.
    """
    vals = lum[mask]
    if len(vals) < 16:
        return lum
    p10, p50, p90, p98 = np.percentile(vals, [10, 50, 90, 98])
    src_pts = np.array([
        0.0,
        max(20.0, p10),
        max(80.0, p50),
        max(135.0, p90),
        max(165.0, p98),
        255.0,
    ], dtype=np.float32)
    dst_pts = np.array([18.0, 38.0, 148.0, 198.0, 216.0, 228.0], dtype=np.float32)
    for i in range(1, len(src_pts)):
        if src_pts[i] <= src_pts[i - 1]:
            src_pts[i] = src_pts[i - 1] + 1.0
    mapped = np.interp(lum.ravel(), src_pts, dst_pts).reshape(lum.shape).astype(np.float32)
    return np.clip(mapped, 18.0, 228.0)


def _render_smooth_shadow(bin_f: np.ndarray, cap_height: int) -> np.ndarray:
    """Render compact, band-free directional lunar vacuum shadow + strong contact AO."""
    ch, cw = bin_f.shape
    ao_tight = cv2.GaussianBlur(bin_f, (7, 7), 1.6)
    ao_mid = cv2.GaussianBlur(bin_f, (13, 13), 3.2)
    contact_ao = np.clip(np.maximum(ao_tight * 1.32, ao_mid * 0.96), 0.0, 0.88)

    shadow_accum = np.zeros((ch, cw), dtype=np.float32)
    num_steps = 48
    sx_max = SHADOW_DX_RATIO * cap_height
    sy_max = SHADOW_DY_RATIO * cap_height
    for s in range(1, num_steps + 1):
        t = s / float(num_steps)
        sx = t * sx_max
        sy = t * sy_max
        M = np.float32([[1.0, 0.0, sx], [0.0, 1.0, sy]])
        shifted = cv2.warpAffine(bin_f, M, (cw, ch), flags=cv2.INTER_LINEAR, borderValue=0.0)
        weight = 1.0 - 0.84 * (t ** 0.72)
        shadow_accum = np.maximum(shadow_accum, shifted * weight)

    penumbra_near = cv2.GaussianBlur(shadow_accum, (7, 7), 1.2)
    penumbra_far = cv2.GaussianBlur(shadow_accum, (13, 13), 2.8)
    smooth_shadow = 0.55 * penumbra_near + 0.45 * penumbra_far
    return np.clip(np.maximum(smooth_shadow * 0.82, contact_ao * 0.88), 0.0, 0.88)


def _render_contact_dust(
    canvas_bool: np.ndarray,
    body_y0: int,
    body_y1: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Render drifted lunar regolith apron & tiny jagged rock chips hugging the stone base
    so letters look embedded in lunar dust for decades without detached stray floating specks.
    """
    ch, cw = canvas_bool.shape
    holes_mask = _get_enclosed_holes_mask(canvas_bool)
    holes_padded = cv2.dilate(holes_mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0

    body_h = max(1, body_y1 - body_y0)
    lower_zone = np.zeros_like(canvas_bool, dtype=bool)
    lower_zone[max(0, int(body_y0 + 0.62 * body_h)):min(ch, body_y1 + 9), :] = True

    dist_out = cv2.distanceTransform((~canvas_bool).astype(np.uint8), cv2.DIST_L2, 5).astype(np.float32)
    drift_noise = _fbm_2d(ch, cw, 11.0, 2, seed + 211)
    dust_reach = 2.0 + drift_noise * 4.5
    apron = (dist_out > 0.0) & (dist_out <= dust_reach) & (~holes_padded) & lower_zone

    grit = _fbm_2d(ch, cw, 3.2, 2, seed + 223)
    dust_a = np.where(apron, np.clip(1.0 - dist_out / np.maximum(1.5, dust_reach), 0.0, 1.0) * (0.28 + 0.34 * grit), 0.0).astype(np.float32)
    dust_lum = 82.0 + grit * 56.0
    dust_rgb = np.repeat(dust_lum[:, :, None], 3, axis=2)

    # Add a few tiny crushed angular rock chips tucked right against lower foot contact (dist 1.5..4.5px)
    rng = np.random.default_rng(seed + 251)
    ys_f, xs_f = np.where((dist_out >= 1.5) & (dist_out <= 4.2) & (~holes_padded) & lower_zone)
    if len(xs_f) > 10:
        chip_pil = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        d_chip = ImageDraw.Draw(chip_pil)
        n_chips = min(14, max(4, len(xs_f) // 32))
        sel = rng.choice(len(xs_f), size=n_chips, replace=False)
        for idx in sel:
            px, py = int(xs_f[idx]), int(ys_f[idx])
            r = float(rng.uniform(1.6, 3.2))
            poly = []
            for k in range(5):
                a = 2.0 * math.pi * k / 5.0 + float(rng.uniform(-0.3, 0.3))
                rr = r * float(rng.uniform(0.65, 1.25))
                poly.append((px + rr * math.cos(a), py + rr * math.sin(a)))
            d_chip.polygon(poly, fill=(int(rng.integers(95, 145)),) * 3 + (215,))
        chip_arr = np.array(chip_pil, dtype=np.float32)
        chip_a = chip_arr[:, :, 3] / 255.0
        comb_a = np.clip(dust_a + chip_a * (1.0 - dust_a), 0.0, 1.0)
        safe_ca = np.maximum(comb_a[:, :, None], 1e-4)
        dust_rgb = (dust_rgb * dust_a[:, :, None] + chip_arr[:, :, :3] * (chip_a * (1.0 - dust_a))[:, :, None]) / safe_ca
        dust_a = comb_a

    return dust_rgb.astype(np.float32), (dust_a * (1.0 - canvas_bool.astype(np.float32))).astype(np.float32)


def build_clean_glyph(
    cell_rgb: np.ndarray,
    char: str,
    cap_height: int = CAP_HEIGHT,
    seed: int = 100,
    override_scale: float | None = None,
) -> dict:
    """
    Extract, defringe, monochrome-calibrate, scale to canonical cap_height,
    sculpt into rugged lunar rock monolith with craters/chips/dust, and cast grounded shadow.
    """
    stone_mask_raw = extract_stone_mask(cell_rgb, char)
    ys, xs = np.where(stone_mask_raw)
    if len(ys) == 0:
        raise ValueError(f"Empty stone mask for char {char!r}")

    y0_r, y1_r = int(ys.min()), int(ys.max()) + 1
    x0_r, x1_r = int(xs.min()), int(xs.max()) + 1

    scale, raw_baseline_y = _compute_target_scale(stone_mask_raw, char, cap_height, override_scale=override_scale)

    pad_raw = 6
    ch_r, cw_r = stone_mask_raw.shape
    cx0 = max(0, x0_r - pad_raw)
    cy0 = max(0, y0_r - pad_raw)
    cx1 = min(cw_r, x1_r + pad_raw)
    cy1 = min(ch_r, y1_r + pad_raw)

    crop_rgb = cell_rgb[cy0:cy1, cx0:cx1].astype(np.float32)
    crop_mask = stone_mask_raw[cy0:cy1, cx0:cx1]

    # Defringe perimeter cleanly before extrapolating & resizing
    gray_c = crop_rgb.mean(axis=2)
    fg_ramp = np.clip((224.0 - gray_c) / 42.0, 0.0, 1.0)
    safe_fg = np.maximum(fg_ramp, 0.14)[:, :, np.newaxis]
    defringed = np.clip((crop_rgb - 255.0 * (1.0 - safe_fg)) / safe_fg, 0.0, 255.0)
    lum = 0.299 * defringed[:, :, 0] + 0.587 * defringed[:, :, 1] + 0.114 * defringed[:, :, 2]
    lum = _calibrate_stone_luminance(lum, crop_mask)

    inner_valid = cv2.erode(crop_mask.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    if not inner_valid.any():
        inner_valid = crop_mask
    extrap_lum = _extrapolate_stone_rgb(lum, inner_valid, steps=8)

    tw = max(1, int(round((cx1 - cx0) * scale)))
    th = max(1, int(round((cy1 - cy0) * scale)))
    lum_scaled = cv2.resize(extrap_lum, (tw, th), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    lum_scaled = np.clip(lum_scaled, 18.0, 228.0)

    mask_scaled = cv2.resize(crop_mask.astype(np.float32), (tw, th), interpolation=cv2.INTER_LINEAR)
    stone_bool = mask_scaled >= 0.58

    pad_l = int(round(abs(SHADOW_DX_RATIO) * cap_height)) + 28
    pad_r = 22
    pad_t = 22
    pad_b = int(round(abs(SHADOW_DY_RATIO) * cap_height)) + 28

    cw = tw + pad_l + pad_r
    ch = th + pad_t + pad_b

    canvas_lum_init = np.zeros((ch, cw), dtype=np.float32)
    canvas_lum_init[pad_t:pad_t + th, pad_l:pad_l + tw] = lum_scaled

    canvas_bool_init = np.zeros((ch, cw), dtype=bool)
    canvas_bool_init[pad_t:pad_t + th, pad_l:pad_l + tw] = stone_bool

    # Apply rugged wild lunar rock warp, chipping, fractures, impact craters & weathered dust
    sculpted_lum, canvas_bool = _sculpt_wild_rock_glyph(canvas_lum_init, canvas_bool_init, char, cap_height, seed=seed)
    canvas_stone_rgb = np.repeat(sculpted_lum[:, :, None], 3, axis=2)

    stone_alpha = cv2.GaussianBlur(canvas_bool.astype(np.float32), (3, 3), 0.42)
    stone_alpha = np.clip(stone_alpha, 0.0, 1.0)

    ys_c, _ = np.where(canvas_bool)
    body_y0_c, body_y1_c = int(ys_c.min()), int(ys_c.max()) + 1

    bin_f = canvas_bool.astype(np.float32)
    shadow_alpha = _render_smooth_shadow(bin_f, cap_height) * (1.0 - stone_alpha)
    dust_rgb, dust_a = _render_contact_dust(canvas_bool, body_y0_c, body_y1_c, seed=seed)
    dust_a = dust_a * (1.0 - stone_alpha)

    total_alpha = np.clip(stone_alpha + shadow_alpha * (1.0 - dust_a) + dust_a, 0.0, 1.0)
    safe_tot = np.maximum(total_alpha[:, :, None], 1e-4)

    pure_stone_w = np.where(canvas_bool & (stone_alpha >= 0.06), stone_alpha, 0.0)
    prem_rgb = (
        canvas_stone_rgb * pure_stone_w[:, :, None] +
        dust_rgb * dust_a[:, :, None]
    )
    out_rgb = np.clip(prem_rgb / safe_tot, 0.0, 255.0)
    outer_feather = (total_alpha > 0.01) & (total_alpha < 0.86)
    out_rgb = np.where(outer_feather[:, :, None], np.minimum(out_rgb, 148.0), out_rgb)

    rgba = np.zeros((ch, cw, 4), dtype=np.uint8)
    rgba[:, :, :3] = np.where(total_alpha[:, :, None] > 0.01, out_rgb, 0).astype(np.uint8)
    rgba[:, :, 3] = np.clip(total_alpha * 255.0, 0, 255).astype(np.uint8)

    pil_rgba = Image.fromarray(rgba, mode="RGBA")
    bbox = pil_rgba.getbbox()
    if bbox is None:
        raise ValueError(f"Empty output RGBA for char {char!r}")
    bx0, by0, bx1, by1 = bbox
    margin = 8
    tx0 = max(0, bx0 - margin)
    ty0 = max(0, by0 - margin)
    tx1 = min(cw, bx1 + margin)
    ty1 = min(ch, by1 + margin)
    trimmed = pil_rgba.crop((tx0, ty0, tx1, ty1))

    body_crop = canvas_bool[ty0:ty1, tx0:tx1]
    by_s, bx_s = np.where(body_crop)
    body_x0, body_y0 = int(bx_s.min()), int(by_s.min())
    body_x1, body_y1 = int(bx_s.max()) + 1, int(by_s.max()) + 1
    body_w = body_x1 - body_x0

    baseline_in_canvas = pad_t + (raw_baseline_y - cy0) * scale
    baseline_y = round(float(baseline_in_canvas - ty0), 2)

    bearing_x = float(body_x0)
    if char in ("А", "Л", "Д", "О", "С", "З", "Т", "Г", "A", "C", "G", "O", "Q", "S", "T", "V", "W", "X", "Y"):
        bearing_x = round(float(body_x0 + 2), 2)

    tracking_pad = round(0.11 * cap_height, 2)
    if char in (".", ",", ":", "!"):
        tracking_pad = round(0.085 * cap_height, 2)
    elif char in ("«", "»", "(", ")"):
        tracking_pad = round(0.075 * cap_height, 2)

    advance_x = round(float(body_w) + tracking_pad, 2)
    if char in ("Т", "У", "А", "Д", "T", "V", "W", "Y", "A", "Г"):
        advance_x = round(advance_x - 3.0, 2)

    return {
        "image": trimmed,
        "width": trimmed.width,
        "height": trimmed.height,
        "body_bbox": [body_x0, body_y0, body_x1, body_y1],
        "bearing_x": bearing_x,
        "baseline_y": baseline_y,
        "advance_x": advance_x,
        "scale": scale,
    }


def harmonize_like_app_js(canvas_rgba: Image.Image, mineral_rgb=(132, 132, 134)) -> Image.Image:
    """Apply high-contrast lunar mineral harmonization preserving deep basalt cliffs & ridges."""
    arr = np.array(canvas_rgba, dtype=np.float32)
    a = arr[:, :, 3]
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    mr, mg, mb = mineral_rgb
    m_lum = max(24.0, (mr + mg + mb) / 3.0)
    cr, cg, cb = mr / m_lum, mg / m_lum, mb / m_lum
    albedo_boost = min(0.98, max(0.70, 0.50 + (m_lum / 255.0) * 0.66))
    dust_blend = 0.08

    is_shadow = (a >= 2) & (lum <= 14.0)
    is_stone = (a >= 2) & (lum > 14.0)

    out = arr.copy()
    out[is_shadow, :3] = 0.0
    rock_factor = np.clip((lum - 14.0) / 14.0, 0.0, 1.0)
    # S-contrast boost keeps chiseled cliff walls dark while sunlit ridges stand out crisply
    lum_contrast = np.clip(110.0 + (lum - 110.0) * 1.18, 12.0, 240.0)
    for idx, (mc, cc) in enumerate([(mr, cr), (mg, cg), (mb, cb)]):
        tinted = lum_contrast * albedo_boost * cc * (1.0 - dust_blend) + mc * dust_blend * (lum_contrast / 175.0)
        out[:, :, idx] = np.where(is_stone, np.clip(np.round(tinted * rock_factor), 0, 244), out[:, :, idx])
    return Image.fromarray(out.astype(np.uint8), mode="RGBA")


def render_word_line(
    text: str,
    glyph_images: dict[str, Image.Image],
    manifest: dict,
    target_cap_px: float,
) -> tuple[Image.Image, list[tuple[float, float, float, float]]]:
    """Layout text onto transparent RGBA strip with natural rock scatter & two-pass shadow separation."""
    cap_h = float(manifest["cap_height"])
    scale = target_cap_px / cap_h
    space_adv = float(manifest["space_advance"]) * scale
    glyphs_meta = manifest["glyphs"]

    pen_x = 0.0
    placements = []
    seed_hash = sum((i + 1) * ord(c) for i, c in enumerate(text)) & 0xFFFF
    rng = np.random.default_rng(seed_hash + 911)
    for ch in text:
        if ch == " ":
            pen_x += space_adv
            continue
        meta = glyphs_meta.get(ch)
        if not meta:
            pen_x += space_adv
            continue
        dx = pen_x - meta["bearing_x"] * scale
        is_small = ch in SMALL_PUNCT_CHARS
        jit_y = float(rng.uniform(-0.028, 0.028) * target_cap_px) if not is_small else float(rng.uniform(-0.012, 0.012) * target_cap_px)
        rot_deg = float(rng.uniform(-2.0, 2.0)) if not is_small else 0.0
        placements.append((ch, dx, meta, jit_y, rot_deg))
        pen_x += meta["advance_x"] * scale

    pad_x = int(round(target_cap_px * 0.5))
    strip_w = max(64, int(math.ceil(pen_x)) + pad_x * 2)
    strip_h = int(round(target_cap_px * 2.2))
    baseline_y = round(target_cap_px * 1.40)

    shadow_layer = Image.new("RGBA", (strip_w, strip_h), (0, 0, 0, 0))
    rock_layer = Image.new("RGBA", (strip_w, strip_h), (0, 0, 0, 0))
    boxes = []
    for ch, dx, meta, jit_y, rot_deg in placements:
        im = glyph_images[ch]
        dw = max(1, int(round(im.width * scale)))
        dh = max(1, int(round(im.height * scale)))
        resized = im.resize((dw, dh), Image.LANCZOS)
        if abs(rot_deg) > 0.1:
            resized = resized.rotate(rot_deg, resample=Image.BICUBIC, expand=False)
        arr = np.array(resized, dtype=np.uint8)
        lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        sh_arr = np.zeros_like(arr)
        sh_mask = (arr[:, :, 3] > 0) & (lum <= 14.0)
        sh_arr[sh_mask, 3] = arr[sh_mask, 3]
        rk_arr = np.where((~sh_mask)[:, :, None], arr, 0).astype(np.uint8)

        px = int(round(pad_x + dx))
        py = int(round(baseline_y - meta["baseline_y"] * scale + jit_y))
        shadow_layer.alpha_composite(Image.fromarray(sh_arr, mode="RGBA"), (px, py))
        rock_layer.alpha_composite(Image.fromarray(rk_arr, mode="RGBA"), (px, py))
        bx0, by0, bx1, by1 = meta["body_bbox"]
        boxes.append((px + bx0 * scale, py + by0 * scale, px + bx1 * scale, py + by1 * scale))

    strip = shadow_layer
    strip.alpha_composite(rock_layer, (0, 0))
    return strip, boxes


def _crop_lunar_1to1(moon_tex_path: str, width: int, height: int) -> Image.Image:
    """Take a seamless native 1:1 crop from 4K lunar texture (or mirror-tile if narrower)."""
    moon_im = Image.open(moon_tex_path).convert("RGB")
    mw, mh = moon_im.size
    if mw >= width and mh >= height:
        ox = (mw - width) // 2
        oy = max(0, min(mh - height, int(round(mh * 0.18))))
        crop = moon_im.crop((ox, oy, ox + width, oy + height))
        arr = np.array(crop, dtype=np.float32) * 0.92
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")

    m_arr = np.array(moon_im, dtype=np.uint8)
    m_flip_x = np.fliplr(m_arr)
    row_pair = np.concatenate([m_arr, m_flip_x], axis=1)
    row_pair_flip = np.flipud(row_pair)
    tile_2x2 = np.concatenate([row_pair, row_pair_flip], axis=0)
    reps_y = max(1, math.ceil(height / tile_2x2.shape[0]))
    reps_x = max(1, math.ceil(width / tile_2x2.shape[1]))
    tiled = np.tile(tile_2x2, (reps_y, reps_x, 1))[:height, :width, :]
    arr = np.clip(tiled.astype(np.float32) * 0.90, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def build_pilot1_proof(
    glyph_images: dict[str, Image.Image],
    manifest: dict,
    moon_tex_path: str,
    out_path: str,
) -> None:
    """Create proof_pilot1.png showing checkerboard cuts + 1:1 lunar surface word rendering."""
    W, H = 1800, 1520
    canvas = Image.new("RGB", (W, H), (22, 24, 28))

    top_h = 680
    tile = 16
    ys, xs = np.mgrid[0:top_h, 0:W]
    chk = (((xs // tile) + (ys // tile)) % 2) * 32 + 178
    chk_rgb = np.stack([chk, chk, chk], axis=-1).astype(np.uint8)
    canvas.paste(Image.fromarray(chk_rgb, mode="RGB"), (0, 0))

    draw = ImageDraw.Draw(canvas)
    try:
        ui_font = ImageFont.truetype(r"c:\Projects\MyProject\moon_love_prototype\fonts\Jura-Medium.ttf", 18)
    except Exception:
        ui_font = ImageFont.load_default()

    draw.text((24, 14), "PILOT 1 EXTRACTED RGBA GLYPHS (Checkerboard halo/shadow audit, cap_height=256)", fill=(20, 20, 20), font=ui_font)

    cols = 8
    cell_w = W // cols
    cell_h = 300
    for idx, ch in enumerate(PILOT1_CHARS):
        r, c = divmod(idx, cols)
        cx = c * cell_w + cell_w // 2
        base_y = 65 + r * cell_h + 215
        meta = manifest["glyphs"][ch]
        im = glyph_images[ch]
        sc = 0.68
        dw, dh = int(round(im.width * sc)), int(round(im.height * sc))
        resized = im.resize((dw, dh), Image.LANCZOS)
        gx = int(round(cx - (meta["body_bbox"][0] + meta["body_bbox"][2]) * 0.5 * sc))
        gy = int(round(base_y - meta["baseline_y"] * sc))
        canvas.paste(resized, (gx, gy), resized)
        draw.line([(c * cell_w + 18, base_y), ((c + 1) * cell_w - 18, base_y)], fill=(40, 135, 220), width=1)
        draw.text((c * cell_w + 16, 65 + r * cell_h + 252), f"{ch} ({meta['hex']})", fill=(20, 20, 20), font=ui_font)

    lunar_bg = _crop_lunar_1to1(moon_tex_path, W, H - top_h)
    mean_lum = int(round(np.array(lunar_bg).mean()))
    canvas.paste(lunar_bg, (0, top_h))
    draw.text((24, top_h + 18), f"LUNAR SURFACE INTEGRATION TEST 1:1 ({os.path.basename(moon_tex_path)}, avg_lum={mean_lum})", fill=(235, 235, 235), font=ui_font)

    phrases = [
        ("АБВГДЕЖЗИКЛМНОП &", 74.0, top_h + 70),
        ("МАМА & ПАПА", 98.0, top_h + 220),
        ("ПОБЕДА   ЛЕГЕНДА", 92.0, top_h + 400),
        ("ЗВЕЗДА   АЛМАЗ   ВОЛНА", 86.0, top_h + 580),
    ]
    for phrase, cap_px, py in phrases:
        strip, _ = render_word_line(phrase, glyph_images, manifest, target_cap_px=cap_px)
        harmonized = harmonize_like_app_js(strip, mineral_rgb=(mean_lum, mean_lum, mean_lum))
        ox = max(20, (W - harmonized.width) // 2)
        canvas.paste(harmonized, (ox, py), harmonized)

    canvas.save(out_path)


def build_full_proof(
    glyph_images: dict[str, Image.Image],
    manifest: dict,
    moon_tex_path: str,
    out_path: str,
) -> None:
    """Create stone_alphabet/proof_alphabet.png covering all 80 glyphs + lunar proof phrases."""
    W = 2400
    cols = 16
    rows = math.ceil(len(ALL_CHARS) / cols)  # 5 rows x 16 cols = 80 glyphs
    cell_w = W // cols
    cell_h = 225
    header_h = 56
    top_h = header_h + rows * cell_h + 24

    phrases = [
        ("Я ТЕБЯ ЛЮБЛЮ", 108.0),
        ("АЛЕКСЕЙ & МАРИЯ", 104.0),
        ("ЖУЖЖАНИЕ ЩУКИ", 100.0),
        ("I LOVE YOU 2026!", 100.0),
        ("«ЛУНА-1»: ЁЖ, ЦИРК, ЯЩЕРИЦА?", 82.0),
        ("0123456789 .,-:!?«»() HQ", 80.0),
    ]
    bottom_h = 1040
    H = top_h + bottom_h

    canvas = Image.new("RGB", (W, H), (20, 22, 26))
    tile = 16
    ys, xs = np.mgrid[0:top_h, 0:W]
    chk = (((xs // tile) + (ys // tile)) % 2) * 30 + 180
    chk_rgb = np.stack([chk, chk, chk], axis=-1).astype(np.uint8)
    canvas.paste(Image.fromarray(chk_rgb, mode="RGB"), (0, 0))

    draw = ImageDraw.Draw(canvas)
    try:
        ui_font = ImageFont.truetype(r"c:\Projects\MyProject\moon_love_prototype\fonts\Jura-Medium.ttf", 19)
    except Exception:
        ui_font = ImageFont.load_default()

    draw.text(
        (24, 16),
        f"REGOLITH MOON LOVE — ALL {len(ALL_CHARS)} EXTRACTED RGBA GLYPHS (cap_height=256, baseline aligned)",
        fill=(18, 18, 18),
        font=ui_font,
    )

    sc = 0.50
    for idx, ch in enumerate(ALL_CHARS):
        r, c = divmod(idx, cols)
        cx = c * cell_w + cell_w // 2
        base_y = header_h + r * cell_h + 158
        meta = manifest["glyphs"][ch]
        im = glyph_images[ch]
        dw, dh = max(1, int(round(im.width * sc))), max(1, int(round(im.height * sc)))
        resized = im.resize((dw, dh), Image.LANCZOS)
        gx = int(round(cx - (meta["body_bbox"][0] + meta["body_bbox"][2]) * 0.5 * sc))
        gy = int(round(base_y - meta["baseline_y"] * sc))
        canvas.paste(resized, (gx, gy), resized)
        draw.line([(c * cell_w + 14, base_y), ((c + 1) * cell_w - 14, base_y)], fill=(38, 132, 220), width=1)
        draw.text((c * cell_w + 14, header_h + r * cell_h + 188), f"{ch} ({meta['hex']})", fill=(18, 18, 18), font=ui_font)

    lunar_bg = _crop_lunar_1to1(moon_tex_path, W, bottom_h)
    bg_arr = np.array(lunar_bg, dtype=np.float32)
    mr, mg, mb = [int(round(v)) for v in bg_arr.mean(axis=(0, 1))]
    mean_lum = int(round(bg_arr.mean()))
    canvas.paste(lunar_bg, (0, top_h))
    draw.text(
        (24, top_h + 18),
        f"LUNAR SURFACE PROOF 1:1 ({os.path.basename(moon_tex_path)}, avg_rgb=({mr},{mg},{mb}), harmonized)",
        fill=(238, 238, 238),
        font=ui_font,
    )

    cur_y = top_h + 48
    for phrase, cap_px in phrases:
        strip, _ = render_word_line(phrase, glyph_images, manifest, target_cap_px=cap_px)
        if strip.width > W - 80:
            shrink = (W - 80) / float(strip.width)
            strip = strip.resize((W - 80, max(1, int(round(strip.height * shrink)))), Image.LANCZOS)
        harmonized = harmonize_like_app_js(strip, mineral_rgb=(mr, mg, mb))
        ox = max(20, (W - harmonized.width) // 2)
        canvas.paste(harmonized, (ox, cur_y), harmonized)
        cur_y += int(round(cap_px * 1.54))

    canvas.save(out_path)


def build_sbix_ttf(
    glyph_images: dict[str, Image.Image],
    manifest: dict,
    out_ttf_path: str,
) -> None:
    """
    Pack all 80 color RGBA glyphs into fonts/RegolithMoonLove.ttf using OpenType 'sbix'
    table, mapping both uppercase/digits/punctuation and lowercase а-я, ё, a-z.
    """
    os.makedirs(os.path.dirname(out_ttf_path), exist_ok=True)
    upm = 1024
    cap_h_px = float(manifest["cap_height"])  # 256
    units_per_px = 3.0  # 256 px * 3.0 = 768 units cap height inside 1024 UPM
    cap_units = int(round(cap_h_px * units_per_px))
    ascent = 960
    descent = -256
    line_gap = 32

    glyph_order = [".notdef", "space"]
    cmap = {
        0x0020: "space",
        0x00A0: "space",
    }
    char_to_gname = {}
    for ch in ALL_CHARS:
        code = ord(ch)
        gname = f"U_{code:04X}"
        glyph_order.append(gname)
        char_to_gname[ch] = gname
        cmap[code] = gname
        lower = ch.lower()
        if lower != ch:
            cmap[ord(lower)] = gname

    fb = FontBuilder(upm, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(cmap)

    glyf_dict = {".notdef": GlyfGlyph(), "space": GlyfGlyph()}
    hmtx_dict = {
        ".notdef": (512, 0),
        "space": (int(round(manifest["space_advance"] * units_per_px)), 0),
    }

    strike = SbixStrike()
    strike.ppem = int(round(upm / units_per_px))  # 341 ppem -> 1.0x native 256px cap_height
    strike.resolution = 72

    for ch in ALL_CHARS:
        meta = manifest["glyphs"][ch]
        gname = char_to_gname[ch]
        adv_u = max(1, int(round(meta["advance_x"] * units_per_px)))
        lsb_u = int(round((meta["body_bbox"][0] - meta["bearing_x"]) * units_per_px))
        hmtx_dict[gname] = (adv_u, lsb_u)
        glyf_dict[gname] = GlyfGlyph()

        buf = io.BytesIO()
        glyph_images[ch].save(buf, format="PNG", optimize=True)
        png_bytes = buf.getvalue()

        origin_x = int(round(-meta["bearing_x"]))
        origin_y = int(round(-(meta["height"] - meta["baseline_y"])))
        strike.glyphs[gname] = SbixGlyph(
            glyphName=gname,
            graphicType="png ",
            originOffsetX=origin_x,
            originOffsetY=origin_y,
            imageData=png_bytes,
        )

    fb.setupGlyf(glyf_dict)
    fb.setupHorizontalMetrics(hmtx_dict)
    fb.setupHorizontalHeader(ascent=ascent, descent=descent, lineGap=line_gap)
    fb.setupNameTable({
        "familyName": "Regolith Moon Love",
        "styleName": "Regular",
        "uniqueFontIdentifier": "RegolithMoonLove-1.0",
        "fullName": "Regolith Moon Love Regular",
        "psName": "RegolithMoonLove-Regular",
        "version": "Version 1.0",
    })
    fb.setupOS2(
        sTypoAscender=ascent,
        sTypoDescender=descent,
        sTypoLineGap=line_gap,
        usWinAscent=ascent + 64,
        usWinDescent=abs(descent) + 64,
        sCapHeight=cap_units,
        sxHeight=int(round(cap_units * 0.72)),
    )
    fb.setupPost()

    sbix_table = table__s_b_i_x("sbix")
    sbix_table.version = 1
    sbix_table.flags = 1
    sbix_table.strikes = {strike.ppem: strike}
    fb.font["sbix"] = sbix_table

    fb.font.save(out_ttf_path)


def run_pilot1(base_dir: str) -> None:
    raw_path = os.path.join(base_dir, "stone_font_raw", "pilot_01.jpg")
    out_dir = os.path.join(base_dir, "stone_alphabet")
    glyphs_dir = os.path.join(out_dir, "glyphs")
    os.makedirs(glyphs_dir, exist_ok=True)

    raw_rgb = np.array(Image.open(raw_path).convert("RGB"))
    cells = split_grid_cells(raw_rgb, PILOT1_CHARS, rows=4, cols=4)

    manifest = {
        "version": 1,
        "font_family": "Regolith Moon Love",
        "ttf_file": "fonts/RegolithMoonLove.ttf",
        "cap_height": CAP_HEIGHT,
        "space_advance": 108,
        "default_tracking": 0,
        "line_height_ratio": 1.22,
        "glyphs": {},
    }

    glyph_images = {}
    for idx, (ch, cell_rgb) in enumerate(cells):
        code = ord(ch)
        hex_code = f"U_{code:04X}"
        res = build_clean_glyph(cell_rgb, ch, cap_height=CAP_HEIGHT, seed=1000 + idx * 37)
        rel_file = f"glyphs/{hex_code}.png"
        res["image"].save(os.path.join(out_dir, rel_file))
        glyph_images[ch] = res["image"]
        manifest["glyphs"][ch] = {
            "char": ch,
            "codepoint": code,
            "hex": hex_code,
            "file": rel_file,
            "width": res["width"],
            "height": res["height"],
            "body_bbox": res["body_bbox"],
            "bearing_x": res["bearing_x"],
            "baseline_y": res["baseline_y"],
            "advance_x": res["advance_x"],
        }

    manifest_path = os.path.join(out_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    moon_tex = os.path.join(base_dir, "textures", "lunar_micro_detail.jpg")
    if not os.path.exists(moon_tex):
        moon_tex = os.path.join(base_dir, "textures", "moon_mineral_4k.jpg")
    proof_path = os.path.join(out_dir, "proof_pilot1.png")
    build_pilot1_proof(glyph_images, manifest, moon_tex, proof_path)
    print(f"Pilot 1 complete: {len(glyph_images)} glyphs -> {out_dir}")


def run_all(base_dir: str) -> None:
    out_dir = os.path.join(base_dir, "stone_alphabet")
    glyphs_dir = os.path.join(out_dir, "glyphs")
    os.makedirs(glyphs_dir, exist_ok=True)

    manifest = {
        "version": 1,
        "font_family": "Regolith Moon Love",
        "ttf_file": "fonts/RegolithMoonLove.ttf",
        "cap_height": CAP_HEIGHT,
        "space_advance": 108,
        "default_tracking": 0,
        "line_height_ratio": 1.22,
        "glyphs": {},
    }

    glyph_images = {}
    raw_idx = 0

    for fname, sheet_chars in SHEET_SPECS:
        raw_path = os.path.join(base_dir, "stone_font_raw", fname)
        raw_rgb = np.array(Image.open(raw_path).convert("RGB"))
        cells = split_grid_cells(raw_rgb, sheet_chars, rows=4, cols=4)

        if fname == "sheet_05.jpg":
            # Measure unified digit scale from 4..9 so small punctuation (.,-:«») matches digit stroke scale
            digit_scales = []
            sheet5_results = {}
            for idx, (ch, cell_rgb) in enumerate(cells):
                if ch in "456789!?":
                    res = build_clean_glyph(cell_rgb, ch, cap_height=CAP_HEIGHT, seed=5000 + idx * 37)
                    sheet5_results[ch] = res
                    if ch in "456789":
                        s_norm = res["scale"] / (1.028 if ch in ROUND_OVERSHOOT_CHARS else 1.0)
                        digit_scales.append(s_norm)
            unified_digit_scale = float(np.median(digit_scales))
            for idx, (ch, cell_rgb) in enumerate(cells):
                if ch not in sheet5_results:
                    sheet5_results[ch] = build_clean_glyph(
                        cell_rgb,
                        ch,
                        cap_height=CAP_HEIGHT,
                        seed=5000 + idx * 37,
                        override_scale=unified_digit_scale,
                    )
            ordered_results = [(ch, sheet5_results[ch]) for ch, _ in cells]
        else:
            ordered_results = []
            for ch, cell_rgb in cells:
                res = build_clean_glyph(cell_rgb, ch, cap_height=CAP_HEIGHT, seed=1000 + raw_idx * 37)
                ordered_results.append((ch, res))
                raw_idx += 1

        for ch, res in ordered_results:
            code = ord(ch)
            hex_code = f"U_{code:04X}"
            rel_file = f"glyphs/{hex_code}.png"
            res["image"].save(os.path.join(out_dir, rel_file))
            glyph_images[ch] = res["image"]
            manifest["glyphs"][ch] = {
                "char": ch,
                "codepoint": code,
                "hex": hex_code,
                "file": rel_file,
                "width": res["width"],
                "height": res["height"],
                "body_bbox": res["body_bbox"],
                "bearing_x": res["bearing_x"],
                "baseline_y": res["baseline_y"],
                "advance_x": res["advance_x"],
            }

    # Re-order manifest glyphs canonically according to ALL_CHARS
    ordered_glyphs = {ch: manifest["glyphs"][ch] for ch in ALL_CHARS}
    manifest["glyphs"] = ordered_glyphs

    manifest_path = os.path.join(out_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    moon_tex = os.path.join(base_dir, "textures", "moon_mineral_4k.jpg")
    if not os.path.exists(moon_tex):
        moon_tex = os.path.join(base_dir, "textures", "lunar_micro_detail.jpg")
    proof_path = os.path.join(out_dir, "proof_alphabet.png")
    build_full_proof(glyph_images, manifest, moon_tex, proof_path)

    ttf_path = os.path.join(base_dir, "fonts", "RegolithMoonLove.ttf")
    build_sbix_ttf(glyph_images, manifest, ttf_path)
    print(f"Full build complete: {len(glyph_images)} glyphs -> {out_dir}, TTF -> {ttf_path}")


def main():
    parser = argparse.ArgumentParser(description="Build lunar stone alphabet atlas and SBIX TTF.")
    parser.add_argument("--base-dir", default=r"c:\Projects\MyProject\moon_love_prototype")
    parser.add_argument("--pilot1", action="store_true", help="Run Pilot #1 extraction and proof")
    parser.add_argument("--all", action="store_true", help="Build full 80-glyph alphabet, proof, and SBIX TTF")
    args = parser.parse_args()

    if args.pilot1:
        run_pilot1(args.base_dir)
    else:
        run_all(args.base_dir)


if __name__ == "__main__":
    main()
