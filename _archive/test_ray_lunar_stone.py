import os
import math
import random
import base64
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import generate_vector_stone_font as gvs

def render_true_3d_lunar_stone(
    char='А',
    font_path='fonts/Exo2-Black.ttf',
    tex_path='textures/lunar_macro_surface.jpg',
    seed=2026,
    target_height=900
):
    """
    Renders a photo-sculptural 3D lunar stone letter.
    Features:
    1. Volumetric Front Face ("больше выпуклостей"):
       - Deep convex stone cushion + chiseled bevel.
       - Real morphological craters with parabolic bowls, raised rims, and central mountain peaks.
       - Real mountain massifs with sunward slopes, sharp crests, and shadowed flanks.
       - Real winding lunar rilles (canyons) and tectonic fault scarps.
    2. Sculptural Side Face ("грань - это буква сбоку"):
       - Continuous monolithic basalt rock cliff with 3D normal-mapped strata and fractures.
       - Direct solar illumination on sunward facets; ambient-scattered space shadow on lateral cliffs.
       - No synthetic CAD wireframe, no dashed lines, no seams!
    """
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
    
    # 3D Extrusion settings
    ext_angle = math.radians(56) # 56 deg towards top-right (~2 o'clock)
    cos_a = math.cos(ext_angle)
    sin_a = math.sin(ext_angle)
    
    side_depth = 58.0
    dx_side = side_depth * cos_a
    dy_side = -side_depth * sin_a
    
    sh_dx = side_depth * 1.30
    sh_dy = side_depth * 1.60
    
    padding = 85.0
    view_w = int(gw + abs(dx_side) + abs(sh_dx) + padding * 2)
    view_h = int(gh + abs(dy_side) + abs(sh_dy) + padding * 2)
    
    offset_x = padding - min_x
    offset_y = padding + abs(dy_side) - min_y
    
    # 1. SCULPT CONTOUR: Strong quarry shears (срезы под углом) & jagged rock fractures
    processed_parts = []
    for cp in clean_polys:
        ext_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in cp['exterior']]
        poly_raw = Polygon(ext_shifted)
        
        # Coarse simplification for bold rock planes (tolerance 7.5)
        simplified = poly_raw.simplify(7.5, preserve_topology=True)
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
            
            num_sub = max(1, int(round(seg_len / 26.0)))
            for s in range(num_sub):
                t = s / float(num_sub)
                bx = p1[0] + t * dx
                by = p1[1] + t * dy
                
                disp = random.uniform(-2.2, 2.2)
                # Quarry shear cut (срез)
                if s == 0 and (i % 2 == 0) and random.random() < 0.65:
                    disp = -random.uniform(6.0, 14.0)
                    
                sculpted_ext.append((round(bx + nx * disp, 2), round(by + ny * disp, 2)))
                
        # Holes
        sculpted_holes = []
        for hole in cp['interiors']:
            h_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in hole]
            h_poly = Polygon(h_shifted).simplify(6.0, preserve_topology=True)
            h_raw = list(h_poly.exterior.coords)[:-1]
            h_sculpt = []
            hn = len(h_raw)
            for i in range(hn):
                p1 = h_raw[i]; p2 = h_raw[(i + 1) % hn]
                seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
                nx = dy / seg_len if seg_len > 0.001 else 0.0
                ny = -dx / seg_len if seg_len > 0.001 else -1.0
                disp = -abs(random.uniform(1.0, 3.5))
                h_sculpt.append((round(p1[0] + nx * disp, 2), round(p1[1] + ny * disp, 2)))
            sculpted_holes.append(h_sculpt)
            
        poly_sculpted = Polygon(sculpted_ext, sculpted_holes)
        if not poly_sculpted.is_valid:
            poly_sculpted = poly_sculpted.buffer(0)
            
        back_ext = []
        n_sc = len(sculpted_ext)
        for i, p in enumerate(sculpted_ext):
            var_d = side_depth + 6.0 * math.sin(i * 0.7) + random.uniform(-2.0, 2.0)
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
        
    # Load texture
    tex_img = Image.open(tex_path).convert('RGB')
    tex_w, tex_h = tex_img.size
    
    # Grid arrays (H, W) = (view_h, view_w)
    W, H = view_w, view_h
    
    # 2. RASTERIZE MASKS
    # Front mask
    front_mask_img = Image.new('L', (W, H), 0)
    draw_front = ImageDraw.Draw(front_mask_img)
    for part in processed_parts:
        draw_front.polygon(part['front_ext'], fill=255)
        for h in part['front_holes']:
            draw_front.polygon(h, fill=0)
            
    front_mask = np.array(front_mask_img, dtype=np.float32) / 255.0
    
    # Side walls mask and geometry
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
                    'is_hole': False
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
                        'is_hole': True
                    })
                    draw_side.polygon(pts, fill=255)
                    
    side_mask = np.array(side_mask_img, dtype=np.float32) / 255.0
    # Side walls exist where side_mask is on and front_mask is off
    pure_side_mask = np.clip(side_mask - front_mask, 0.0, 1.0)
    
    # 3. BUILD 3D HEIGHTFIELD H(y, x)
    # Front face convex cushion
    b28 = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(28)), dtype=np.float32) / 255.0
    b12 = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(12)), dtype=np.float32) / 255.0
    b4  = np.array(front_mask_img.filter(ImageFilter.GaussianBlur(4)),  dtype=np.float32) / 255.0
    
    # Base height of front face: 0.0 to 1.0
    H_front = (0.50 * b28 + 0.35 * b12 + 0.15 * b4) * front_mask
    # Scale to world height: stone thickness = 55 px
    H_world = H_front * 55.0
    
    # 4. SCULPT UNIQUE GEOLOGY INTO H_world (Кратеры, Горы, Борозды)
    box_min_x = min(p[0] for part in processed_parts for p in part['front_ext'])
    box_max_x = max(p[0] for part in processed_parts for p in part['front_ext'])
    box_min_y = min(p[1] for part in processed_parts for p in part['front_ext'])
    box_max_y = max(p[1] for part in processed_parts for p in part['front_ext'])
    
    archetype = (ord(char) * 7 + seed) % 4
    
    # Coordinate grid
    grid_y, grid_x = np.ogrid[:H, :W]
    
    if archetype == 0:
        # ARCHETYPE 0: IMPACT CRATER WITH CENTRAL PEAK (Коперник)
        cx = box_min_x + gw * random.uniform(0.35, 0.65)
        cy = box_min_y + gh * random.uniform(0.35, 0.65)
        cr = random.uniform(32.0, 48.0)
        
        dist_sq = (grid_x - cx)**2 + (grid_y - cy)**2
        dist = np.sqrt(dist_sq)
        
        # Deep bowl depression: drops by up to 24 px
        bowl = 24.0 * np.exp(-dist_sq / (2.0 * (cr * 0.65)**2))
        # Raised rim crest: rises by 12 px at distance cr
        rim = 14.0 * np.exp(-((dist - cr)**2) / (2.0 * (cr * 0.22)**2))
        # Central mountain peak: rises by 16 px at center
        peak = 18.0 * np.exp(-dist_sq / (2.0 * (cr * 0.18)**2))
        
        H_world += (rim + peak - bowl) * front_mask
        
        # Secondary medium crater
        cx2 = box_min_x + gw * random.uniform(0.20, 0.80)
        cy2 = box_min_y + gh * random.uniform(0.20, 0.80)
        cr2 = random.uniform(16.0, 24.0)
        dist_sq2 = (grid_x - cx2)**2 + (grid_y - cy2)**2
        dist2 = np.sqrt(dist_sq2)
        bowl2 = 14.0 * np.exp(-dist_sq2 / (2.0 * (cr2 * 0.65)**2))
        rim2 = 8.0 * np.exp(-((dist2 - cr2)**2) / (2.0 * (cr2 * 0.22)**2))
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
                cur_x += math.cos(ang) * random.uniform(18, 30)
                cur_y += math.sin(ang) * random.uniform(18, 30)
                pts.append((cur_x, cur_y))
                ang += random.uniform(-0.45, 0.45)
                
            rille_w = random.uniform(5.5, 9.0)
            # Draw rille into heightfield
            rille_mask = Image.new('L', (W, H), 0)
            ImageDraw.Draw(rille_mask).line(pts, fill=255, width=int(rille_w), joint='curve')
            rille_arr = np.array(rille_mask.filter(ImageFilter.GaussianBlur(1.8)), dtype=np.float32) / 255.0
            
            # Raised banks on both sides of the rille
            levee_mask = np.array(rille_mask.filter(ImageFilter.GaussianBlur(rille_w * 0.85)), dtype=np.float32) / 255.0
            levee = np.clip(levee_mask * 1.6 - rille_arr, 0.0, 1.0)
            
            H_world += (levee * 6.0 - rille_arr * 16.0) * front_mask
            
    elif archetype == 2:
        # ARCHETYPE 2: MOUNTAIN RIDGE MASSIF (Апеннины)
        for _ in range(random.randint(2, 3)):
            sx = random.uniform(box_min_x + 15, box_max_x - 15)
            sy = random.uniform(box_min_y + 15, box_max_y - 15)
            ang = random.uniform(-0.6, 0.6)
            pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(5, 8)):
                cur_x += math.cos(ang) * random.uniform(22, 38)
                cur_y += math.sin(ang) * random.uniform(22, 38)
                pts.append((cur_x, cur_y))
                ang += random.uniform(-0.30, 0.30)
                
            ridge_w = random.uniform(14.0, 22.0)
            ridge_img = Image.new('L', (W, H), 0)
            ImageDraw.Draw(ridge_img).line(pts, fill=255, width=int(ridge_w * 0.45), joint='curve')
            ridge_arr = np.array(ridge_img.filter(ImageFilter.GaussianBlur(ridge_w * 0.35)), dtype=np.float32) / 255.0
            
            # Massive mountain height: up to +22 px
            H_world += (ridge_arr * 22.0) * front_mask
            
    else:
        # ARCHETYPE 3: TECTONIC FAULT SCARPS (Уступы разломов / Прямая стена)
        for _ in range(random.randint(3, 4)):
            sx = random.uniform(box_min_x + 15, box_max_x - 15)
            sy = random.uniform(box_min_y + 15, box_max_y - 15)
            ang = random.uniform(0, math.pi * 2)
            dx = math.cos(ang); dy = math.sin(ang)
            # Fault step: terrain drops on one side of line
            # Signed distance to fault line
            sd = (grid_x - sx) * (-dy) + (grid_y - sy) * dx
            # Smooth step across 8 px
            step = 1.0 / (1.0 + np.exp(-sd / 3.0))
            H_world += (step * 14.0 - 7.0) * front_mask
            
    # Add micro-craters across the face (procedural height depressions with rims!)
    for _ in range(random.randint(18, 28)):
        mcx = random.uniform(box_min_x + 10, box_max_x - 10)
        mcy = random.uniform(box_min_y + 10, box_max_y - 10)
        mcr = random.uniform(3.5, 9.5)
        md_sq = (grid_x - mcx)**2 + (grid_y - mcy)**2
        md = np.sqrt(md_sq)
        mbowl = 6.0 * np.exp(-md_sq / (2.0 * (mcr * 0.65)**2))
        mrim = 3.5 * np.exp(-((md - mcr)**2) / (2.0 * (mcr * 0.25)**2))
        H_world += (mrim - mbowl) * front_mask
        
    # Micro rock grain from macro texture
    tex_lum = np.array(tex_img.convert('L').resize((W, H)), dtype=np.float32) / 255.0
    tex_grain = (tex_lum - 0.5) * 6.5
    H_world += tex_grain * front_mask
    
    # 5. COMPUTE 3D NORMALS FOR FRONT FACE
    dHy, dHx = np.gradient(H_world)
    normal_z = np.ones((H, W), dtype=np.float32)
    normal_x = -dHx
    normal_y = -dHy
    norm_len = np.sqrt(normal_x**2 + normal_y**2 + normal_z**2)
    norm_len = np.maximum(norm_len, 1e-5)
    normal_x /= norm_len
    normal_y /= norm_len
    normal_z /= norm_len
    
    # 6. PHYSICAL LIGHTING FOR FRONT FACE
    # Light direction: azimuth 225 deg (from top-left), elevation 42 deg
    # In screen coordinates: sun is at (-0.60, -0.65, 0.46)
    lx = -0.58
    ly = -0.66
    lz = 0.48
    l_mag = math.sqrt(lx**2 + ly**2 + lz**2)
    lx /= l_mag; ly /= l_mag; lz /= l_mag
    
    # Lambertian diffuse
    N_dot_L = normal_x * lx + normal_y * ly + normal_z * lz
    diffuse_front = np.clip(N_dot_L, 0.0, 1.0)
    
    # Blinn-Phong specular glints
    # View direction: towards screen V = (0, 0, 1)
    # Half-vector H = normalize(L + V)
    hx = lx; hy = ly; hz = lz + 1.0
    h_mag = math.sqrt(hx**2 + hy**2 + hz**2)
    hx /= h_mag; hy /= h_mag; hz /= h_mag
    
    N_dot_H = np.clip(normal_x * hx + normal_y * hy + normal_z * hz, 0.0, 1.0)
    specular_front = np.power(N_dot_H, 22.0) * 0.85
    
    # Ambient scatter: secondary earthshine/regolith scatter
    ambient = 0.28
    
    # Texture RGB array
    tex_rgb = np.array(tex_img.resize((W, H)), dtype=np.float32) / 255.0
    
    # Front shaded color
    solar_intensity = ambient + diffuse_front * 1.15
    front_rgb = np.clip(tex_rgb * solar_intensity[:, :, None] + specular_front[:, :, None] * 0.75, 0.0, 1.0)
    
    # 7. RENDER SIDE CLIFF WALLS ("Грань - это буква сбоку")
    # Clean, textured, volumetric rock cliff with strata and directional light!
    side_rgb = np.zeros((H, W, 3), dtype=np.float32)
    side_depth_map = np.zeros((H, W), dtype=np.float32)
    
    # Basalt strata perturbation on the side cliff
    strata_wave = 0.12 * np.sin(grid_y * 0.18 + grid_x * 0.08)
    cleavage_grain = ((tex_lum - 0.5) * 0.35)
    
    # Render side facets
    for f in side_facets:
        pts = f['pts']
        nx = f['nx']; ny = f['ny']
        
        # Facet normal in 3D: points outward horizontally (nx, ny) with slight upward/downward tilt
        # Depth component nz ~ 0.20
        fnx = nx * 0.95
        fny = ny * 0.95
        fnz = 0.25
        fn_mag = math.hypot(math.hypot(fnx, fny), fnz)
        fnx /= fn_mag; fny /= fn_mag; fnz /= fn_mag
        
        # Solar dot product
        f_dot_l = fnx * lx + fny * ly + fnz * lz
        
        # Shading:
        # If facing sun (top facets, upper-left cliffs): brilliant sunlit rock
        # If facing away: ambient space shadow with visible basalt texture (NOT pitch black!)
        if f_dot_l > 0.05:
            f_light = 0.40 + f_dot_l * 1.25
        else:
            # Ambient regolith bounce in shadow: 0.32
            f_light = 0.28 + max(0.0, f_dot_l) * 0.30
            
        f_mask_img = Image.new('L', (W, H), 0)
        ImageDraw.Draw(f_mask_img).polygon(pts, fill=255)
        f_arr = np.array(f_mask_img, dtype=np.float32) / 255.0
        
        # Modulate with strata and cleavage
        mod_light = np.clip(f_light + strata_wave + cleavage_grain, 0.15, 1.65)
        
        f_shaded = np.clip(tex_rgb * mod_light[:, :, None], 0.0, 1.0)
        
        # Blend into side_rgb
        mask_3d = f_arr[:, :, None] * pure_side_mask[:, :, None]
        side_rgb = side_rgb * (1.0 - mask_3d) + f_shaded * mask_3d
        
    # 8. COMPOSITE FINAL IMAGE
    # Combine side cliff and front face with anti-aliased edge
    final_rgb = np.zeros((H, W, 3), dtype=np.float32)
    
    # Side walls under front face
    final_rgb += side_rgb * pure_side_mask[:, :, None]
    
    # Front face on top
    final_rgb = final_rgb * (1.0 - front_mask[:, :, None]) + front_rgb * front_mask[:, :, None]
    
    # Full alpha mask
    full_mask = np.clip(front_mask + pure_side_mask, 0.0, 1.0)
    
    # Convert to 8-bit RGBA
    final_rgba = np.zeros((H, W, 4), dtype=np.uint8)
    final_rgba[:, :, :3] = (np.clip(final_rgb, 0.0, 1.0) * 255).astype(np.uint8)
    final_rgba[:, :, 3] = (np.clip(full_mask, 0.0, 1.0) * 255).astype(np.uint8)
    
    final_pil = Image.fromarray(final_rgba, mode='RGBA')
    
    # 9. ASSEMBLE HYBRID SVG (Crisp vector shadow + photorealistic 3D chiseled monolith)
    # Convert RGBA to base64 PNG
    import io
    png_buf = io.BytesIO()
    final_pil.save(png_buf, format='PNG', optimize=True)
    png_b64 = base64.b64encode(png_buf.getvalue()).decode('utf-8')
    
    # Vector ground shadow path
    compound_shadow = []
    for part in processed_parts:
        compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in part['front_ext']]))
        for h in part['front_holes']:
            compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in h]))
    shadow_path_data = " ".join(compound_shadow)
    
    # Scree boulders at footing
    footing_y = box_max_y - 8
    scree = []
    for _ in range(random.randint(12, 18)):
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
    
    # Layer 1: Vector Ground Shadow
    svg.append('  <!-- 1. Deep Monolithic Ground Shadow -->')
    svg.append(f'  <path d="{shadow_path_data}" fill="#020406" fill-opacity="0.75" filter="url(#ground-shadow-blur)" fill-rule="evenodd" />')
    
    # Layer 2: True 3D Photorealistic Sculptured Monolith
    svg.append('  <!-- 2. True 3D Sculptured Lunar Monolith -->')
    svg.append(f'  <image href="data:image/png;base64,{png_b64}" width="{W}" height="{H}" />')
    
    # Layer 3: Scree boulders at footing
    svg.append('  <!-- 3. Footing Scree / Basalt Boulders -->')
    svg.append('  <g id="scree-fragments">')
    for bx, by, br, b_pts in scree:
        svg.append(f'    <ellipse cx="{bx + br*0.3:.2f}" cy="{by + br*0.8:.2f}" rx="{br*1.2:.2f}" ry="{br*0.5:.2f}" fill="#020305" fill-opacity="0.75" filter="url(#scree-shadow)" />')
        b_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in b_pts)
        svg.append(f'    <polygon points="{b_str}" fill="#8892a0" stroke="#e2e8f5" stroke-width="0.7" />')
    svg.append('  </g>')
    
    svg.append('</svg>')
    return "\n".join(svg), W, H

if __name__ == '__main__':
    test_chars = ['А', 'Б', 'В', 'U']
    for ch in test_chars:
        code, vw, vh = render_true_3d_lunar_stone(ch, seed=7777)
        fname = f"test_ray_{ord(ch)}.svg"
        with open(fname, 'w', encoding='utf-8') as f:
            f.write(code)
        print(f"Generated {fname} ({vw}x{vh})")
