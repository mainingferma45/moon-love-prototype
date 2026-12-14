import os
import math
import random
import io
import base64
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageEnhance
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import generate_vector_stone_font as gvs

def get_glyph_polygons(font_path, text, target_h=240):
    """
    Extracts placed clean polygons for all glyphs in a text string.
    Returns list of dicts with 'char', 'polygons', 'width'.
    """
    placed_glyphs = []
    cur_x = 0.0
    
    for i, ch in enumerate(text):
        if ch == ' ':
            cur_x += target_h * 0.40
            continue
            
        try:
            clean_polys = gvs.extract_glyph_clean_polygons(font_path, ch)
        except Exception:
            continue
            
        all_pts = []
        for cp in clean_polys:
            all_pts.extend(cp['exterior'])
            for h in cp['interiors']:
                all_pts.extend(h)
                
        if not all_pts:
            continue
            
        min_x = min(p[0] for p in all_pts)
        max_x = max(p[0] for p in all_pts)
        min_y = min(p[1] for p in all_pts)
        max_y = max(p[1] for p in all_pts)
        
        gw = max_x - min_x
        gh = max_y - min_y
        
        scale = target_h / float(max(1.0, gh))
        
        char_polys = []
        for cp in clean_polys:
            ext = [(cur_x + (p[0] - min_x) * scale, (p[1] - min_y) * scale) for p in cp['exterior']]
            holes = []
            for h in cp['interiors']:
                holes.append([(cur_x + (p[0] - min_x) * scale, (p[1] - min_y) * scale) for p in h])
                
            try:
                poly = Polygon(ext, holes)
                if not poly.is_valid:
                    poly = poly.buffer(0)
                if isinstance(poly, Polygon) and poly.area > 20:
                    char_polys.append(poly)
                elif isinstance(poly, MultiPolygon):
                    for p in poly.geoms:
                        if p.area > 20:
                            char_polys.append(p)
            except Exception:
                pass
                
        scaled_w = gw * scale
        placed_glyphs.append({
            'char': ch,
            'polys': char_polys,
            'x_start': cur_x,
            'x_end': cur_x + scaled_w,
            'width': scaled_w
        })
        # Tight organic stone spacing
        cur_x += scaled_w - target_h * 0.04
        
    return placed_glyphs, cur_x

def render_unified_monument(
    text="АЛЕКСЕЙ & МАРИЯ",
    output_png="test_unified_alexey.png",
    font_path="fonts/Exo2-Black.ttf",
    tex_path="textures/lunar_macro_surface.jpg",
    canvas_w=2048,
    canvas_h=460,
    max_w=1820,
    max_h=220,
    seed=2026
):
    random.seed(seed)
    np.random.seed(seed)
    
    # Estimate target_h so text fits max_w
    temp_placed, est_w = get_glyph_polygons(font_path, text, target_h=150)
    if not temp_placed:
        raise ValueError(f"No glyphs extracted for '{text}'")
        
    aspect_ratio = est_w / 150.0
    calc_h = int(max_w / max(1.0, aspect_ratio))
    target_h = min(max_h, max(110, calc_h))
    
    placed, total_w = get_glyph_polygons(font_path, text, target_h=target_h)
    
    # Center horizontally and vertically on canvas
    center_offset_x = (canvas_w - total_w) / 2.0
    center_offset_y = (canvas_h - target_h) / 2.0 + 10.0
    
    # 3D Extrusion settings (Low-angle grazing lunar lighting matching reference)
    # Monolith depth extends towards top-left / back (dx < 0, dy < 0)
    # This exposes the sunlit LEFT cliff faces directly to the viewer!
    side_depth = max(24.0, target_h * 0.24)
    ext_angle = math.radians(124) # 124 deg (top-left, ~10:30 on clock)
    dx_ext = side_depth * math.cos(ext_angle) # negative (to the left)
    dy_ext = -side_depth * math.sin(ext_angle) # negative (towards top/back)
    
    # Lighting: Low-elevation grazing surface light!
    # Grazing from the lunar surface on the left (elevation ~18 deg, azimuth ~210 deg)
    lx = -0.80
    ly = -0.28
    lz = 0.53
    l_mag = math.hypot(math.hypot(lx, ly), lz)
    lx /= l_mag; ly /= l_mag; lz /= l_mag
    
    # Ground shadow projection on Z=0 plane:
    # Projects towards bottom-right (away from light)
    sh_scale_x = -lx / lz # ~ +1.51 (to the right)
    sh_scale_y = -ly / lz # ~ +0.53 (downwards onto ground)
    
    W, H = canvas_w, canvas_h
    
    # Authentic lunar surface mineral color palette (matching the local lunar regolith)
    # Calibrated to the surrounding warm titanium-basalt ground spectrum [R: 145, G: 128, B: 128]
    lunar_base_color = np.array([0.565, 0.502, 0.498], dtype=np.float32)
    
    # Load lunar surface texture for rock albedo with enhanced basalt micro-relief
    raw_tex = Image.open(tex_path).convert('RGB').resize((W, H))
    raw_tex_arr = np.array(raw_tex, dtype=np.float32) / 255.0
    lum = 0.299 * raw_tex_arr[:, :, 0] + 0.587 * raw_tex_arr[:, :, 1] + 0.114 * raw_tex_arr[:, :, 2]
    
    # High-definition contrast enhancement for authentic lunar anorthosite/basalt
    rock_lum = np.clip((lum - 0.45) * 1.35 + 0.45, 0.0, 1.0)
    rock_variation = (rock_lum - 0.50) * 0.26
    lunar_albedo = np.clip(lunar_base_color[None, None, :] + rock_variation[:, :, None], 0.0, 1.0)
    
    # Process each glyph: sculpt quarry shears, broken corners & chisel facets
    sculpted_parts = []
    
    for g_idx, g_info in enumerate(placed):
        ch = g_info['char']
        ch_seed = (ord(ch) * 1664525 + g_idx * 1013904223 + seed) % 100000
        random.seed(ch_seed)
        
        for poly in g_info['polys']:
            ext_pts = [(p[0] + center_offset_x, p[1] + center_offset_y) for p in poly.exterior.coords[:-1]]
            poly_shifted = Polygon(ext_pts)
            
            # Rock simplification (tolerance 4.5 for high-def edge detail)
            simplified = poly_shifted.simplify(4.5, preserve_topology=True)
            raw_pts = list(simplified.exterior.coords)[:-1]
            n_raw = len(raw_pts)
            
            sculpted_ext = []
            for i in range(n_raw):
                p1 = raw_pts[i]
                p2 = raw_pts[(i + 1) % n_raw]
                seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
                nx = dy / seg_len if seg_len > 0.001 else 0.0
                ny = -dx / seg_len if seg_len > 0.001 else -1.0
                
                num_sub = max(1, int(round(seg_len / 16.0)))
                for s in range(num_sub):
                    t = s / float(num_sub)
                    bx = p1[0] + t * dx
                    by = p1[1] + t * dy
                    disp = random.uniform(-1.5, 1.5)
                    # Chiseled shear cut on corners
                    if s == 0 and (i % 2 == 0) and random.random() < 0.55:
                        disp = -random.uniform(5.0, 11.0)
                    sculpted_ext.append((round(bx + nx * disp, 2), round(by + ny * disp, 2)))
                    
            # Holes
            sculpted_holes = []
            for hole in poly.interiors:
                h_pts = [(p[0] + center_offset_x, p[1] + center_offset_y) for p in hole.coords[:-1]]
                h_poly = Polygon(h_pts).simplify(4.0, preserve_topology=True)
                h_raw = list(h_poly.exterior.coords)[:-1]
                hn = len(h_raw)
                h_sculpt = []
                for i in range(hn):
                    p1 = h_raw[i]; p2 = h_raw[(i + 1) % hn]
                    seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                    dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
                    nx = dy / seg_len if seg_len > 0.001 else 0.0
                    ny = -dx / seg_len if seg_len > 0.001 else -1.0
                    disp = -abs(random.uniform(0.8, 2.5))
                    h_sculpt.append((round(p1[0] + nx * disp, 2), round(p1[1] + ny * disp, 2)))
                sculpted_holes.append(h_sculpt)
                
            # Back perimeter (ground contact extrusion)
            back_ext = [(round(p[0] + dx_ext, 2), round(p[1] + dy_ext, 2)) for p in sculpted_ext]
            back_holes = []
            for h in sculpted_holes:
                bh = [(round(p[0] + dx_ext * 0.9, 2), round(p[1] + dy_ext * 0.9, 2)) for p in h]
                back_holes.append(bh)
                
            sculpted_parts.append({
                'char': ch,
                'front_ext': sculpted_ext,
                'front_holes': sculpted_holes,
                'back_ext': back_ext,
                'back_holes': back_holes
            })
            
    # Rasterize Front Mask
    front_mask_img = Image.new('L', (W, H), 0)
    draw_front = ImageDraw.Draw(front_mask_img)
    for part in sculpted_parts:
        draw_front.polygon(part['front_ext'], fill=255)
        for h in part['front_holes']:
            draw_front.polygon(h, fill=0)
    front_mask = np.array(front_mask_img, dtype=np.float32) / 255.0
    
    # Build 3D Side Cliff Facets
    side_facets = []
    side_mask_img = Image.new('L', (W, H), 0)
    draw_side = ImageDraw.Draw(side_mask_img)
    
    for part in sculpted_parts:
        f_ext = part['front_ext']
        b_ext = part['back_ext']
        n = len(f_ext)
        
        edge_normals = []
        for i in range(n):
            p0 = f_ext[i]; p1 = f_ext[(i + 1) % n]
            dx = p1[0] - p0[0]; dy = p1[1] - p0[1]
            seg_len = math.hypot(dx, dy)
            if seg_len < 0.001:
                edge_normals.append((0.0, -1.0))
            else:
                edge_normals.append((dy / seg_len, -dx / seg_len))
                
        vertex_normals = []
        for i in range(n):
            n_prev = edge_normals[(i - 1) % n]
            n_cur = edge_normals[i]
            vx = n_prev[0] + n_cur[0]
            vy = n_prev[1] + n_cur[1]
            v_len = math.hypot(vx, vy)
            vertex_normals.append((vx / v_len, vy / v_len) if v_len > 0.001 else n_cur)
            
        for i in range(n):
            p0 = f_ext[i]; p1 = f_ext[(i + 1) % n]
            b0 = b_ext[i]; b1 = b_ext[(i + 1) % n]
            nx, ny = edge_normals[i]
            # Visibility dot product with extrusion vector
            vis = nx * dx_ext + ny * dy_ext
            if vis > 0.04:
                pts = [p0, p1, b1, b0]
                side_facets.append({
                    'pts': pts,
                    'nx': nx, 'ny': ny,
                    'vn0': vertex_normals[i],
                    'vn1': vertex_normals[(i + 1) % n],
                    'is_top': (ny < -0.45)
                })
                draw_side.polygon(pts, fill=255)
                
        # Holes
        for h_idx in range(len(part['front_holes'])):
            f_h = part['front_holes'][h_idx]
            b_h = part['back_holes'][h_idx]
            hn = len(f_h)
            for i in range(hn):
                p0 = f_h[i]; p1 = f_h[(i + 1) % hn]
                b0 = b_h[i]; b1 = b_h[(i + 1) % hn]
                dx = p1[0] - p0[0]; dy = p1[1] - p0[1]
                l = math.hypot(dx, dy)
                if l < 0.001: continue
                nx = dy / l; ny = -dx / l
                vis = nx * dx_ext + ny * dy_ext
                if vis > 0.04:
                    pts = [p0, p1, b1, b0]
                    side_facets.append({
                        'pts': pts,
                        'nx': nx, 'ny': ny,
                        'vn0': (nx, ny), 'vn1': (nx, ny),
                        'is_top': False
                    })
                    draw_side.polygon(pts, fill=255)
                    
    side_mask = np.array(side_mask_img, dtype=np.float32) / 255.0
    pure_side_mask = np.clip(side_mask - front_mask, 0.0, 1.0)
    
    # Volumetric Heightfield for front face
    b24 = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(22)), dtype=np.float32) / 255.0
    b10 = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(10)), dtype=np.float32) / 255.0
    b3  = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(2)),  dtype=np.float32) / 255.0
    H_world = (0.50 * b24 + 0.35 * b10 + 0.15 * b3) * 52.0 * front_mask
    
    # Geological features: craters, rilles, micro-pockmarks
    grid_y, grid_x = np.ogrid[:H, :W]
    random.seed(seed + 999)
    for _ in range(35):
        mcx = random.uniform(center_offset_x - 20, center_offset_x + total_w + 20)
        mcy = random.uniform(center_offset_y - 15, center_offset_y + target_h + 15)
        mcr = random.uniform(2.5, 7.5)
        md_sq = (grid_x - mcx)**2 + (grid_y - mcy)**2
        md = np.sqrt(md_sq)
        mbowl = 6.0 * np.exp(-md_sq / (2.0 * (mcr * 0.65)**2))
        mrim = 3.5 * np.exp(-((md - mcr)**2) / (2.0 * (mcr * 0.25)**2))
        H_world += (mrim - mbowl) * front_mask
        
    tex_grain = (lum - 0.5) * 6.5
    H_world += tex_grain * front_mask
    
    # Front Face Lighting
    dHy, dHx = np.gradient(H_world)
    normal_z = np.ones((H, W), dtype=np.float32)
    normal_x = -dHx
    normal_y = -dHy
    norm_len = np.maximum(np.sqrt(normal_x**2 + normal_y**2 + normal_z**2), 1e-5)
    normal_x /= norm_len; normal_y /= norm_len; normal_z /= norm_len
    
    N_dot_L = normal_x * lx + normal_y * ly + normal_z * lz
    diffuse_front = np.clip(N_dot_L, 0.0, 1.0)
    
    hx = lx; hy = ly; hz = lz + 1.0
    h_mag = math.hypot(math.hypot(hx, hy), hz)
    hx /= h_mag; hy /= h_mag; hz /= h_mag
    N_dot_H = np.clip(normal_x * hx + normal_y * hy + normal_z * hz, 0.0, 1.0)
    specular_front = np.power(N_dot_H, 20.0) * 0.12
    
    # Balanced solar intensity matching ambient lunar ground reflectance
    solar_intensity = 0.40 + diffuse_front * 0.50
    front_rgb = np.clip(lunar_albedo * solar_intensity[:, :, None] + specular_front[:, :, None] * 0.14, 0.0, 1.0)
    
    # Side Cliff Wall Lighting: Grazing Surface Light!
    # Low-angle light directly hits the lateral side cliff facets!
    side_light_img = Image.new('L', (W, H), 0)
    draw_sl = ImageDraw.Draw(side_light_img)
    
    for f in side_facets:
        vn0 = f['vn0']; vn1 = f['vn1']
        is_top = f['is_top']
        avg_nx = (vn0[0] + vn1[0]) * 0.5
        avg_ny = (vn0[1] + vn1[1]) * 0.5
        
        fnx = avg_nx * 0.92
        fny = avg_ny * 0.92
        fnz = 0.30
        fn_mag = math.hypot(math.hypot(fnx, fny), fnz)
        fnx /= fn_mag; fny /= fn_mag; fnz /= fn_mag
        
        f_dot_l = fnx * lx + fny * ly + fnz * lz
        
        if is_top:
            f_light = 0.50 + max(0.0, f_dot_l) * 0.44
        elif f_dot_l > 0.04:
            # Grazing light hitting rock face
            f_light = 0.38 + f_dot_l * 0.56
        else:
            # Space shadow with ambient lunar regolith bounce
            f_light = 0.22 + max(0.0, f_dot_l) * 0.16
            
        byte_val = int(np.clip(f_light * 128.0, 1, 255))
        draw_sl.polygon(f['pts'], fill=byte_val)
        
    side_light_map = np.array(side_light_img, dtype=np.float32) / 128.0
    strata_bands = (
        0.06 * np.sin(grid_y * 0.080 + 1.2) +
        0.04 * np.sin(grid_y * 0.170 + 2.5) +
        0.02 * np.sin(grid_y * 0.340 + 0.8)
    )
    cliff_grain = (lum - 0.5) * 0.30
    mod_light = np.clip(side_light_map + strata_bands + cliff_grain, 0.20, 1.30)
    side_rgb = np.clip(lunar_albedo * mod_light[:, :, None], 0.0, 1.0)
    
    # 8. TRUE GROUND CONTACT SHADOW ENVELOPE (ZERO LEVITATION!)
    # Monolith shadow cast on the ground plane (Z=0).
    # Begins with 0 gap at the contact base and stretches along (sh_scale_x, sh_scale_y)
    shadow_mask_img = Image.new('L', (W, H), 0)
    draw_sh = ImageDraw.Draw(shadow_mask_img)
    
    for part in sculpted_parts:
        b_ext = part['back_ext']
        f_ext = part['front_ext']
        n = len(f_ext)
        
        proj_ext = [(p[0] + side_depth * sh_scale_x, p[1] + side_depth * sh_scale_y) for p in f_ext]
        
        # Envelope connecting rock base to projected shadow:
        for i in range(n):
            p0 = f_ext[i]; p1 = f_ext[(i + 1) % n]
            t0 = proj_ext[i]; t1 = proj_ext[(i + 1) % n]
            draw_sh.polygon([p0, p1, t1, t0], fill=255)
            
        draw_sh.polygon(b_ext, fill=255)
        draw_sh.polygon(f_ext, fill=255)
        draw_sh.polygon(proj_ext, fill=255)
        
    # Crisp lunar vacuum shadow (blur only 2.5px, crisp vacuum edge!)
    shadow_arr = np.array(shadow_mask_img.filter(ImageFilter.GaussianBlur(2.5)), dtype=np.float32) / 255.0
    
    # Contact Ambient Occlusion (AO): deep contact crease anchoring letters into regolith
    contact_ao_img = Image.new('L', (W, H), 0)
    draw_ao = ImageDraw.Draw(contact_ao_img)
    for part in sculpted_parts:
        # Find bottom vertices of the part (y near max_y)
        f_ext = part['front_ext']
        b_ext = part['back_ext']
        max_y_part = max(p[1] for p in f_ext)
        bottom_f = [p for p in f_ext if p[1] > max_y_part - target_h * 0.25]
        bottom_b = [p for p in b_ext if p[1] > max_y_part - target_h * 0.25]
        if len(bottom_f) >= 2:
            draw_ao.line(bottom_f, fill=255, width=4)
        if len(bottom_b) >= 2:
            draw_ao.line(bottom_b, fill=255, width=4)
    contact_ao = np.array(contact_ao_img.filter(ImageFilter.GaussianBlur(1.8)), dtype=np.float32) / 255.0
    
    # Regolith Scree Fragments (Natural fallen basalt pebbles around base only)
    scree_mask_img = Image.new('L', (W, H), 0)
    scree_color_img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    draw_scr = ImageDraw.Draw(scree_color_img)
    draw_scrm = ImageDraw.Draw(scree_mask_img)
    
    random.seed(seed + 777)
    for part in sculpted_parts:
        f_ext = part['front_ext']
        max_y_part = max(p[1] for p in f_ext)
        # Scatter pebbles strictly around bottom ground contact points
        for p in f_ext:
            if p[1] > max_y_part - 12 and random.random() < 0.35:
                bx = p[0] + random.uniform(-6, 8)
                by = p[1] + random.uniform(2, 10)
                br = random.uniform(2.0, 5.0)
                pts = [(bx + br * math.cos(a) * random.uniform(0.7, 1.3),
                        by + br * math.sin(a) * random.uniform(0.7, 1.3))
                       for a in np.linspace(0, 2*math.pi, 6)[:-1]]
                # Little shadow for pebble
                draw_scr.ellipse([bx + br*0.4, by + br*0.4, bx + br*1.6, by + br*1.0], fill=(5, 7, 10, 200))
                # Pebble body in warm titanium-basalt lunar mineral tones
                draw_scr.polygon(pts, fill=(136, 122, 120, 255), outline=(78, 70, 68, 255))
                draw_scrm.polygon(pts, fill=255)
                
    scree_arr = np.array(scree_mask_img, dtype=np.float32) / 255.0
    scree_rgba = np.array(scree_color_img, dtype=np.float32) / 255.0
    
    # Composite Final Monolith
    stone_mask = np.clip(front_mask + pure_side_mask, 0.0, 1.0)
    # Ground shadow is cast OUTSIDE the stone body onto the ground
    ground_shadow_mask = np.clip(shadow_arr * (1.0 - stone_mask) * 0.92, 0.0, 1.0)
    
    stone_rgb = side_rgb * pure_side_mask[:, :, None] + front_rgb * front_mask[:, :, None]
    stone_rgb = stone_rgb * (1.0 - contact_ao[:, :, None] * 0.45)
    
    final_alpha = np.clip(stone_mask + ground_shadow_mask + scree_arr, 0.0, 1.0)
    shadow_color = np.array([0.02, 0.03, 0.05], dtype=np.float32)
    
    comp_rgb = (
        stone_rgb * stone_mask[:, :, None] +
        shadow_color[None, None, :] * ground_shadow_mask[:, :, None]
    )
    # Overlay scree
    if scree_rgba[:, :, 3].max() > 0:
        scr_a = scree_rgba[:, :, 3:4]
        comp_rgb = comp_rgb * (1.0 - scr_a) + scree_rgba[:, :, :3] * scr_a
        
    alpha_safe = np.maximum(final_alpha[:, :, None], 1e-4)
    comp_rgb = np.clip(comp_rgb / alpha_safe, 0.0, 1.0)
    
    final_rgba = np.zeros((H, W, 4), dtype=np.uint8)
    final_rgba[:, :, :3] = (comp_rgb * 255).astype(np.uint8)
    final_rgba[:, :, 3] = (final_alpha * 255).astype(np.uint8)
    
    pil_img = Image.fromarray(final_rgba, mode='RGBA')
    pil_img.save(output_png, format='PNG', optimize=True)
    print(f"Generated unified monument: {output_png} ({W}x{H})")
    return output_png

if __name__ == '__main__':
    plots_to_render = [
        ("АЛЕКСЕЙ & МАРИЯ", "assembled_alexey_maria.png", 2026),
        ("ДАНИЛ + КАТЯ", "assembled_danil_katya.png", 3042),
        ("СЕРГЕЙ & АННА", "assembled_sergey_anna.png", 4088),
        ("МАКСИМ & ЕЛЕНА", "assembled_maxim_elena.png", 5124),
        ("АРТЕМИДА 2026", "assembled_artemis_2026.png", 6180)
    ]
    for text, filename, p_seed in plots_to_render:
        render_unified_monument(
            text=text,
            output_png=filename,
            canvas_w=2048,
            canvas_h=460,
            max_w=1780,
            max_h=195,
            seed=p_seed
        )

