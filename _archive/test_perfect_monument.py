import os
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import Polygon, MultiPolygon
import generate_vector_stone_font as gvs

def extract_clean_char_polys(font_path, ch):
    try:
        clean = gvs.extract_glyph_clean_polygons(font_path, ch)
    except Exception:
        return []
    polys = []
    for cp in clean:
        ext = cp['exterior']
        holes = cp['interiors']
        if len(ext) < 3:
            continue
        try:
            poly = Polygon(ext, holes)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if isinstance(poly, Polygon) and poly.area > 20:
                polys.append(poly)
            elif isinstance(poly, MultiPolygon):
                for p in poly.geoms:
                    if p.area > 20:
                        polys.append(p)
        except Exception:
            pass
    return polys

def layout_multiline_stone_text(font_path, lines, target_h=180, line_spacing=1.35, canvas_w=2048, canvas_h=1152, center_y=380):
    placed_lines = []
    for line_text in lines:
        cur_x = 0.0
        line_chars = []
        for ch in line_text:
            if ch == ' ':
                cur_x += target_h * 0.40
                continue
            polys = extract_clean_char_polys(font_path, ch)
            if not polys:
                cur_x += target_h * 0.30
                continue
            all_pts = []
            for p in polys:
                all_pts.extend(p.exterior.coords)
                for h in p.interiors:
                    all_pts.extend(h.coords)
            min_x = min(pt[0] for pt in all_pts)
            max_x = max(pt[0] for pt in all_pts)
            min_y = min(pt[1] for pt in all_pts)
            max_y = max(pt[1] for pt in all_pts)
            gw = max_x - min_x
            gh = max_y - min_y
            scale = target_h / float(max(1.0, gh))
            scaled_polys = []
            for p in polys:
                ext = [(cur_x + (pt[0] - min_x) * scale, (pt[1] - min_y) * scale) for pt in p.exterior.coords[:-1]]
                holes = [[(cur_x + (pt[0] - min_x) * scale, (pt[1] - min_y) * scale) for pt in h.coords[:-1]] for h in p.interiors]
                try:
                    sp = Polygon(ext, holes)
                    if not sp.is_valid: sp = sp.buffer(0)
                    if isinstance(sp, Polygon): scaled_polys.append(sp)
                    elif isinstance(sp, MultiPolygon): scaled_polys.extend(sp.geoms)
                except Exception:
                    pass
            sw = gw * scale
            line_chars.append({'char': ch, 'polys': scaled_polys, 'width': sw, 'x': cur_x})
            cur_x += sw - target_h * 0.035 # tight rock spacing
        placed_lines.append({'chars': line_chars, 'total_w': cur_x})
        
    num_lines = len(lines)
    total_block_h = target_h + (num_lines - 1) * target_h * line_spacing
    start_y = center_y - total_block_h / 2.0
    
    all_positioned_chars = []
    for l_idx, pl in enumerate(placed_lines):
        line_y = start_y + l_idx * target_h * line_spacing
        line_offset_x = (canvas_w - pl['total_w']) / 2.0
        for c in pl['chars']:
            shifted_polys = []
            for p in c['polys']:
                ext = [(pt[0] + line_offset_x, pt[1] + line_y) for pt in p.exterior.coords[:-1]]
                holes = [[(pt[0] + line_offset_x, pt[1] + line_y) for pt in h.coords[:-1]] for h in p.interiors]
                try:
                    sp = Polygon(ext, holes)
                    if not sp.is_valid: sp = sp.buffer(0)
                    if isinstance(sp, Polygon): shifted_polys.append(sp)
                    elif isinstance(sp, MultiPolygon): shifted_polys.extend(sp.geoms)
                except Exception:
                    pass
            all_positioned_chars.append({'char': c['char'], 'polys': shifted_polys, 'line': l_idx})
    return all_positioned_chars

def render_authentic_lunar_stone_monument(
    lines=["Я ТЕБЯ", "ЛЮБЛЮ"],
    output_png="test_monument_out.png",
    font_path="fonts/Exo2-Black.ttf",
    tex_path="textures/lunar_macro_surface.jpg",
    canvas_w=2048,
    canvas_h=1152,
    target_h=180,
    center_y=380,
    seed=2026
):
    random.seed(seed)
    np.random.seed(seed)
    W, H = canvas_w, canvas_h
    
    # 1. Positioned characters
    positioned_chars = layout_multiline_stone_text(
        font_path=font_path,
        lines=lines,
        target_h=target_h,
        line_spacing=1.30,
        canvas_w=W,
        canvas_h=H,
        center_y=center_y
    )
    
    # 2. Sculpt boulder contours: thick strokes, quarry shears, broken corners
    sculpted_polys = []
    for c_idx, c_info in enumerate(positioned_chars):
        c_seed = (ord(c_info['char']) * 1664525 + c_idx * 1013904223 + seed) % 100000
        random.seed(c_seed)
        
        for poly in c_info['polys']:
            dilated = poly.buffer(target_h * 0.038, join_style=1)
            polys_to_proc = list(dilated.geoms) if isinstance(dilated, MultiPolygon) else [dilated]
            
            for dp in polys_to_proc:
                raw_pts = list(dp.simplify(3.2, preserve_topology=True).exterior.coords)[:-1]
                n_raw = len(raw_pts)
                sculpted_ext = []
                for i in range(n_raw):
                    p1 = raw_pts[i]; p2 = raw_pts[(i + 1) % n_raw]
                    dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
                    seg_len = math.hypot(dx, dy)
                    nx = dy / seg_len if seg_len > 0.001 else 0.0
                    ny = -dx / seg_len if seg_len > 0.001 else -1.0
                    
                    num_sub = max(1, int(round(seg_len / 12.0)))
                    for s in range(num_sub):
                        t = s / float(num_sub)
                        bx = p1[0] + t * dx
                        by = p1[1] + t * dy
                        disp = random.uniform(-1.8, 1.8)
                        if s == 0 and (i % 2 == 0) and random.random() < 0.55:
                            disp = -random.uniform(6.0, 14.0)
                        sculpted_ext.append((bx + nx * disp, by + ny * disp))
                        
                sculpted_holes = []
                for hole in dp.interiors:
                    h_raw = list(Polygon(hole.coords[:-1]).simplify(2.5, preserve_topology=True).exterior.coords)[:-1]
                    hn = len(h_raw)
                    h_pts = []
                    for i in range(hn):
                        p1 = h_raw[i]; p2 = h_raw[(i + 1) % hn]
                        dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
                        l = math.hypot(dx, dy)
                        nx = dy / l if l > 0.001 else 0.0
                        ny = -dx / l if l > 0.001 else -1.0
                        disp = -abs(random.uniform(0.8, 2.5))
                        h_pts.append((p1[0] + nx * disp, p1[1] + ny * disp))
                    sculpted_holes.append(h_pts)
                    
                sculpted_polys.append({'char': c_info['char'], 'ext': sculpted_ext, 'holes': sculpted_holes})
                
    # 3. Front Mask
    front_mask_img = Image.new('L', (W, H), 0)
    draw_front = ImageDraw.Draw(front_mask_img)
    for sp in sculpted_polys:
        draw_front.polygon(sp['ext'], fill=255)
        for h in sp['holes']:
            draw_front.polygon(h, fill=0)
    front_mask = np.array(front_mask_img, dtype=np.float32) / 255.0
    
    # 4. Volumetric Heightfield with Optimized Fast Local Slices
    b28 = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(22)), dtype=np.float32) / 255.0
    b10 = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(8)), dtype=np.float32) / 255.0
    b2  = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(1)), dtype=np.float32) / 255.0
    H_stone = (0.52 * b28 + 0.36 * b10 + 0.12 * b2) * 64.0 * front_mask
    
    # Fast local crater stamping
    random.seed(seed + 888)
    for sp in sculpted_polys:
        xs = [p[0] for p in sp['ext']]
        ys = [p[1] for p in sp['ext']]
        cx = sum(xs) / len(xs)
        cy = sum(ys) / len(ys)
        bw = max(xs) - min(xs)
        bh = max(ys) - min(ys)
        
        num_craters = random.randint(4, 9)
        for _ in range(num_craters):
            mcx = cx + random.uniform(-bw * 0.42, bw * 0.42)
            mcy = cy + random.uniform(-bh * 0.42, bh * 0.42)
            mcr = random.uniform(6.0, 22.0)
            
            # Local slice bounding box
            rad3 = int(mcr * 2.8) + 2
            x0 = max(0, int(mcx - rad3))
            x1 = min(W, int(mcx + rad3) + 1)
            y0 = max(0, int(mcy - rad3))
            y1 = min(H, int(mcy + rad3) + 1)
            if x1 <= x0 or y1 <= y0: continue
            
            sy, sx = np.ogrid[y0:y1, x0:x1]
            sd_sq = (sx - mcx)**2 + (sy - mcy)**2
            sd = np.sqrt(sd_sq)
            s_bowl = 10.5 * np.exp(-sd_sq / (2.0 * (mcr * 0.65)**2))
            s_rim = 5.5 * np.exp(-((sd - mcr)**2) / (2.0 * (mcr * 0.22)**2))
            H_stone[y0:y1, x0:x1] += (s_rim - s_bowl) * front_mask[y0:y1, x0:x1]
            
    # Micro-pitting (hundreds of tiny vesicular basalt pores)
    random.seed(seed + 555)
    for _ in range(260):
        px = random.uniform(0, W)
        py = random.uniform(0, H)
        pr = random.uniform(1.8, 4.5)
        rad = int(pr * 2.5) + 1
        x0 = max(0, int(px - rad))
        x1 = min(W, int(px + rad) + 1)
        y0 = max(0, int(py - rad))
        y1 = min(H, int(py + rad) + 1)
        if x1 <= x0 or y1 <= y0: continue
        sy, sx = np.ogrid[y0:y1, x0:x1]
        sd_sq = (sx - px)**2 + (sy - py)**2
        pit = 4.8 * np.exp(-sd_sq / (2.0 * pr**2))
        H_stone[y0:y1, x0:x1] -= pit * front_mask[y0:y1, x0:x1]
        
    # High-resolution lunar rock texture
    raw_tex = Image.open(tex_path).convert('RGB').resize((W, H))
    raw_tex_arr = np.array(raw_tex, dtype=np.float32) / 255.0
    lum = 0.299 * raw_tex_arr[:, :, 0] + 0.587 * raw_tex_arr[:, :, 1] + 0.114 * raw_tex_arr[:, :, 2]
    tex_relief = (lum - 0.5) * 9.0
    H_stone += tex_relief * front_mask
    
    # 5. Precise Surface Normals
    dHy, dHx = np.gradient(H_stone)
    normal_z = np.ones((H, W), dtype=np.float32)
    normal_x = -dHx * 1.35
    normal_y = -dHy * 1.35
    norm_len = np.maximum(np.sqrt(normal_x**2 + normal_y**2 + normal_z**2), 1e-5)
    normal_x /= norm_len; normal_y /= norm_len; normal_z /= norm_len
    
    # 6. Lighting: Low-elevation grazing sun from top-left (azimuth ~130 deg, elevation ~36 deg)
    lx = -0.74
    ly = -0.38
    lz = 0.55
    l_mag = math.hypot(math.hypot(lx, ly), lz)
    lx /= l_mag; ly /= l_mag; lz /= l_mag
    
    side_depth = target_h * 0.24 # ~44px deep
    # Extrusion offset towards top-left:
    dx_ext = -lx * side_depth * 0.50
    dy_ext = -ly * side_depth * 0.50
    
    # Ground shadow direction (towards bottom-right away from sun)
    sh_scale_x = -lx / lz # ~ +1.34
    sh_scale_y = -ly / lz # ~ +0.69
    
    # 7. Shading on Front Face
    N_dot_L = normal_x * lx + normal_y * ly + normal_z * lz
    diffuse_front = np.clip(N_dot_L, 0.0, 1.0)
    
    hx = lx; hy = ly; hz = lz + 1.0
    h_mag = math.hypot(math.hypot(hx, hy), hz)
    hx /= h_mag; hy /= h_mag; hz /= h_mag
    N_dot_H = np.clip(normal_x * hx + normal_y * hy + normal_z * hz, 0.0, 1.0)
    specular_front = np.power(N_dot_H, 20.0) * 0.20
    
    # Exact spectral match to surrounding lunar terrain [120, 108, 110]
    # In full sunlight, midtone reaches ~120, lit crests reach ~180-205, shadowed bowls drop to ~25-40
    lunar_base_color = np.array([0.555, 0.505, 0.502], dtype=np.float32)
    rock_variation = (lum - 0.50) * 0.30
    lunar_albedo = np.clip(lunar_base_color[None, None, :] + rock_variation[:, :, None], 0.0, 1.0)
    
    solar_intensity = 0.42 + diffuse_front * 0.62
    front_rgb = np.clip(lunar_albedo * solar_intensity[:, :, None] + specular_front[:, :, None] * 0.24, 0.0, 1.0)
    
    # 8. 3D Side Cliff Facets (Sculpted vertical rock walls)
    side_facets = []
    side_mask_img = Image.new('L', (W, H), 0)
    draw_side = ImageDraw.Draw(side_mask_img)
    
    for sp in sculpted_polys:
        f_ext = sp['ext']
        n = len(f_ext)
        b_ext = [(p[0] + dx_ext, p[1] + dy_ext) for p in f_ext]
        for i in range(n):
            p0 = f_ext[i]; p1 = f_ext[(i + 1) % n]
            b0 = b_ext[i]; b1 = b_ext[(i + 1) % n]
            dx = p1[0] - p0[0]; dy = p1[1] - p0[1]
            seg_len = math.hypot(dx, dy)
            if seg_len < 0.001: continue
            nx = dy / seg_len; ny = -dx / seg_len
            vis = nx * dx_ext + ny * dy_ext
            if vis > 0.03:
                pts = [p0, p1, b1, b0]
                side_facets.append({'pts': pts, 'nx': nx, 'ny': ny})
                draw_side.polygon(pts, fill=255)
                
    side_mask = np.array(side_mask_img, dtype=np.float32) / 255.0
    pure_side_mask = np.clip(side_mask - front_mask, 0.0, 1.0)
    
    side_light_img = Image.new('L', (W, H), 0)
    draw_sl = ImageDraw.Draw(side_light_img)
    for f in side_facets:
        f_dot_l = f['nx'] * lx + f['ny'] * ly
        if f_dot_l > 0.05:
            f_light = 0.42 + f_dot_l * 0.65
        else:
            f_light = 0.20 + max(0.0, f_dot_l) * 0.16
        draw_sl.polygon(f['pts'], fill=int(np.clip(f_light * 255.0, 1, 255)))
        
    side_light_map = np.array(side_light_img, dtype=np.float32) / 255.0
    grid_y, grid_x = np.ogrid[:H, :W]
    strata_bands = 0.04 * np.sin(grid_y * 0.12 + 1.5) + 0.02 * np.sin(grid_y * 0.25)
    cliff_grain = (lum - 0.5) * 0.25
    mod_light = np.clip(side_light_map + strata_bands + cliff_grain, 0.16, 1.15)
    side_rgb = np.clip(lunar_albedo * mod_light[:, :, None], 0.0, 1.0)
    
    # 9. True Ground Contact Shadows (Zero gap, crisp vacuum edge)
    shadow_mask_img = Image.new('L', (W, H), 0)
    draw_sh = ImageDraw.Draw(shadow_mask_img)
    for sp in sculpted_polys:
        f_ext = sp['ext']
        n = len(f_ext)
        proj_ext = [(p[0] + side_depth * sh_scale_x, p[1] + side_depth * sh_scale_y) for p in f_ext]
        for i in range(n):
            p0 = f_ext[i]; p1 = f_ext[(i + 1) % n]
            t0 = proj_ext[i]; t1 = proj_ext[(i + 1) % n]
            draw_sh.polygon([p0, p1, t1, t0], fill=255)
        draw_sh.polygon(f_ext, fill=255)
        draw_sh.polygon(proj_ext, fill=255)
        
    shadow_arr = np.array(shadow_mask_img.filter(ImageFilter.GaussianBlur(2.2)), dtype=np.float32) / 255.0
    
    # Contact Ambient Occlusion
    contact_ao_img = Image.new('L', (W, H), 0)
    draw_ao = ImageDraw.Draw(contact_ao_img)
    for sp in sculpted_polys:
        f_ext = sp['ext']
        max_y = max(p[1] for p in f_ext)
        bottom_pts = [p for p in f_ext if p[1] > max_y - target_h * 0.25]
        if len(bottom_pts) >= 2:
            draw_ao.line(bottom_pts, fill=255, width=5)
    contact_ao = np.array(contact_ao_img.filter(ImageFilter.GaussianBlur(1.8)), dtype=np.float32) / 255.0
    
    # Natural basalt scree pebbles clustered around base
    scree_mask_img = Image.new('L', (W, H), 0)
    scree_color_img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    draw_scr = ImageDraw.Draw(scree_color_img)
    draw_scrm = ImageDraw.Draw(scree_mask_img)
    random.seed(seed + 333)
    for sp in sculpted_polys:
        f_ext = sp['ext']
        max_y = max(p[1] for p in f_ext)
        for p in f_ext:
            if p[1] > max_y - 15 and random.random() < 0.45:
                bx = p[0] + random.uniform(-8, 10)
                by = p[1] + random.uniform(2, 12)
                br = random.uniform(2.0, 5.5)
                pts = [(bx + br * math.cos(a) * random.uniform(0.7, 1.3),
                        by + br * math.sin(a) * random.uniform(0.7, 1.3))
                       for a in np.linspace(0, 2*math.pi, 6)[:-1]]
                draw_scr.ellipse([bx + br*0.4, by + br*0.4, bx + br*1.8, by + br*1.2], fill=(4, 6, 8, 220))
                draw_scr.polygon(pts, fill=(125, 114, 114, 255), outline=(72, 64, 66, 255))
                draw_scrm.polygon(pts, fill=255)
                
    scree_arr = np.array(scree_mask_img, dtype=np.float32) / 255.0
    scree_rgba = np.array(scree_color_img, dtype=np.float32) / 255.0
    
    # 10. Composite Final Image with 100% Transparency
    stone_mask = np.clip(front_mask + pure_side_mask, 0.0, 1.0)
    ground_shadow_mask = np.clip(shadow_arr * (1.0 - stone_mask) * 0.94, 0.0, 1.0)
    
    stone_rgb = side_rgb * pure_side_mask[:, :, None] + front_rgb * front_mask[:, :, None]
    stone_rgb = stone_rgb * (1.0 - contact_ao[:, :, None] * 0.50)
    
    final_alpha = np.clip(stone_mask + ground_shadow_mask + scree_arr, 0.0, 1.0)
    shadow_color = np.array([0.015, 0.020, 0.035], dtype=np.float32)
    
    comp_rgb = (
        stone_rgb * stone_mask[:, :, None] +
        shadow_color[None, None, :] * ground_shadow_mask[:, :, None]
    )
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
    print(f"Generated authentic monument: {output_png} ({W}x{H})")
    return output_png

if __name__ == '__main__':
    render_authentic_lunar_stone_monument(
        lines=["Я ТЕБЯ", "ЛЮБЛЮ"],
        output_png="test_monument_ya_tebya.png",
        target_h=180,
        center_y=380,
        seed=2026
    )
    render_authentic_lunar_stone_monument(
        lines=["АЛЕКСЕЙ", "& МАРИЯ"],
        output_png="test_monument_alexey.png",
        target_h=170,
        center_y=380,
        seed=3042
    )
