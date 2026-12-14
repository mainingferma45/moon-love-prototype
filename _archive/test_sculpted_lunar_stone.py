import os
import math
import random
import base64
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import generate_vector_stone_font as gvs

def create_sculpted_lunar_stone(
    char='А',
    font_path='fonts/Exo2-Black.ttf',
    tex_path='textures/lunar_macro_surface.jpg',
    seed=2026
):
    char_seed = (ord(char) * 1664525 + 1013904223 + seed) % 100000
    random.seed(char_seed)
    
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
    ext_angle = math.radians(56) # towards top-right (~2 o'clock)
    cos_a = math.cos(ext_angle)
    sin_a = math.sin(ext_angle)
    
    side_depth = 58.0
    dx_side = side_depth * cos_a
    dy_side = -side_depth * sin_a
    
    sh_dx = side_depth * 1.25
    sh_dy = side_depth * 1.55
    
    padding = 85.0
    view_w = int(gw + abs(dx_side) + abs(sh_dx) + padding * 2)
    view_h = int(gh + abs(dy_side) + abs(sh_dy) + padding * 2)
    
    offset_x = padding - min_x
    offset_y = padding + abs(dy_side) - min_y
    
    # Light direction: from top-left (azimuth 225 deg)
    lx, ly = -0.60, -0.80
    l_len = math.hypot(lx, ly)
    lx /= l_len; ly /= l_len
    
    # 1. SCULPT CONTOUR: Strong quarry shears (срезы под углом) & jagged rock fractures
    processed_parts = []
    for cp in clean_polys:
        ext_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in cp['exterior']]
        poly_raw = Polygon(ext_shifted)
        
        # Coarse simplification to get bold planar quarry facets (tolerance 7.0)
        simplified = poly_raw.simplify(7.0, preserve_topology=True)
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
            
            # Step size around 24px for rugged natural rock facets
            num_sub = max(1, int(round(seg_len / 24.0)))
            for s in range(num_sub):
                t = s / float(num_sub)
                bx = p1[0] + t * dx
                by = p1[1] + t * dy
                
                # Organic rock roughness
                disp = random.uniform(-2.5, 2.5)
                # Occasional corner quarry shear cut (срез)
                if s == 0 and (i % 2 == 0) and random.random() < 0.6:
                    disp = -random.uniform(5.0, 12.0)
                    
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
            
        # Back perimeter for 3D extrusion
        back_ext = []
        n_sc = len(sculpted_ext)
        for i, p in enumerate(sculpted_ext):
            var_d = side_depth + 6.0 * math.sin(i * 0.7) + random.uniform(-2.5, 2.5)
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
        
    with open(tex_path, 'rb') as f:
        tex_b64 = base64.b64encode(f.read()).decode('utf-8')
        
    # 2. BUILD SIDE CLIFF FACETS ("Грань - это буква сбоку")
    # Natural rock facets with continuous texture and realistic lighting.
    # NO WIREFRAME LINES, NO DASHED MESH LINES!
    side_facets = []
    
    for part in processed_parts:
        f_ext = part['front_ext']
        b_ext = part['back_ext']
        n = len(f_ext)
        
        for i in range(n):
            p0 = f_ext[i]
            p1 = f_ext[(i + 1) % n]
            b0 = b_ext[i]
            b1 = b_ext[(i + 1) % n]
            
            dx_seg = p1[0] - p0[0]
            dy_seg = p1[1] - p0[1]
            seg_len = math.hypot(dx_seg, dy_seg)
            if seg_len < 0.001: continue
            
            nx = dy_seg / seg_len
            ny = -dx_seg / seg_len
            
            vis = nx * dx_side + ny * dy_side
            if vis > 0.04:
                # Solar Lambertian illumination
                sun_dot = -(nx * lx + ny * ly)
                
                # Check if it's a top-facing plateau vs lateral cliff
                is_top = (ny < -0.50)
                
                # Shading model:
                # In space, direct sun creates blazing illumination.
                # Shadows receive diffuse bounce/earthshine, NOT pitch black!
                if is_top:
                    # Top plateau facing light
                    shade_color = "rgba(255, 255, 255, 0.45)"
                    rim_lit = True
                elif sun_dot > 0.10:
                    # Oblique sunlit rock facet
                    brightness = min(1.0, sun_dot)
                    shade_color = f"rgba(240, 245, 255, {0.15 + brightness * 0.40:.2f})"
                    rim_lit = False
                else:
                    # Shadowed rock cliff: semi-transparent dark shade (preserves rock texture beneath!)
                    shade_color = "rgba(12, 16, 26, 0.58)"
                    rim_lit = False
                    
                side_facets.append({
                    'pts': [p0, p1, b1, b0],
                    'depth': (p0[1] + p1[1] + b0[1] + b1[1]) / 4.0,
                    'shade_color': shade_color,
                    'is_top': is_top,
                    'rim_lit': rim_lit,
                    'b0': b0, 'b1': b1,
                    'p0': p0, 'p1': p1,
                    'sun_dot': sun_dot
                })
                
        # Inner hole facets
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
                    sun_dot = -(nx * lx + ny * ly)
                    if sun_dot > 0.15:
                        shade_color = "rgba(240, 245, 255, 0.35)"
                    else:
                        shade_color = "rgba(12, 16, 26, 0.65)"
                    side_facets.append({
                        'pts': [p0, p1, b1, b0],
                        'depth': (p0[1] + p1[1]) / 2.0,
                        'shade_color': shade_color,
                        'is_top': False,
                        'rim_lit': False,
                        'b0': b0, 'b1': b1,
                        'p0': p0, 'p1': p1,
                        'sun_dot': sun_dot
                    })
                    
    side_facets.sort(key=lambda f: f['depth'])
    
    # 3. UNIQUE GEOLOGY PER LETTER (Кратеры, горы, борозды)
    box_min_x = min(p[0] for part in processed_parts for p in part['front_ext'])
    box_max_x = max(p[0] for part in processed_parts for p in part['front_ext'])
    box_min_y = min(p[1] for part in processed_parts for p in part['front_ext'])
    box_max_y = max(p[1] for part in processed_parts for p in part['front_ext'])
    footing_y = box_max_y - 8
    
    archetype = (ord(char) * 7 + seed) % 4
    
    # We will generate heightmap elements:
    # 0: Major Impact Crater with central mountain peak (Коперник)
    # 1: Lunar Rille / Canyon (Борозда Хэдли)
    # 2: Mountain Ridge Massif (Апеннины)
    # 3: Tectonic Fault Scarp & Graben (Прямая стена / Уступ)
    major_craters = []
    lunar_rilles = []
    mountain_massifs = []
    fault_scarps = []
    
    if archetype == 0:
        # ARCHETYPE 0: IMPACT CRATER WITH CENTRAL PEAK
        cx = box_min_x + gw * random.uniform(0.35, 0.65)
        cy = box_min_y + gh * random.uniform(0.35, 0.65)
        cr = random.uniform(28.0, 42.0)
        major_craters.append({
            'cx': cx, 'cy': cy, 'r': cr,
            'has_peak': True
        })
        # 1 secondary crater
        cx2 = box_min_x + gw * random.uniform(0.20, 0.80)
        cy2 = box_min_y + gh * random.uniform(0.20, 0.80)
        cr2 = random.uniform(14.0, 20.0)
        major_craters.append({
            'cx': cx2, 'cy': cy2, 'r': cr2,
            'has_peak': False
        })
    elif archetype == 1:
        # ARCHETYPE 1: LUNAR RILLES (Борозды)
        for _ in range(random.randint(2, 3)):
            sx = random.uniform(box_min_x + 10, box_max_x - 10)
            sy = random.uniform(box_min_y + 10, box_max_y - 10)
            ang = random.uniform(0, math.pi * 2)
            pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(5, 8)):
                cur_x += math.cos(ang) * random.uniform(18, 32)
                cur_y += math.sin(ang) * random.uniform(18, 32)
                pts.append((cur_x, cur_y))
                ang += random.uniform(-0.50, 0.50)
            lunar_rilles.append({
                'pts': pts,
                'width': random.uniform(5.0, 8.0)
            })
    elif archetype == 2:
        # ARCHETYPE 2: MOUNTAIN RIDGE MASSIF (Выпуклые горы)
        for _ in range(random.randint(2, 3)):
            sx = random.uniform(box_min_x + 15, box_max_x - 15)
            sy = random.uniform(box_min_y + 15, box_max_y - 15)
            ang = random.uniform(-0.6, 0.6)
            pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(4, 7)):
                cur_x += math.cos(ang) * random.uniform(24, 42)
                cur_y += math.sin(ang) * random.uniform(24, 42)
                pts.append((cur_x, cur_y))
                ang += random.uniform(-0.30, 0.30)
            mountain_massifs.append({
                'pts': pts,
                'width': random.uniform(12.0, 20.0)
            })
    else:
        # ARCHETYPE 3: TECTONIC FAULT SCARPS (Уступы разломов)
        for _ in range(random.randint(3, 4)):
            sx = random.uniform(box_min_x + 15, box_max_x - 15)
            sy = random.uniform(box_min_y + 15, box_max_y - 15)
            ang = random.uniform(0, math.pi * 2)
            pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(4, 6)):
                cur_x += math.cos(ang) * random.uniform(20, 36)
                cur_y += math.sin(ang) * random.uniform(20, 36)
                pts.append((cur_x, cur_y))
                ang += random.uniform(-0.25, 0.25)
            fault_scarps.append(pts)
            
    # Compound SVG paths
    compound_front = []
    compound_shadow = []
    for part in processed_parts:
        compound_front.append(gvs.ring_to_svg_path(part['front_ext']))
        for h in part['front_holes']:
            compound_front.append(gvs.ring_to_svg_path(h))
            
        compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in part['front_ext']]))
        for h in part['front_holes']:
            compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in h]))
            
    front_path_data = " ".join(compound_front)
    shadow_path_data = " ".join(compound_shadow)
    
    # Sunlit rim highlight segments on front face
    sunlit_rim_segments = []
    for part in processed_parts:
        ext = part['front_ext']
        en = len(ext)
        for i in range(en):
            p0 = ext[i]; p1 = ext[(i + 1) % en]
            dx_seg = p1[0] - p0[0]; dy_seg = p1[1] - p0[1]
            seg_len = math.hypot(dx_seg, dy_seg)
            if seg_len < 0.001: continue
            nx = dy_seg / seg_len; ny = -dx_seg / seg_len
            dot_l = -(nx * lx + ny * ly)
            if dot_l > 0.10 and p0[1] < footing_y and p1[1] < footing_y:
                sunlit_rim_segments.append((p0, p1, dot_l))
                
    # Scree boulders at footing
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
        
    pat_id = f"lunar-pat-{ord(char)}-{seed}"
    clip_id = f"clip-front-{ord(char)}-{seed}"
    emboss_filter_id = f"super-relief-{ord(char)}-{seed}"
    cliff_filter_id = f"cliff-relief-{ord(char)}-{seed}"
    
    svg = []
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_w} {view_h}" width="{view_w}" height="{view_h}">')
    svg.append('  <defs>')
    
    # 1. Filters
    svg.append('    <filter id="shadow-blur" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="12" />')
    svg.append('    </filter>')
    svg.append('    <filter id="scree-shadow" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="3.0" />')
    svg.append('    </filter>')
    svg.append('    <filter id="soft-blur" x="-20%" y="-20%" width="140%" height="140%">')
    svg.append('      <feGaussianBlur stdDeviation="3.5" />')
    svg.append('    </filter>')
    svg.append('    <filter id="crater-blur" x="-20%" y="-20%" width="140%" height="140%">')
    svg.append('      <feGaussianBlur stdDeviation="2.0" />')
    svg.append('    </filter>')
    
    # 2. Lunar basalt rock texture pattern
    svg.append(f'    <pattern id="{pat_id}" patternUnits="userSpaceOnUse" width="800" height="800">')
    svg.append(f'      <image href="data:image/jpeg;base64,{tex_b64}" width="800" height="800" preserveAspectRatio="none" />')
    svg.append('    </pattern>')
    
    # 3. HIGH-POWER RELIEF FILTER FOR FRONT FACE
    # Generates bold 3D chiseled mass with high surfaceScale and dual-tier slope
    svg.append(f'    <filter id="{emboss_filter_id}" x="-20%" y="-20%" width="140%" height="140%">')
    # Macro dome / pillow slope: 18px radius creates a deeply convex stone body!
    svg.append('      <feGaussianBlur in="SourceAlpha" stdDeviation="16" result="deepDome" />')
    # Chiseled bevel facet: 5.5px radius creates sharp chiseled edge slope
    svg.append('      <feGaussianBlur in="SourceAlpha" stdDeviation="5.5" result="sharpBevel" />')
    # Micro rock elevation map from image luminance
    svg.append('      <feColorMatrix in="SourceGraphic" type="luminanceToAlpha" result="microLuminance" />')
    svg.append('      <feGaussianBlur in="microLuminance" stdDeviation="0.75" result="microRelief" />')
    
    # Composite heightmap: 50% deep dome + 40% sharp bevel + 60% micro relief
    svg.append('      <feComposite in="deepDome" in2="sharpBevel" operator="arithmetic" k1="0" k2="0.55" k3="0.45" k4="0" result="macroHeight" />')
    svg.append('      <feComposite in="macroHeight" in2="microRelief" operator="arithmetic" k1="0" k2="0.80" k3="0.60" k4="0" result="totalHeight" />')
    
    # Diffuse lighting (surfaceScale=28 gives powerful 3D chiseled stone depth!)
    svg.append('      <feDiffuseLighting in="totalHeight" surfaceScale="28" diffuseConstant="1.65" lighting-color="#ffffff" result="sunDiffuse">')
    svg.append('        <feDistantLight azimuth="225" elevation="42" />')
    svg.append('      </feDiffuseLighting>')
    # Specular glints on razor crests
    svg.append('      <feSpecularLighting in="totalHeight" surfaceScale="16" specularConstant="0.85" specularExponent="14" lighting-color="#ffffff" result="sunSpecular">')
    svg.append('        <feDistantLight azimuth="225" elevation="46" />')
    svg.append('      </feSpecularLighting>')
    # Composite with lunar rock texture
    svg.append('      <feComposite in="SourceGraphic" in2="sunDiffuse" operator="arithmetic" k1="1.35" k2="0.15" k3="0" k4="0" result="litRock" />')
    svg.append('      <feComposite in="litRock" in2="sunSpecular" operator="arithmetic" k1="0" k2="1.0" k3="0.80" k4="0" result="chiseledStone" />')
    svg.append('      <feComposite in="chiseledStone" in2="SourceAlpha" operator="in" />')
    svg.append('    </filter>')
    
    # 4. SIDE CLIFF FILTER: Gives the lateral rock wall natural rocky roughness & depth!
    svg.append(f'    <filter id="{cliff_filter_id}" x="-20%" y="-20%" width="140%" height="140%">')
    svg.append('      <feColorMatrix in="SourceGraphic" type="luminanceToAlpha" result="cliffLum" />')
    svg.append('      <feGaussianBlur in="cliffLum" stdDeviation="0.80" result="cliffRelief" />')
    svg.append('      <feDiffuseLighting in="cliffRelief" surfaceScale="18" diffuseConstant="1.45" lighting-color="#ffffff" result="cliffLit">')
    svg.append('        <feDistantLight azimuth="225" elevation="45" />')
    svg.append('      </feDiffuseLighting>')
    svg.append('      <feComposite in="SourceGraphic" in2="cliffLit" operator="arithmetic" k1="1.20" k2="0.20" k3="0" k4="0" result="litCliff" />')
    svg.append('      <feComposite in="litCliff" in2="SourceAlpha" operator="in" />')
    svg.append('    </filter>')
    
    # 5. Solar falloff gradient across the monolith
    svg.append('    <linearGradient id="solar-wash" x1="10%" y1="0%" x2="90%" y2="100%">')
    svg.append('      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.32" />')
    svg.append('      <stop offset="50%" stop-color="#c8d4e8" stop-opacity="0.04" />')
    svg.append('      <stop offset="100%" stop-color="#060910" stop-opacity="0.48" />')
    svg.append('    </linearGradient>')
    
    svg.append(f'    <clipPath id="{clip_id}">')
    svg.append(f'      <path d="{front_path_data}" fill-rule="evenodd" />')
    svg.append('    </clipPath>')
    svg.append('  </defs>')
    
    # LAYER 1: Deep Ground Shadow
    svg.append('  <!-- 1. Deep Monolithic Ground Shadow -->')
    svg.append(f'  <path d="{shadow_path_data}" fill="#020407" fill-opacity="0.72" filter="url(#shadow-blur)" fill-rule="evenodd" />')
    
    # LAYER 2: VOLUMETRIC SIDE CLIFF WALLS ("Грань - это буква сбоку")
    # Natural rock cliff with basalt texture, relief filter, and directional lighting.
    # NO CAD WIREFRAME LINES!
    svg.append('  <!-- 2. Volumetric Mountain Cliff Walls (Буква сбоку) -->')
    svg.append(f'  <g id="side-cliff-walls" filter="url(#{cliff_filter_id})">')
    for f in side_facets:
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in f['pts'])
        # Basalt rock texture
        svg.append(f'    <polygon points="{pts_str}" fill="url(#{pat_id})" />')
        # Directional solar glaze
        svg.append(f'    <polygon points="{pts_str}" fill="{f["shade_color"]}" />')
    svg.append('  </g>')
    
    # Top plateau sunlit highlights
    for f in side_facets:
        if f['is_top']:
            b0 = f['b0']; b1 = f['b1']
            svg.append(f'  <line x1="{b0[0]:.2f}" y1="{b0[1]:.2f}" x2="{b1[0]:.2f}" y2="{b1[1]:.2f}" stroke="#ffffff" stroke-width="1.8" stroke-opacity="0.85" />')
            
    # LAYER 3: 3D FRONT FACE (Heavy Embossed Relief)
    svg.append('  <!-- 3. Heavy 3D Embossed Front Face -->')
    svg.append(f'  <path d="{front_path_data}" fill="url(#{pat_id})" filter="url(#{emboss_filter_id})" fill-rule="evenodd" />')
    svg.append(f'  <path d="{front_path_data}" fill="url(#solar-wash)" fill-rule="evenodd" />')
    
    # LAYER 4: GEOLOGICAL FEATURES (Кратеры, Горы, Борозды)
    # Rendered with natural crescent shadows, terraced rock, and sunlit rim crests!
    svg.append('  <!-- 4. Geological Features (Кратеры, Горы, Борозды) -->')
    svg.append(f'  <g clip-path="url(#{clip_id})">')
    
    # Major Craters: Real impact morphology (outer ejecta, shadowed bowl, sunlit inner wall, central peak)
    for c in major_craters:
        cx = c['cx']; cy = c['cy']; cr = c['r']
        
        # 1. Outer raised rim halo (soft sunlit ring around crater)
        svg.append(f'    <circle cx="{cx - cr*0.12:.2f}" cy="{cy - cr*0.12:.2f}" r="{cr*1.25:.2f}" fill="none" stroke="#ffffff" stroke-width="{cr*0.35:.1f}" stroke-opacity="0.25" filter="url(#crater-blur)" />')
        
        # 2. Crater Bowl depression (deep shadow on the sunward side!)
        # Sun comes from (-0.6, -0.8). Therefore the sunward rim casts shadow INTO the bowl towards lower-right!
        svg.append(f'    <ellipse cx="{cx + cr*0.15:.2f}" cy="{cy + cr*0.20:.2f}" rx="{cr*0.95:.2f}" ry="{cr*0.85:.2f}" fill="#04060a" fill-opacity="0.88" />')
        
        # 3. Illuminated far inner wall (opposite to sun, facing top-left):
        # Catches direct blinding solar light!
        svg.append(f'    <ellipse cx="{cx + cr*0.25:.2f}" cy="{cy + cr*0.32:.2f}" rx="{cr*0.65:.2f}" ry="{cr*0.50:.2f}" fill="#d8e2f0" fill-opacity="0.45" filter="url(#crater-blur)" />')
        
        # 4. Deep crater floor
        svg.append(f'    <ellipse cx="{cx + cr*0.10:.2f}" cy="{cy + cr*0.15:.2f}" rx="{cr*0.48:.2f}" ry="{cr*0.40:.2f}" fill="#06080e" fill-opacity="0.95" />')
        
        # 5. Sunlit Rim Crest (Upper-left crescent catches direct blazing sunlight)
        svg.append(f'    <path d="M {cx - cr*0.85:.2f},{cy + cr*0.25:.2f} A {cr:.2f} {cr:.2f} 0 0 1 {cx + cr*0.35:.2f},{cy - cr*0.85:.2f}" fill="none" stroke="#ffffff" stroke-width="{max(2.5, cr*0.12):.1f}" stroke-opacity="0.95" stroke-linecap="round" />')
        
        # 6. Central Mountain Peak (Коперник style central peak)
        if c['has_peak']:
            pr = cr * 0.24
            # Peak shadow towards bottom-right
            svg.append(f'    <ellipse cx="{cx + pr*0.6:.2f}" cy="{cy + pr*0.7:.2f}" rx="{pr*1.2:.2f}" ry="{pr*0.7:.2f}" fill="#020306" fill-opacity="0.95" />')
            # Peak sunlit summit facing top-left
            svg.append(f'    <ellipse cx="{cx - pr*0.2:.2f}" cy="{cy - pr*0.3:.2f}" rx="{pr*0.8:.2f}" ry="{pr*0.5:.2f}" fill="#ffffff" fill-opacity="0.95" />')
            
    # Mountain Massifs: Bold volumetric ridges with sunlit peaks and deep leeward shadows
    for massif in mountain_massifs:
        pts = massif['pts']
        w = massif['width']
        # Deep cast shadow on bottom-right flank
        pts_sh = " ".join(f"{p[0] + w*0.35:.2f},{p[1] + w*0.45:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_sh}" fill="none" stroke="#04060a" stroke-width="{w*1.1:.1f}" stroke-opacity="0.75" stroke-linecap="round" stroke-linejoin="round" filter="url(#soft-blur)" />')
        # Sunward mountain slope (top-left flank)
        pts_slope = " ".join(f"{p[0] - w*0.20:.2f},{p[1] - w*0.25:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_slope}" fill="none" stroke="#e0e8f5" stroke-width="{w*0.85:.1f}" stroke-opacity="0.55" stroke-linecap="round" stroke-linejoin="round" filter="url(#soft-blur)" />')
        # Razor mountain ridge crest (blazing sunlit spine)
        pts_crest = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_crest}" fill="none" stroke="#ffffff" stroke-width="{max(2.2, w*0.28):.1f}" stroke-opacity="0.95" stroke-linecap="round" stroke-linejoin="round" />')
        
    # Lunar Rilles: Deep meandering canyons with sunlit lip and shadowed trench
    for rille in lunar_rilles:
        pts = rille['pts']
        w = rille['width']
        # Deep canyon trench
        pts_trench = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_trench}" fill="none" stroke="#030408" stroke-width="{w:.1f}" stroke-linecap="round" stroke-linejoin="round" />')
        # Sunlit canyon rim (top-left lip catches light)
        pts_lip = " ".join(f"{p[0] - w*0.40:.2f},{p[1] - w*0.45:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_lip}" fill="none" stroke="#ffffff" stroke-width="{w*0.45:.1f}" stroke-opacity="0.92" stroke-linecap="round" stroke-linejoin="round" />')
        
    # Fault Scarps: Stepped tectonic rock cliffs
    for scarp_pts in fault_scarps:
        # Shadowed step
        pts_sh = " ".join(f"{p[0] + 2.0:.2f},{p[1] + 2.5:.2f}" for p in scarp_pts)
        svg.append(f'    <polyline points="{pts_sh}" fill="none" stroke="#040508" stroke-width="4.2" stroke-opacity="0.80" stroke-linecap="round" stroke-linejoin="round" />')
        # Sunlit cliff edge
        pts_edge = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in scarp_pts)
        svg.append(f'    <polyline points="{pts_edge}" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-opacity="0.95" stroke-linecap="round" stroke-linejoin="round" />')
        
    svg.append('  </g>')
    
    # LAYER 5: Sunlit Monolith Edge Highlight (Sunward edges only)
    svg.append('  <!-- 5. Sunlit Outer Rim (Top/Left edges only) -->')
    for p0, p1, dot_l in sunlit_rim_segments:
        op = 0.65 + dot_l * 0.35
        w_px = 1.6 + dot_l * 1.2
        svg.append(f'  <line x1="{p0[0]:.2f}" y1="{p0[1]:.2f}" x2="{p1[0]:.2f}" y2="{p1[1]:.2f}" stroke="#ffffff" stroke-width="{w_px:.1f}" stroke-opacity="{op:.2f}" stroke-linecap="round" />')
        
    # LAYER 6: Regolith Scree Fragments at Footing
    svg.append('  <!-- 6. Footing Scree / Basalt Boulders -->')
    svg.append('  <g id="scree-fragments">')
    for bx, by, br, b_pts in scree:
        svg.append(f'    <ellipse cx="{bx + br*0.3:.2f}" cy="{by + br*0.8:.2f}" rx="{br*1.2:.2f}" ry="{br*0.5:.2f}" fill="#020305" fill-opacity="0.75" filter="url(#scree-shadow)" />')
        b_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in b_pts)
        svg.append(f'    <polygon points="{b_str}" fill="url(#{pat_id})" stroke="#e2e8f5" stroke-width="0.7" />')
    svg.append('  </g>')
    
    svg.append('</svg>')
    return "\n".join(svg), view_w, view_h

if __name__ == '__main__':
    test_chars = ['А', 'Б', 'В', 'U']
    for ch in test_chars:
        code, vw, vh = create_sculpted_lunar_stone(ch, seed=4567)
        fname = f"test_sculpted_{ord(ch)}.svg"
        with open(fname, 'w', encoding='utf-8') as f:
            f.write(code)
        print(f"Generated {fname} ({vw}x{vh})")
