import os
import math
import random
import base64
import io
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import generate_vector_stone_font as gvs

def create_geological_stone_monolith(
    char='А',
    font_path='fonts/Exo2-Black.ttf',
    tex_path='textures/lunar_macro_surface.jpg',
    seed=2026
):
    char_seed = (ord(char) * 1664525 + 1013904223 + seed) % 100000
    random.seed(char_seed)
    np.random.seed(char_seed)
    
    clean_polys = gvs.extract_glyph_clean_polygons(font_path, char)
    if not clean_polys:
        raise ValueError(f"Could not extract geometry for character '{char}'")
        
    all_pts = []
    for cp in clean_polys:
        all_pts.extend(cp['exterior'])
        for h in cp['interiors']:
            all_pts.extend(h)
            
    min_x = min(p[0] for p in all_pts)
    max_x = max(p[0] for p in all_pts)
    min_y = min(p[1] for p in all_pts)
    max_y = max(p[1] for p in all_pts)
    
    gw = max_x - min_x
    gh = max_y - min_y
    
    # 3D Extrusion settings: Massive stone monolith
    ext_angle = math.radians(56) # 56 deg towards top-right (~2 o'clock)
    cos_a = math.cos(ext_angle)
    sin_a = math.sin(ext_angle)
    
    side_depth = 62.0
    dx_side = side_depth * cos_a
    dy_side = -side_depth * sin_a
    
    sh_dx = side_depth * 1.35
    sh_dy = side_depth * 1.65
    
    padding = 90.0
    view_w = int(gw + abs(dx_side) + abs(sh_dx) + padding * 2)
    view_h = int(gh + abs(dy_side) + abs(sh_dy) + padding * 2)
    
    offset_x = padding - min_x
    offset_y = padding + abs(dy_side) - min_y
    
    # 1. SCULPT CONTOUR: Strong quarry shears (срезы под углом), broken corners & rock chips
    processed_parts = []
    for cp in clean_polys:
        ext_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in cp['exterior']]
        poly_raw = Polygon(ext_shifted)
        
        # Coarse simplification for bold rock planes (tolerance 8.0)
        simplified = poly_raw.simplify(8.0, preserve_topology=True)
        raw_pts = list(simplified.exterior.coords)[:-1]
        
        sculpted_ext = []
        n_raw = len(raw_pts)
        for i in range(n_raw):
            p1 = raw_pts[i]
            p2 = raw_pts[(i + 1) % n_raw]
            seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
            nx = dy / seg_len if seg_len > 0.001 else 0.0
            ny = -dx / seg_len if seg_len > 0.001 else -1.0
            
            # Subdivide along edge (step ~26px)
            num_sub = max(1, int(round(seg_len / 26.0)))
            for s in range(num_sub):
                t = s / float(num_sub)
                bx = p1[0] + t * dx
                by = p1[1] + t * dy
                
                # Organic rock roughness
                disp = random.uniform(-3.0, 3.0)
                
                # Chiseled quarry shear cut (срез) on corners
                if s == 0 and (i % 2 == 0) and random.random() < 0.65:
                    disp = -random.uniform(8.0, 18.0)
                # Occasional step fracture along straight edge
                elif s > 0 and random.random() < 0.15:
                    disp = -random.uniform(5.0, 12.0)
                    
                sculpted_ext.append((round(bx + nx * disp, 2), round(by + ny * disp, 2)))
                
        # Holes
        sculpted_holes = []
        for hole in cp['interiors']:
            h_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in hole]
            h_poly = Polygon(h_shifted).simplify(6.5, preserve_topology=True)
            h_raw = list(h_poly.exterior.coords)[:-1]
            h_sculpt = []
            hn = len(h_raw)
            for i in range(hn):
                p1 = h_raw[i]; p2 = h_raw[(i + 1) % hn]
                seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
                nx = dy / seg_len if seg_len > 0.001 else 0.0
                ny = -dx / seg_len if seg_len > 0.001 else -1.0
                disp = -abs(random.uniform(1.5, 4.5))
                h_sculpt.append((round(p1[0] + nx * disp, 2), round(p1[1] + ny * disp, 2)))
            sculpted_holes.append(h_sculpt)
            
        poly_sculpted = Polygon(sculpted_ext, sculpted_holes)
        if not poly_sculpted.is_valid:
            poly_sculpted = poly_sculpted.buffer(0)
            
        # Back perimeter for 3D extrusion
        back_ext = []
        n_sc = len(sculpted_ext)
        for i, p in enumerate(sculpted_ext):
            var_d = side_depth + 6.0 * math.sin(i * 0.6) + random.uniform(-2.5, 2.5)
            bx = p[0] + var_d * cos_a
            by = p[1] - var_d * sin_a
            back_ext.append((round(bx, 2), round(by, 2)))
            
        back_holes = []
        for h in sculpted_holes:
            bh = []
            for p in h:
                d = side_depth * 0.88
                bh.append((round(p[0] + d * cos_a, 2), round(p[1] - d * sin_a, 2)))
            back_holes.append(bh)
            
        processed_parts.append({
            'front_ext': sculpted_ext,
            'front_holes': sculpted_holes,
            'back_ext': back_ext,
            'back_holes': back_holes,
            'poly': poly_sculpted
        })
        
    W, H = view_w, view_h
    
    # Load and normalize lunar texture
    raw_tex = Image.open(tex_path).convert('RGB').resize((W, H))
    raw_tex_arr = np.array(raw_tex, dtype=np.float32) / 255.0
    # Desaturate slightly to get natural lunar silver-grey basalt tone
    lum = 0.299 * raw_tex_arr[:, :, 0] + 0.587 * raw_tex_arr[:, :, 1] + 0.114 * raw_tex_arr[:, :, 2]
    lunar_albedo = np.clip(lum[:, :, None] * 1.15 + (raw_tex_arr - lum[:, :, None]) * 0.15, 0.0, 1.0)
    
    # 2. RASTERIZE MASKS
    front_mask_img = Image.new('L', (W, H), 0)
    draw_front = ImageDraw.Draw(front_mask_img)
    for part in processed_parts:
        draw_front.polygon(part['front_ext'], fill=255)
        for h in part['front_holes']:
            draw_front.polygon(h, fill=0)
    front_mask = np.array(front_mask_img, dtype=np.float32) / 255.0
    
    # 3. SIDE CLIFF GEOMETRY ("Грань - это буква сбоку")
    side_facets = []
    side_mask_img = Image.new('L', (W, H), 0)
    draw_side = ImageDraw.Draw(side_mask_img)
    
    for part in processed_parts:
        f_ext = part['front_ext']
        b_ext = part['back_ext']
        n = len(f_ext)
        for i in range(n):
            p0 = f_ext[i]; p1 = f_ext[(i + 1) % n]
            b0 = b_ext[i]; b1 = b_ext[(i + 1) % n]
            dx_seg = p1[0] - p0[0]; dy_seg = p1[1] - p0[1]
            seg_len = math.hypot(dx_seg, dy_seg)
            if seg_len < 0.001: continue
            nx = dy_seg / seg_len; ny = -dx_seg / seg_len
            vis = nx * dx_side + ny * dy_side
            if vis > 0.04:
                pts = [p0, p1, b1, b0]
                side_facets.append({
                    'pts': pts,
                    'nx': nx, 'ny': ny,
                    'depth': (p0[1] + p1[1] + b0[1] + b1[1]) / 4.0,
                    'p0': p0, 'p1': p1, 'b0': b0, 'b1': b1,
                    'is_top': (ny < -0.45)
                })
                draw_side.polygon(pts, fill=255)
                
        # Inner holes
        for h_idx in range(len(part['front_holes'])):
            f_h = part['front_holes'][h_idx]
            b_h = part['back_holes'][h_idx]
            hn = len(f_h)
            for i in range(hn):
                p0 = f_h[i]; p1 = f_h[(i + 1) % hn]
                b0 = b_h[i]; b1 = b_h[(i + 1) % hn]
                dx_seg = p1[0] - p0[0]; dy_seg = p1[1] - p0[1]
                l = math.hypot(dx_seg, dy_seg)
                if l < 0.001: continue
                nx = dy_seg / l; ny = -dx_seg / l
                vis = nx * dx_side + ny * dy_side
                if vis > 0.04:
                    pts = [p0, p1, b1, b0]
                    side_facets.append({
                        'pts': pts,
                        'nx': nx, 'ny': ny,
                        'depth': (p0[1] + p1[1]) / 2.0,
                        'p0': p0, 'p1': p1, 'b0': b0, 'b1': b1,
                        'is_top': False
                    })
                    draw_side.polygon(pts, fill=255)
                    
    side_mask = np.array(side_mask_img, dtype=np.float32) / 255.0
    pure_side_mask = np.clip(side_mask - front_mask, 0.0, 1.0)
    
    # 4. BUILD VOLUMETRIC HEIGHTFIELD H(y, x) ("Больше выпуклостей")
    # Multi-tier convex cushion for massive stone depth
    b32 = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(32)), dtype=np.float32) / 255.0
    b14 = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(14)), dtype=np.float32) / 255.0
    b4  = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(4)),  dtype=np.float32) / 255.0
    
    # Convex dome height profile: 60px total monolith thickness
    H_world = (0.50 * b32 + 0.35 * b14 + 0.15 * b4) * 60.0 * front_mask
    
    # 5. UNIQUE GEOLOGICAL ARCHETYPES ("где краторы, где горы, где борозды и прочее")
    box_min_x = min(p[0] for part in processed_parts for p in part['front_ext'])
    box_max_x = max(p[0] for part in processed_parts for p in part['front_ext'])
    box_min_y = min(p[1] for part in processed_parts for p in part['front_ext'])
    box_max_y = max(p[1] for part in processed_parts for p in part['front_ext'])
    
    archetype = (ord(char) * 7 + seed) % 4
    grid_y, grid_x = np.ogrid[:H, :W]
    
    # Overlay for geological features (ejecta rays, etc.)
    ejecta_overlay = np.zeros((H, W), dtype=np.float32)
    
    if archetype == 0:
        # ARCHETYPE 0: IMPACT CRATER WITH CENTRAL PEAK & SUNLIT RIM (Коперник)
        cx = box_min_x + gw * random.uniform(0.38, 0.62)
        cy = box_min_y + gh * random.uniform(0.35, 0.65)
        cr = random.uniform(36.0, 52.0) # Massive crater!
        
        dist_sq = (grid_x - cx)**2 + (grid_y - cy)**2
        dist = np.sqrt(dist_sq)
        
        # Deep parabolic bowl depression (drops by up to 28 px)
        bowl = 28.0 * np.exp(-dist_sq / (2.0 * (cr * 0.62)**2))
        # Raised rim crest (rises by 16 px at crater rim)
        rim = 16.0 * np.exp(-((dist - cr)**2) / (2.0 * (cr * 0.20)**2))
        # Central mountain peak in crater center
        peak = 20.0 * np.exp(-dist_sq / (2.0 * (cr * 0.16)**2))
        
        H_world += (rim + peak - bowl) * front_mask
        
        # Radial ejecta splash rays
        ejecta_img = Image.new('L', (W, H), 0)
        draw_ej = ImageDraw.Draw(ejecta_img)
        for _ in range(random.randint(8, 14)):
            ang = random.uniform(0, math.pi * 2)
            r_len = cr * random.uniform(1.8, 3.2)
            p_start = (cx + math.cos(ang) * cr * 0.9, cy + math.sin(ang) * cr * 0.9)
            p_end = (cx + math.cos(ang) * r_len, cy + math.sin(ang) * r_len)
            draw_ej.line([p_start, p_end], fill=255, width=random.randint(2, 4))
        ejecta_arr = np.array(ejecta_img.filter(ImageFilter.GaussianBlur(2.0)), dtype=np.float32) / 255.0
        ejecta_overlay += ejecta_arr * 0.35 * front_mask
        
        # 1-2 secondary craters
        for _ in range(random.randint(1, 2)):
            cx2 = random.uniform(box_min_x + 18, box_max_x - 18)
            cy2 = random.uniform(box_min_y + 18, box_max_y - 18)
            cr2 = random.uniform(14.0, 22.0)
            d2_sq = (grid_x - cx2)**2 + (grid_y - cy2)**2
            d2 = np.sqrt(d2_sq)
            bowl2 = 15.0 * np.exp(-d2_sq / (2.0 * (cr2 * 0.65)**2))
            rim2 = 9.0 * np.exp(-((d2 - cr2)**2) / (2.0 * (cr2 * 0.22)**2))
            H_world += (rim2 - bowl2) * front_mask
            
    elif archetype == 1:
        # ARCHETYPE 1: LUNAR RILLES / CANYONS (Борозда Хэдли)
        for _ in range(random.randint(2, 3)):
            sx = random.uniform(box_min_x + 10, box_max_x - 10)
            sy = random.uniform(box_min_y + 10, box_max_y - 10)
            ang = random.uniform(0, math.pi * 2)
            pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(6, 10)):
                cur_x += math.cos(ang) * random.uniform(20, 34)
                cur_y += math.sin(ang) * random.uniform(20, 34)
                pts.append((cur_x, cur_y))
                ang += random.uniform(-0.45, 0.45)
                
            rille_w = random.uniform(6.5, 10.0)
            rille_mask = Image.new('L', (W, H), 0)
            ImageDraw.Draw(rille_mask).line(pts, fill=255, width=int(rille_w), joint='curve')
            rille_arr = np.array(rille_mask.filter(ImageFilter.GaussianBlur(1.8)), dtype=np.float32) / 255.0
            
            # Raised banks (levees)
            levee_mask = np.array(rille_mask.filter(ImageFilter.GaussianBlur(rille_w * 0.85)), dtype=np.float32) / 255.0
            levee = np.clip(levee_mask * 1.6 - rille_arr, 0.0, 1.0)
            
            # Trench drops by 20 px, banks rise by 8 px
            H_world += (levee * 8.0 - rille_arr * 20.0) * front_mask
            
    elif archetype == 2:
        # ARCHETYPE 2: MOUNTAIN RIDGE MASSIF (Апеннины)
        for _ in range(random.randint(2, 3)):
            sx = random.uniform(box_min_x + 15, box_max_x - 15)
            sy = random.uniform(box_min_y + 15, box_max_y - 15)
            ang = random.uniform(-0.6, 0.6)
            pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(5, 8)):
                cur_x += math.cos(ang) * random.uniform(24, 42)
                cur_y += math.sin(ang) * random.uniform(24, 42)
                pts.append((cur_x, cur_y))
                ang += random.uniform(-0.30, 0.30)
                
            ridge_w = random.uniform(16.0, 26.0)
            ridge_img = Image.new('L', (W, H), 0)
            ImageDraw.Draw(ridge_img).line(pts, fill=255, width=int(ridge_w * 0.40), joint='curve')
            ridge_arr = np.array(ridge_img.filter(ImageFilter.GaussianBlur(ridge_w * 0.30)), dtype=np.float32) / 255.0
            
            # Mountain elevation: rises by up to 26 px
            H_world += (ridge_arr * 26.0) * front_mask
            
    else:
        # ARCHETYPE 3: TECTONIC FAULT SCARPS & GRABEN (Уступы разломов / Прямая стена)
        for _ in range(random.randint(3, 4)):
            sx = random.uniform(box_min_x + 15, box_max_x - 15)
            sy = random.uniform(box_min_y + 15, box_max_y - 15)
            ang = random.uniform(0, math.pi * 2)
            dx = math.cos(ang); dy = math.sin(ang)
            sd = (grid_x - sx) * (-dy) + (grid_y - sy) * dx
            step = 1.0 / (1.0 + np.exp(-sd / 3.0))
            H_world += (step * 16.0 - 8.0) * front_mask
            
    # Micro-crater pockmarks across face
    for _ in range(random.randint(16, 26)):
        mcx = random.uniform(box_min_x + 10, box_max_x - 10)
        mcy = random.uniform(box_min_y + 10, box_max_y - 10)
        mcr = random.uniform(3.5, 9.0)
        md_sq = (grid_x - mcx)**2 + (grid_y - mcy)**2
        md = np.sqrt(md_sq)
        mbowl = 7.0 * np.exp(-md_sq / (2.0 * (mcr * 0.65)**2))
        mrim = 4.0 * np.exp(-((md - mcr)**2) / (2.0 * (mcr * 0.25)**2))
        H_world += (mrim - mbowl) * front_mask
        
    # Micro rock grain from texture
    tex_grain = (lum - 0.5) * 7.5
    H_world += tex_grain * front_mask
    
    # 6. COMPUTE 3D NORMALS & PHYSICAL LIGHTING FOR FRONT FACE
    dHy, dHx = np.gradient(H_world)
    normal_z = np.ones((H, W), dtype=np.float32)
    normal_x = -dHx
    normal_y = -dHy
    norm_len = np.sqrt(normal_x**2 + normal_y**2 + normal_z**2)
    norm_len = np.maximum(norm_len, 1e-5)
    normal_x /= norm_len
    normal_y /= norm_len
    normal_z /= norm_len
    
    # Sun light: Azimuth 225 deg (top-left), elevation 44 deg
    lx = -0.58; ly = -0.66; lz = 0.48
    l_mag = math.sqrt(lx**2 + ly**2 + lz**2)
    lx /= l_mag; ly /= l_mag; lz /= l_mag
    
    # Lambertian diffuse
    N_dot_L = normal_x * lx + normal_y * ly + normal_z * lz
    diffuse_front = np.clip(N_dot_L, 0.0, 1.0)
    
    # Specular glints on razor crests & peaks
    hx = lx; hy = ly; hz = lz + 1.0
    h_mag = math.sqrt(hx**2 + hy**2 + hz**2)
    hx /= h_mag; hy /= h_mag; hz /= h_mag
    N_dot_H = np.clip(normal_x * hx + normal_y * hy + normal_z * hz, 0.0, 1.0)
    specular_front = np.power(N_dot_H, 20.0) * 0.90
    
    # Silver lunar solar wash
    ambient = 0.30
    solar_intensity = ambient + diffuse_front * 1.25
    front_rgb = np.clip(lunar_albedo * solar_intensity[:, :, None] + specular_front[:, :, None] * 0.85 + ejecta_overlay[:, :, None], 0.0, 1.0)
    
    # 7. RENDER VOLUMETRIC SIDE CLIFF WALLS ("Грань - это буква сбоку")
    # Natural rock cliff with basalt texture, horizontal strata, and directional lighting
    side_rgb = np.zeros((H, W, 3), dtype=np.float32)
    
    # Natural horizontal strata bands (varying thickness, subtle rock density variations)
    strata_bands = (
        0.08 * np.sin(grid_y * 0.075 + 1.2) +
        0.05 * np.sin(grid_y * 0.16 + 2.5) +
        0.03 * np.sin(grid_y * 0.35 + 0.8)
    )
    cliff_grain = (lum - 0.5) * 0.40
    
    for f in side_facets:
        pts = f['pts']
        nx = f['nx']; ny = f['ny']
        is_top = f['is_top']
        
        # 3D Normal of cliff facet
        fnx = nx * 0.92
        fny = ny * 0.92
        fnz = 0.28
        fn_mag = math.hypot(math.hypot(fnx, fny), fnz)
        fnx /= fn_mag; fny /= fn_mag; fnz /= fn_mag
        
        f_dot_l = fnx * lx + fny * ly + fnz * lz
        
        if is_top:
            # Top plateau catches direct solar light
            f_light = 0.70 + max(0.0, f_dot_l) * 0.85
        elif f_dot_l > 0.05:
            # Oblique sunlit rock facet
            f_light = 0.45 + f_dot_l * 1.15
        else:
            # Shadowed lateral cliff: ambient space bounce light (texture clearly visible!)
            f_light = 0.32 + max(0.0, f_dot_l) * 0.25
            
        f_mask_img = Image.new('L', (W, H), 0)
        ImageDraw.Draw(f_mask_img).polygon(pts, fill=255)
        f_arr = np.array(f_mask_img, dtype=np.float32) / 255.0
        
        # Apply rock strata and grain
        mod_light = np.clip(f_light + strata_bands + cliff_grain, 0.18, 1.70)
        f_shaded = np.clip(lunar_albedo * mod_light[:, :, None], 0.0, 1.0)
        
        mask_3d = f_arr[:, :, None] * pure_side_mask[:, :, None]
        side_rgb = side_rgb * (1.0 - mask_3d) + f_shaded * mask_3d
        
    # 8. COMPOSITE FINAL 3D MONOLITH
    final_rgb = np.zeros((H, W, 3), dtype=np.float32)
    final_rgb += side_rgb * pure_side_mask[:, :, None]
    final_rgb = final_rgb * (1.0 - front_mask[:, :, None]) + front_rgb * front_mask[:, :, None]
    
    full_mask = np.clip(front_mask + pure_side_mask, 0.0, 1.0)
    
    final_rgba = np.zeros((H, W, 4), dtype=np.uint8)
    final_rgba[:, :, :3] = (np.clip(final_rgb, 0.0, 1.0) * 255).astype(np.uint8)
    final_rgba[:, :, 3] = (np.clip(full_mask, 0.0, 1.0) * 255).astype(np.uint8)
    
    final_pil = Image.fromarray(final_rgba, mode='RGBA')
    
    # 9. ASSEMBLE VECTOR SVG WITH SHADOW & FOOTING SCREE
    png_buf = io.BytesIO()
    final_pil.save(png_buf, format='PNG', optimize=True)
    png_b64 = base64.b64encode(png_buf.getvalue()).decode('utf-8')
    
    compound_shadow = []
    for part in processed_parts:
        compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in part['front_ext']]))
        for h in part['front_holes']:
            compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in h]))
    shadow_path_data = " ".join(compound_shadow)
    
    footing_y = box_max_y - 8
    scree = []
    for _ in range(random.randint(14, 20)):
        bx = random.uniform(box_min_x - 14, box_max_x + 14)
        by = footing_y + random.uniform(-4, 22)
        br = random.uniform(3.5, 8.5)
        pts = []
        for i in range(5):
            a = (i / 5.0) * math.pi * 2
            pts.append((bx + br * math.cos(a) * random.uniform(0.7, 1.3),
                        by + br * math.sin(a) * random.uniform(0.7, 1.3)))
        scree.append((bx, by, br, pts))
        
    svg = []
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">')
    svg.append('  <defs>')
    svg.append('    <filter id="ground-shadow-blur" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="14" />')
    svg.append('    </filter>')
    svg.append('    <filter id="scree-shadow" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="3.0" />')
    svg.append('    </filter>')
    svg.append('  </defs>')
    
    # Layer 1: Ground Shadow
    svg.append('  <!-- 1. Deep Monolithic Ground Shadow -->')
    svg.append(f'  <path d="{shadow_path_data}" fill="#020406" fill-opacity="0.75" filter="url(#ground-shadow-blur)" fill-rule="evenodd" />')
    
    # Layer 2: True 3D Sculptured Lunar Monolith
    svg.append('  <!-- 2. True 3D Sculptured Lunar Monolith -->')
    svg.append(f'  <image href="data:image/png;base64,{png_b64}" width="{W}" height="{H}" />')
    
    # Layer 3: Footing Scree
    svg.append('  <!-- 3. Footing Scree / Basalt Boulders -->')
    svg.append('  <g id="scree-fragments">')
    for bx, by, br, b_pts in scree:
        svg.append(f'    <ellipse cx="{bx + br*0.3:.2f}" cy="{by + br*0.8:.2f}" rx="{br*1.2:.2f}" ry="{br*0.5:.2f}" fill="#020305" fill-opacity="0.75" filter="url(#scree-shadow)" />')
        b_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in b_pts)
        svg.append(f'    <polygon points="{b_str}" fill="#94a0b2" stroke="#e8effc" stroke-width="0.7" />')
    svg.append('  </g>')
    
    svg.append('</svg>')
    return "\n".join(svg), W, H

if __name__ == '__main__':
    # Test letters representing different archetypes:
    # Let's test 'А' (crater/rille/mountain), 'Б', 'В', 'U' with seeds to showcase all 4 archetypes!
    chars = [('А', 100), ('Б', 200), ('В', 300), ('U', 400)]
    for ch, s in chars:
        code, vw, vh = create_geological_stone_monolith(ch, seed=s)
        fname = f"test_geo2_{ord(ch)}.svg"
        with open(fname, 'w', encoding='utf-8') as f:
            f.write(code)
        print(f"Generated {fname} ({vw}x{vh})")
