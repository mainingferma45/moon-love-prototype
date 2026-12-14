import os
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import Polygon, MultiPolygon
import generate_vector_stone_font as gvs

def extract_char_polygons(font_path, ch):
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

def layout_multiline_stone_text(font_path, lines, target_h=175, line_spacing=1.28, canvas_w=2048, canvas_h=1152, center_y=350):
    placed_lines = []
    for line_text in lines:
        cur_x = 0.0
        line_chars = []
        for ch in line_text:
            if ch == ' ':
                cur_x += target_h * 0.38
                continue
            polys = extract_char_polygons(font_path, ch)
            if not polys:
                cur_x += target_h * 0.28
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
            cur_x += sw - target_h * 0.030 # tight megalith boulder cluster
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

def sculpt_megalith_monument(
    lines=["Я ТЕБЯ", "ЛЮБЛЮ"],
    output_png="assembled_ya_tebya_lyublyu.png",
    font_path="fonts/Exo2-Black.ttf",
    fallback_font="fonts/Exo2-Black.ttf",
    tex_path="textures/lunar_macro_surface.jpg",
    canvas_w=2048,
    canvas_h=1152,
    target_h=180,
    center_y=350,
    seed=2026
):
    if not os.path.exists(font_path):
        font_path = fallback_font
    random.seed(seed)
    np.random.seed(seed)
    W, H = canvas_w, canvas_h
    
    # 1. Position letters
    chars_info = layout_multiline_stone_text(
        font_path=font_path,
        lines=lines,
        target_h=target_h,
        line_spacing=1.30,
        canvas_w=W,
        canvas_h=H,
        center_y=center_y
    )
    
    # 2. Sculpt rock geometry: sharp quarry fractures, miter boulder thickening
    sculpted_polys = []
    for c_idx, c_info in enumerate(chars_info):
        c_seed = (ord(c_info['char']) * 1664525 + c_idx * 1013904223 + seed) % 100000
        random.seed(c_seed)
        
        for poly in c_info['polys']:
            # Thick stone slab: miter join maintains crisp quarry edges
            dilated = poly.buffer(target_h * 0.024, join_style='mitre')
            polys_to_proc = list(dilated.geoms) if isinstance(dilated, MultiPolygon) else [dilated]
            
            for dp in polys_to_proc:
                raw_pts = list(dp.simplify(2.8, preserve_topology=True).exterior.coords)[:-1]
                n_raw = len(raw_pts)
                sculpted_ext = []
                for i in range(n_raw):
                    p1 = raw_pts[i]; p2 = raw_pts[(i + 1) % n_raw]
                    dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
                    seg_len = math.hypot(dx, dy)
                    nx = dy / seg_len if seg_len > 0.001 else 0.0
                    ny = -dx / seg_len if seg_len > 0.001 else -1.0
                    
                    # Fracture steps
                    num_sub = max(1, int(round(seg_len / 14.0)))
                    for s in range(num_sub):
                        t = s / float(num_sub)
                        bx = p1[0] + t * dx
                        by = p1[1] + t * dy
                        disp = random.uniform(-1.5, 1.5)
                        if s == 0 and (i % 3 == 0) and random.random() < 0.60:
                            # Angular rock fracture notch
                            disp = -random.uniform(5.0, 12.0)
                        sculpted_ext.append((bx + nx * disp, by + ny * disp))
                        
                sculpted_holes = []
                for hole in dp.interiors:
                    h_raw = list(Polygon(hole.coords[:-1]).simplify(2.0, preserve_topology=True).exterior.coords)[:-1]
                    hn = len(h_raw)
                    h_pts = []
                    for i in range(hn):
                        p1 = h_raw[i]; p2 = h_raw[(i + 1) % hn]
                        dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
                        l = math.hypot(dx, dy)
                        nx = dy / l if l > 0.001 else 0.0
                        ny = -dx / l if l > 0.001 else -1.0
                        disp = -abs(random.uniform(0.5, 2.0))
                        h_pts.append((p1[0] + nx * disp, p1[1] + ny * disp))
                    sculpted_holes.append(h_pts)
                    
                sculpted_polys.append({'char': c_info['char'], 'ext': sculpted_ext, 'holes': sculpted_holes})

    # 3. Front Face Binary Mask
    front_mask_img = Image.new('L', (W, H), 0)
    draw_front = ImageDraw.Draw(front_mask_img)
    for sp in sculpted_polys:
        draw_front.polygon(sp['ext'], fill=255)
        for h in sp['holes']:
            draw_front.polygon(h, fill=0)
    front_mask = np.array(front_mask_img, dtype=np.float32) / 255.0

    # 4. Plateau Heightfield: Flat Top Face with Sharp 5px Chamfer Bevel
    blur_edge = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(3.8)), dtype=np.float32) / 255.0
    plateau = np.clip((blur_edge - 0.46) / 0.40, 0.0, 1.0) * front_mask
    H_stone = plateau * 48.0 # 48 units high flat rock slab

    # 5. Stamp Impact Craters on the Stone Face (bowl shadow + ejecta rim)
    random.seed(seed + 999)
    for sp in sculpted_polys:
        xs = [p[0] for p in sp['ext']]
        ys = [p[1] for p in sp['ext']]
        cx = sum(xs) / len(xs)
        cy = sum(ys) / len(ys)
        bw = max(xs) - min(xs)
        bh = max(ys) - min(ys)
        
        # Stamp 4-8 craters per character
        num_craters = random.randint(4, 8)
        for _ in range(num_craters):
            mcx = cx + random.uniform(-bw * 0.40, bw * 0.40)
            mcy = cy + random.uniform(-bh * 0.40, bh * 0.40)
            mcr = random.uniform(5.5, 20.0)
            
            rad = int(mcr * 2.6) + 2
            x0 = max(0, int(mcx - rad)); x1 = min(W, int(mcx + rad) + 1)
            y0 = max(0, int(mcy - rad)); y1 = min(H, int(mcy + rad) + 1)
            if x1 <= x0 or y1 <= y0: continue
            
            sy, sx = np.ogrid[y0:y1, x0:x1]
            sd_sq = (sx - mcx)**2 + (sy - mcy)**2
            sd = np.sqrt(sd_sq)
            s_bowl = 14.0 * np.exp(-sd_sq / (2.0 * (mcr * 0.65)**2))
            s_rim = 6.0 * np.exp(-((sd - mcr)**2) / (2.0 * (mcr * 0.22)**2))
            H_stone[y0:y1, x0:x1] += (s_rim - s_bowl) * front_mask[y0:y1, x0:x1]

    # Basalt vesicular micro-pits
    random.seed(seed + 777)
    for _ in range(350):
        px = random.uniform(0, W)
        py = random.uniform(0, H)
        pr = random.uniform(1.5, 4.0)
        rad = int(pr * 2.4) + 1
        x0 = max(0, int(px - rad)); x1 = min(W, int(px + rad) + 1)
        y0 = max(0, int(py - rad)); y1 = min(H, int(py + rad) + 1)
        if x1 <= x0 or y1 <= y0: continue
        sy, sx = np.ogrid[y0:y1, x0:x1]
        sd_sq = (sx - px)**2 + (sy - py)**2
        pit = 5.5 * np.exp(-sd_sq / (2.0 * pr**2))
        H_stone[y0:y1, x0:x1] -= pit * front_mask[y0:y1, x0:x1]

    # Rock surface grain displacement from macro texture
    if os.path.exists(tex_path):
        raw_tex = Image.open(tex_path).convert('RGB').resize((W, H))
        raw_tex_arr = np.array(raw_tex, dtype=np.float32) / 255.0
        lum = 0.299 * raw_tex_arr[:, :, 0] + 0.587 * raw_tex_arr[:, :, 1] + 0.114 * raw_tex_arr[:, :, 2]
    else:
        lum = np.random.uniform(0.45, 0.55, (H, W)).astype(np.float32)
    H_stone += (lum - 0.5) * 8.5 * front_mask

    # 6. Surface Normals
    dHy, dHx = np.gradient(H_stone)
    normal_z = np.ones((H, W), dtype=np.float32)
    normal_x = -dHx * 1.5
    normal_y = -dHy * 1.5
    norm_len = np.maximum(np.sqrt(normal_x**2 + normal_y**2 + normal_z**2), 1e-5)
    normal_x /= norm_len; normal_y /= norm_len; normal_z /= norm_len

    # 7. Sunlight Lighting Vector (Top-Left low grazing sun, Azimuth ~125 deg, Elev ~38 deg)
    lx = -0.72
    ly = -0.42
    lz = 0.55
    l_mag = math.hypot(math.hypot(lx, ly), lz)
    lx /= l_mag; ly /= l_mag; lz /= l_mag

    # Side extrusion downward & rightward (view perspective looking down from front-left)
    cliff_depth = target_h * 0.18 # ~32px deep vertical cliff wall
    dx_cliff = -lx * cliff_depth * 0.45
    dy_cliff = -ly * cliff_depth * 0.45

    # Ground shadow direction (towards bottom-right away from sun)
    sh_scale_x = -lx / lz # +1.31
    sh_scale_y = -ly / lz # +0.76

    # 8. Front Face Shading
    N_dot_L = normal_x * lx + normal_y * ly + normal_z * lz
    diffuse_front = np.clip(N_dot_L, 0.0, 1.0)
    
    # Specular rim on sunlit edges
    hx = lx; hy = ly; hz = lz + 1.0
    h_mag = math.hypot(math.hypot(hx, hy), hz)
    hx /= h_mag; hy /= h_mag; hz /= h_mag
    N_dot_H = np.clip(normal_x * hx + normal_y * hy + normal_z * hz, 0.0, 1.0)
    specular_front = np.power(N_dot_H, 18.0) * 0.35

    # LUNAR COLOR SPECTRUM CALIBRATION:
    # Matches Three.js lunar surface titanium basalt:
    # Ground mean: R: 162, G: 145, B: 145 (R/G = 1.12, R/B = 1.12)
    lunar_base_color = np.array([0.620, 0.540, 0.535], dtype=np.float32)
    rock_grain_rgb = (lum - 0.50)[:, :, None] * 0.28
    lunar_albedo = np.clip(lunar_base_color[None, None, :] + rock_grain_rgb, 0.0, 1.0)

    # Sunlight illumination: in vacuum, shadow is near zero, lit faces are bright
    ambient_stone = 0.14
    solar_intensity = ambient_stone + diffuse_front * 0.82
    front_rgb = np.clip(lunar_albedo * solar_intensity[:, :, None] + specular_front[:, :, None] * 0.30, 0.0, 1.0)

    # 9. 3D Side Cliff Facets (Sculpted vertical rock walls)
    side_facets = []
    side_mask_img = Image.new('L', (W, H), 0)
    draw_side = ImageDraw.Draw(side_mask_img)
    
    for sp in sculpted_polys:
        f_ext = sp['ext']
        n = len(f_ext)
        b_ext = [(p[0] + dx_cliff, p[1] + dy_cliff) for p in f_ext]
        for i in range(n):
            p0 = f_ext[i]; p1 = f_ext[(i + 1) % n]
            b0 = b_ext[i]; b1 = b_ext[(i + 1) % n]
            dx = p1[0] - p0[0]; dy = p1[1] - p0[1]
            seg_len = math.hypot(dx, dy)
            if seg_len < 0.001: continue
            nx = dy / seg_len; ny = -dx / seg_len
            vis = nx * dx_cliff + ny * dy_cliff
            if vis > 0.02:
                pts = [p0, p1, b1, b0]
                side_facets.append({'pts': pts, 'nx': nx, 'ny': ny})
                draw_side.polygon(pts, fill=255)
                
    side_mask = np.array(side_mask_img, dtype=np.float32) / 255.0
    pure_side_mask = np.clip(side_mask - front_mask, 0.0, 1.0)

    side_light_img = Image.new('L', (W, H), 0)
    draw_sl = ImageDraw.Draw(side_light_img)
    for f in side_facets:
        f_dot_l = f['nx'] * lx + f['ny'] * ly
        if f_dot_l > 0.02:
            # Sunward lit rock wall
            f_light = 0.30 + f_dot_l * 0.70
        else:
            # Deep vacuum shadow wall
            f_light = 0.08 + max(0.0, f_dot_l) * 0.10
        draw_sl.polygon(f['pts'], fill=int(np.clip(f_light * 255.0, 1, 255)))
        
    side_light_map = np.array(side_light_img, dtype=np.float32) / 255.0
    grid_y, _ = np.ogrid[:H, :W]
    strata_bands = 0.04 * np.sin(grid_y * 0.15)
    side_rgb = np.clip(lunar_albedo * (side_light_map + strata_bands)[:, :, None], 0.0, 1.0)

    # 10. True Ground Contact Shadow (Vacuum crispness, zero gap)
    shadow_mask_img = Image.new('L', (W, H), 0)
    draw_sh = ImageDraw.Draw(shadow_mask_img)
    for sp in sculpted_polys:
        f_ext = sp['ext']
        n = len(f_ext)
        proj_ext = [(p[0] + cliff_depth * sh_scale_x, p[1] + cliff_depth * sh_scale_y) for p in f_ext]
        for i in range(n):
            p0 = f_ext[i]; p1 = f_ext[(i + 1) % n]
            t0 = proj_ext[i]; t1 = proj_ext[(i + 1) % n]
            draw_sh.polygon([p0, p1, t1, t0], fill=255)
        draw_sh.polygon(f_ext, fill=255)
        draw_sh.polygon(proj_ext, fill=255)
        
    shadow_arr = np.array(shadow_mask_img.filter(ImageFilter.GaussianBlur(1.8)), dtype=np.float32) / 255.0

    # Contact Ambient Occlusion line at base
    contact_ao_img = Image.new('L', (W, H), 0)
    draw_ao = ImageDraw.Draw(contact_ao_img)
    for sp in sculpted_polys:
        f_ext = sp['ext']
        max_y = max(p[1] for p in f_ext)
        bottom_pts = [p for p in f_ext if p[1] > max_y - target_h * 0.22]
        if len(bottom_pts) >= 2:
            draw_ao.line(bottom_pts, fill=255, width=4)
    contact_ao = np.array(contact_ao_img.filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32) / 255.0

    # 11. Basalt Scree (pebbles scattered at boulder base)
    scree_mask_img = Image.new('L', (W, H), 0)
    scree_color_img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    draw_scr = ImageDraw.Draw(scree_color_img)
    draw_scrm = ImageDraw.Draw(scree_mask_img)
    random.seed(seed + 444)
    for sp in sculpted_polys:
        f_ext = sp['ext']
        max_y = max(p[1] for p in f_ext)
        for p in f_ext:
            if p[1] > max_y - 12 and random.random() < 0.40:
                bx = p[0] + random.uniform(-10, 12)
                by = p[1] + random.uniform(2, 14)
                br = random.uniform(2.2, 5.0)
                pts = [(bx + br * math.cos(a) * random.uniform(0.75, 1.25),
                        by + br * math.sin(a) * random.uniform(0.75, 1.25))
                       for a in np.linspace(0, 2*math.pi, 6)[:-1]]
                draw_scr.ellipse([bx + br*0.3, by + br*0.3, bx + br*1.6, by + br*1.1], fill=(6, 8, 10, 220))
                draw_scr.polygon(pts, fill=(160, 142, 140, 255), outline=(65, 58, 58, 255))
                draw_scrm.polygon(pts, fill=255)

    scree_arr = np.array(scree_mask_img, dtype=np.float32) / 255.0
    scree_rgba = np.array(scree_color_img, dtype=np.float32) / 255.0

    # 12. Composite Final Image with 100% Transparency
    stone_mask = np.clip(front_mask + pure_side_mask, 0.0, 1.0)
    ground_shadow_mask = np.clip(shadow_arr * (1.0 - stone_mask) * 0.92, 0.0, 1.0)

    stone_rgb = side_rgb * pure_side_mask[:, :, None] + front_rgb * front_mask[:, :, None]
    stone_rgb = stone_rgb * (1.0 - contact_ao[:, :, None] * 0.45)

    final_alpha = np.clip(stone_mask + ground_shadow_mask + scree_arr, 0.0, 1.0)
    # Deep vacuum cast shadow color
    shadow_color = np.array([0.012, 0.014, 0.020], dtype=np.float32)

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
    print(f"Generated perfect authentic monument: {output_png} ({W}x{H})")
    return output_png

if __name__ == '__main__':
    monuments = [
        {
            "lines": ["Я ТЕБЯ", "ЛЮБЛЮ"],
            "output": "assembled_ya_tebya_lyublyu.png",
            "target_h": 180,
            "center_y": 350,
            "seed": 2026
        },
        {
            "lines": ["АЛЕКСЕЙ", "& МАРИЯ"],
            "output": "assembled_alexey_maria.png",
            "target_h": 165,
            "center_y": 350,
            "seed": 3042
        },
        {
            "lines": ["ДАНИЛ", "+ ЕКАТЕРИНА"],
            "output": "assembled_danil_katya.png",
            "target_h": 150,
            "center_y": 350,
            "seed": 4088
        },
        {
            "lines": ["СЕРГЕЙ", "& АННА"],
            "output": "assembled_sergey_anna.png",
            "target_h": 170,
            "center_y": 350,
            "seed": 5124
        },
        {
            "lines": ["МАКСИМ", "& ЕЛЕНА"],
            "output": "assembled_maxim_elena.png",
            "target_h": 170,
            "center_y": 350,
            "seed": 6180
        }
    ]

    for m in monuments:
        print(f"Generating authentic lunar megalith for {m['lines']} -> {m['output']}...")
        sculpt_megalith_monument(
            lines=m['lines'],
            output_png=m['output'],
            font_path="fonts/Exo2-Black.ttf",
            tex_path="textures/lunar_macro_surface.jpg",
            target_h=m['target_h'],
            center_y=m['center_y'],
            seed=m['seed']
        )
    print("All 5 authentic monolithic monuments successfully generated!")
