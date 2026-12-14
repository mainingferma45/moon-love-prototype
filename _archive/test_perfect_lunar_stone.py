import os
import math
import random
import base64
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import generate_vector_stone_font as gvs

def create_perfect_lunar_stone(
    char='А',
    font_path='fonts/Exo2-Black.ttf',
    tex_path='textures/lunar_macro_surface.jpg',
    seed=2026
):
    """
    Generates a true 3D lunar monolithic stone letter.
    Features:
    1. Realistic Mountain & Crater Topography (больше выпуклостей: горы, кратеры, борозды).
       - Mountains: raised volumetric massifs with sunlit slopes and shadow falloff.
       - Craters: deep impact bowls with raised rims, stepped terraces, and central mountain peaks.
       - Rilles (борозды): deep meandering lunar canyons.
       - Unique geological archetype per letter!
    2. Redesigned Side Walls ("Грань - это буква сбоку").
       - Massive monolithic rock cliff (depth 65px).
       - Continuous rock face with basalt strata and vertical fracture joints (no CAD wireframe!).
       - Natural planar shear cuts (срезы) and quarry steps.
       - Realistic deep space shadow and blazing solar wash.
    """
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
    ext_angle = math.radians(58) # direction towards top-right (~2 o'clock)
    cos_a = math.cos(ext_angle)
    sin_a = math.sin(ext_angle)
    
    side_depth = 64.0
    dx_side = side_depth * cos_a
    dy_side = -side_depth * sin_a
    
    sh_dx = side_depth * 1.35
    sh_dy = side_depth * 1.65
    
    padding = 90.0
    view_w = int(gw + abs(dx_side) + abs(sh_dx) + padding * 2)
    view_h = int(gh + abs(dy_side) + abs(sh_dy) + padding * 2)
    
    offset_x = padding - min_x
    offset_y = padding + abs(dy_side) - min_y
    
    # Sun light vector (-0.58, -0.81) from upper-left
    lx, ly = -0.58, -0.81
    l_len = math.hypot(lx, ly)
    lx /= l_len; ly /= l_len
    
    # 1. Simplify outer contour into BOLD, MONOLITHIC QUARRY FACES (tolerance 8.5)
    # This creates real stone slabs and sheared cuts (срезы), not tiny polygon strips!
    processed_parts = []
    
    for cp in clean_polys:
        ext_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in cp['exterior']]
        poly_raw = Polygon(ext_shifted)
        
        # Simplify to get bold stone planes
        simplified = poly_raw.simplify(8.5, preserve_topology=True)
        raw_pts = list(simplified.exterior.coords)[:-1]
        
        # Subdivide slightly so long edges have organic rock fracturing
        sculpted_ext = []
        n_raw = len(raw_pts)
        for i in range(n_raw):
            p1 = raw_pts[i]
            p2 = raw_pts[(i + 1) % n_raw]
            seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
            nx = dy / seg_len if seg_len > 0.001 else 0.0
            ny = -dx / seg_len if seg_len > 0.001 else -1.0
            
            num_sub = max(1, int(round(seg_len / 32.0)))
            for s in range(num_sub):
                t = s / float(num_sub)
                bx = p1[0] + t * dx
                by = p1[1] + t * dy
                
                # Organic rock displacement
                disp = random.uniform(-3.5, 3.5)
                # Corner shear cut ("срез")
                if s == 0 and (i % 3 == 0) and random.random() < 0.5:
                    disp = -random.uniform(6.0, 14.0)
                    
                sculpted_ext.append((round(bx + nx * disp, 2), round(by + ny * disp, 2)))
                
        # Holes
        sculpted_holes = []
        for hole in cp['interiors']:
            h_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in hole]
            h_poly = Polygon(h_shifted).simplify(7.0, preserve_topology=True)
            h_raw = list(h_poly.exterior.coords)[:-1]
            h_sculpt = []
            hn = len(h_raw)
            for i in range(hn):
                p1 = h_raw[i]; p2 = h_raw[(i + 1) % hn]
                seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                dx = p2[0] - p1[0]; dy = p2[1] - p1[1]
                nx = dy / seg_len if seg_len > 0.001 else 0.0
                ny = -dx / seg_len if seg_len > 0.001 else -1.0
                disp = -abs(random.uniform(1.0, 4.0))
                h_sculpt.append((round(p1[0] + nx * disp, 2), round(p1[1] + ny * disp, 2)))
            sculpted_holes.append(h_sculpt)
            
        poly_sculpted = Polygon(sculpted_ext, sculpted_holes)
        if not poly_sculpted.is_valid:
            poly_sculpted = poly_sculpted.buffer(0)
            
        # Back perimeter for side cliff wall
        back_ext = []
        n_sc = len(sculpted_ext)
        for i, p in enumerate(sculpted_ext):
            var_d = side_depth + 8.0 * math.sin(i * 0.5) + random.uniform(-3, 3)
            bx = p[0] + var_d * cos_a
            by = p[1] - var_d * sin_a
            back_ext.append((round(bx, 2), round(by, 2)))
            
        back_holes = []
        for h in sculpted_holes:
            bh = []
            for p in h:
                d = side_depth * 0.85
                bh.append((round(p[0] + d * cos_a, 2), round(p[1] - d * sin_a, 2)))
            back_holes.append(bh)
            
        processed_parts.append({
            'front_ext': sculpted_ext,
            'front_holes': sculpted_holes,
            'back_ext': back_ext,
            'back_holes': back_holes,
            'poly': poly_sculpted
        })
        
    # Read texture base64
    with open(tex_path, 'rb') as f:
        tex_b64 = base64.b64encode(f.read()).decode('utf-8')
        
    # 2. BUILD SIDE CLIFF WALLS ("Грань - это буква сбоку")
    # Clean continuous planar rock walls without synthetic polygon lines
    side_walls = []
    side_strata_lines = []
    side_cleavage_fissures = []
    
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
            
            # Visibility test with extrusion direction
            vis = nx * dx_side + ny * dy_side
            if vis > 0.04:
                # Lambertian solar lighting:
                sun_intensity = -nx * 0.55 - ny * 0.82
                is_top = (ny < -0.45)
                
                if sun_intensity > 0.08:
                    brightness = min(1.0, sun_intensity)
                    shade_rgba = f"rgba(255, 255, 255, {0.20 + brightness * 0.52:.2f})"
                else:
                    shade_rgba = "rgba(6, 8, 14, 0.86)"
                    
                side_walls.append({
                    'pts': [p0, p1, b1, b0],
                    'depth': (p0[1] + p1[1] + b0[1] + b1[1]) / 4.0,
                    'shade_rgba': shade_rgba,
                    'is_top': is_top,
                    'b0': b0, 'b1': b1,
                    'p0': p0, 'p1': p1
                })
                
                # Geological basalt strata lines on side walls (NO CAD mesh lines!)
                if not is_top and seg_len > 18:
                    for frac in [0.38, 0.70]:
                        s0 = (p0[0] + (b0[0] - p0[0]) * frac, p0[1] + (b0[1] - p0[1]) * frac)
                        s1 = (p1[0] + (b1[0] - p1[0]) * frac, p1[1] + (b1[1] - p1[1]) * frac)
                        side_strata_lines.append((s0, s1))
                        
                # Vertical rock cleavage fractures on wide cliffs
                if not is_top and (i % 3 == 0) and seg_len > 24:
                    mp = ((p0[0] + p1[0])/2.0, (p0[1] + p1[1])/2.0)
                    mb = ((b0[0] + b1[0])/2.0, (b0[1] + b1[1])/2.0)
                    side_cleavage_fissures.append((mp, mb))
                    
        # Inner holes side walls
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
                    dot_l = nx * lx + ny * ly
                    if dot_l > 0.15:
                        shade_rgba = "rgba(225, 235, 250, 0.42)"
                    else:
                        shade_rgba = "rgba(10, 12, 18, 0.88)"
                    side_walls.append({
                        'pts': [p0, p1, b1, b0],
                        'depth': (p0[1] + p1[1]) / 2.0,
                        'shade_rgba': shade_rgba,
                        'is_top': False,
                        'b0': b0, 'b1': b1,
                        'p0': p0, 'p1': p1
                    })
                    
    side_walls.sort(key=lambda f: f['depth'])
    
    # 3. UNIQUE LUNAR GEOLOGY PER LETTER (Кратеры, горы, борозды)
    box_min_x = min(p[0] for part in processed_parts for p in part['front_ext'])
    box_max_x = max(p[0] for part in processed_parts for p in part['front_ext'])
    box_min_y = min(p[1] for part in processed_parts for p in part['front_ext'])
    box_max_y = max(p[1] for part in processed_parts for p in part['front_ext'])
    footing_y = box_max_y - 8
    
    # Deterministic geological archetype based on character code
    # 0: Major Impact Crater with central peak (Коперник)
    # 1: Lunar Rille / Canyon system (Борозды)
    # 2: Mountain Ridge massif (Горный массив / Апеннины)
    # 3: Tectonic Fault Scarps & Graben (Уступы и разломы)
    archetype = (ord(char) * 7 + seed) % 4
    
    major_craters = []
    lunar_rilles = []
    mountain_massifs = []
    fault_scarps = []
    micro_craters = []
    
    # Background micro-craters across the face
    for _ in range(random.randint(14, 22)):
        cx = random.uniform(box_min_x + 14, box_max_x - 14)
        cy = random.uniform(box_min_y + 14, box_max_y - 14)
        cr = random.uniform(3.5, 9.0)
        micro_craters.append((cx, cy, cr))
        
    if archetype == 0:
        # ARCHETYPE 0: PROMINENT IMPACT CRATER WITH CENTRAL PEAK & SUNLIT RIM
        # A massive impact crater biting into the stone!
        cx = box_min_x + gw * random.uniform(0.35, 0.65)
        cy = box_min_y + gh * random.uniform(0.30, 0.70)
        cr = random.uniform(28.0, 44.0) # Huge crater!
        
        rays = []
        for _ in range(random.randint(6, 10)):
            ang = random.uniform(0, math.pi * 2)
            r_len = cr * random.uniform(1.8, 3.5)
            rays.append((cx + math.cos(ang) * cr * 0.9, cy + math.sin(ang) * cr * 0.9,
                         cx + math.cos(ang) * r_len, cy + math.sin(ang) * r_len))
        major_craters.append({
            'cx': cx, 'cy': cy, 'r': cr,
            'has_peak': True,
            'rays': rays
        })
        # Plus 1-2 medium craters
        for _ in range(random.randint(1, 2)):
            cx2 = random.uniform(box_min_x + 15, box_max_x - 15)
            cy2 = random.uniform(box_min_y + 15, box_max_y - 15)
            cr2 = random.uniform(14.0, 20.0)
            major_craters.append({
                'cx': cx2, 'cy': cy2, 'r': cr2,
                'has_peak': False,
                'rays': []
            })
            
    elif archetype == 1:
        # ARCHETYPE 1: LUNAR RILLES / CANYONS (Борозды)
        # Deep winding rilles (борозды) carving across the stone
        for _ in range(random.randint(2, 4)):
            sx = random.uniform(box_min_x + 10, box_max_x - 10)
            sy = random.uniform(box_min_y + 10, box_max_y - 10)
            ang = random.uniform(0, math.pi * 2)
            pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(5, 8)):
                cur_x += math.cos(ang) * random.uniform(18, 36)
                cur_y += math.sin(ang) * random.uniform(18, 36)
                pts.append((cur_x, cur_y))
                ang += random.uniform(-0.55, 0.55)
            lunar_rilles.append({
                'pts': pts,
                'width': random.uniform(4.0, 7.0)
            })
            
    elif archetype == 2:
        # ARCHETYPE 2: MOUNTAIN RIDGE MASSIF (Горный массив / выпуклые горы)
        for _ in range(random.randint(2, 3)):
            sx = random.uniform(box_min_x + 15, box_max_x - 15)
            sy = random.uniform(box_min_y + 15, box_max_y - 15)
            ang = random.uniform(-0.6, 0.6)
            pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(4, 7)):
                cur_x += math.cos(ang) * random.uniform(24, 46)
                cur_y += math.sin(ang) * random.uniform(24, 46)
                pts.append((cur_x, cur_y))
                ang += random.uniform(-0.35, 0.35)
            mountain_massifs.append({
                'pts': pts,
                'width': random.uniform(8.0, 14.0)
            })
            
    else:
        # ARCHETYPE 3: TECTONIC FAULT SCARPS & GRABEN (Уступы разломов)
        for _ in range(random.randint(3, 5)):
            sx = random.uniform(box_min_x + 15, box_max_x - 15)
            sy = random.uniform(box_min_y + 15, box_max_y - 15)
            ang = random.uniform(0, math.pi * 2)
            pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(4, 7)):
                cur_x += math.cos(ang) * random.uniform(16, 32)
                cur_y += math.sin(ang) * random.uniform(16, 32)
                pts.append((cur_x, cur_y))
                ang += random.uniform(-0.30, 0.30)
            fault_scarps.append(pts)
            
    # Scree boulders at footing
    scree = []
    for _ in range(random.randint(14, 22)):
        bx = random.uniform(box_min_x - 16, box_max_x + 16)
        by = footing_y + random.uniform(-6, 26)
        br = random.uniform(3.5, 9.5)
        pts = []
        for i in range(5):
            a = (i / 5.0) * math.pi * 2
            pts.append((bx + br * math.cos(a) * random.uniform(0.7, 1.3),
                        by + br * math.sin(a) * random.uniform(0.7, 1.3)))
        scree.append((bx, by, br, pts))
        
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
    
    # Sunlit front rim segments (only segments facing top-left get white rim highlight!)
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
            dot_l = nx * lx + ny * ly
            if dot_l > 0.08 and p0[1] < footing_y and p1[1] < footing_y:
                sunlit_rim_segments.append((p0, p1, dot_l))
                
    pat_id = f"lunar-pat-{ord(char)}-{seed}"
    clip_id = f"clip-front-{ord(char)}-{seed}"
    emboss_filter_id = f"heavy-emboss-{ord(char)}-{seed}"
    
    svg = []
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_w} {view_h}" width="{view_w}" height="{view_h}">')
    svg.append('  <defs>')
    # 1. Soft ground shadow blur
    svg.append('    <filter id="shadow-blur" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="12" />')
    svg.append('    </filter>')
    svg.append('    <filter id="scree-shadow" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="3.5" />')
    svg.append('    </filter>')
    
    # 2. Lunar basalt rock texture pattern
    svg.append(f'    <pattern id="{pat_id}" patternUnits="userSpaceOnUse" width="800" height="800">')
    svg.append(f'      <image href="data:image/jpeg;base64,{tex_b64}" width="800" height="800" preserveAspectRatio="none" />')
    svg.append('    </pattern>')
    
    # 3. HIGH-POWER 3D PSEUDO-RELIEF EMBOSSING FILTER (surfaceScale=26 for massive physical volume!)
    svg.append(f'    <filter id="{emboss_filter_id}" x="-20%" y="-20%" width="140%" height="140%">')
    # Macro bevel slope: creates a massive 16px wide chamfer / slope
    svg.append('      <feGaussianBlur in="SourceAlpha" stdDeviation="8.5" result="macroBevel" />')
    # Micro rock elevation map from luminance
    svg.append('      <feColorMatrix in="SourceGraphic" type="luminanceToAlpha" result="microLuminance" />')
    svg.append('      <feGaussianBlur in="microLuminance" stdDeviation="0.85" result="microRelief" />')
    # Combined height map: 85% macro slope + 65% crater relief
    svg.append('      <feComposite in="macroBevel" in2="microRelief" operator="arithmetic" k1="0" k2="0.85" k3="0.65" k4="0" result="totalHeight" />')
    # Heavy diffuse lighting (surfaceScale=26 gives bold 3D chiseled mass!)
    svg.append('      <feDiffuseLighting in="totalHeight" surfaceScale="26" diffuseConstant="1.70" lighting-color="#ffffff" result="sunDiffuse">')
    svg.append('        <feDistantLight azimuth="225" elevation="44" />')
    svg.append('      </feDiffuseLighting>')
    # Specular glints on razor ridges and crater crests
    svg.append('      <feSpecularLighting in="totalHeight" surfaceScale="14" specularConstant="0.90" specularExponent="16" lighting-color="#ffffff" result="sunSpecular">')
    svg.append('        <feDistantLight azimuth="225" elevation="48" />')
    svg.append('      </feSpecularLighting>')
    # Composite with lunar rock texture
    svg.append('      <feComposite in="SourceGraphic" in2="sunDiffuse" operator="arithmetic" k1="1.35" k2="0.18" k3="0" k4="0" result="litRock" />')
    svg.append('      <feComposite in="litRock" in2="sunSpecular" operator="arithmetic" k1="0" k2="1.0" k3="0.85" k4="0" result="chiseledStone" />')
    svg.append('      <feComposite in="chiseledStone" in2="SourceAlpha" operator="in" />')
    svg.append('    </filter>')
    
    # 4. Vertical solar falloff gradient
    svg.append('    <linearGradient id="face-sunlight" x1="15%" y1="0%" x2="85%" y2="100%">')
    svg.append('      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.38" />')
    svg.append('      <stop offset="55%" stop-color="#cfd8e8" stop-opacity="0.05" />')
    svg.append('      <stop offset="100%" stop-color="#080b12" stop-opacity="0.50" />')
    svg.append('    </linearGradient>')
    
    svg.append(f'    <clipPath id="{clip_id}">')
    svg.append(f'      <path d="{front_path_data}" fill-rule="evenodd" />')
    svg.append('    </clipPath>')
    svg.append('  </defs>')
    
    # LAYER 1: Deep Ground Shadow
    svg.append('  <!-- 1. Deep Monolithic Ground Shadow -->')
    svg.append(f'  <path d="{shadow_path_data}" fill="#030508" fill-opacity="0.68" filter="url(#shadow-blur)" fill-rule="evenodd" />')
    
    # LAYER 2: VOLUMETRIC SIDE CLIFF WALLS ("Грань - это буква сбоку")
    # Natural rock cliff with basalt texture, directional lighting, and strata lines (NO CAD mesh lines!)
    svg.append('  <!-- 2. Volumetric Mountain Cliff Walls (Буква сбоку) -->')
    svg.append('  <g id="side-cliff-walls">')
    for w in side_walls:
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in w['pts'])
        # Basalt rock texture
        svg.append(f'    <polygon points="{pts_str}" fill="url(#{pat_id})" />')
        # Directional solar glaze
        svg.append(f'    <polygon points="{pts_str}" fill="{w["shade_rgba"]}" />')
        # Sunlit rim highlight on top plateaus
        if w['is_top']:
            b0 = w['b0']; b1 = w['b1']
            svg.append(f'    <line x1="{b0[0]:.2f}" y1="{b0[1]:.2f}" x2="{b1[0]:.2f}" y2="{b1[1]:.2f}" stroke="#ffffff" stroke-width="2.2" stroke-opacity="0.95" />')
            
    # Basalt horizontal strata lines on the side cliff
    for s0, s1 in side_strata_lines:
        svg.append(f'    <line x1="{s0[0]:.2f}" y1="{s0[1]:.2f}" x2="{s1[0]:.2f}" y2="{s1[1]:.2f}" stroke="#06080d" stroke-width="1.8" stroke-opacity="0.75" stroke-dasharray="14 6 22 5" />')
        svg.append(f'    <line x1="{s0[0]-0.8:.2f}" y1="{s0[1]-0.8:.2f}" x2="{s1[0]-0.8:.2f}" y2="{s1[1]-0.8:.2f}" stroke="#ffffff" stroke-width="0.8" stroke-opacity="0.45" stroke-dasharray="14 6 22 5" />')
        
    # Vertical rock cleavage cracks
    for c0, c1 in side_cleavage_fissures:
        svg.append(f'    <line x1="{c0[0]:.2f}" y1="{c0[1]:.2f}" x2="{c1[0]:.2f}" y2="{c1[1]:.2f}" stroke="#040609" stroke-width="2.4" stroke-opacity="0.85" />')
        svg.append(f'    <line x1="{c0[0]-0.8:.2f}" y1="{c0[1]-0.8:.2f}" x2="{c1[0]-0.8:.2f}" y2="{c1[1]-0.8:.2f}" stroke="#ffffff" stroke-width="1.0" stroke-opacity="0.60" />')
    svg.append('  </g>')
    
    # LAYER 3: 3D FRONT FACE (Heavy Embossed Relief)
    svg.append('  <!-- 3. Heavy 3D Embossed Front Face -->')
    svg.append(f'  <path d="{front_path_data}" fill="url(#{pat_id})" filter="url(#{emboss_filter_id})" fill-rule="evenodd" />')
    svg.append(f'  <path d="{front_path_data}" fill="url(#face-sunlight)" fill-rule="evenodd" />')
    
    # LAYER 4: UNIQUE GEOLOGY FEATURES (Кратеры, горы, борозды)
    svg.append('  <!-- 4. Unique Geological Features (Кратеры, Горы, Борозды) -->')
    svg.append(f'  <g clip-path="url(#{clip_id})">')
    
    # Major Craters with Central Peaks & Terraces (Кратеры)
    for c in major_craters:
        cx = c['cx']; cy = c['cy']; cr = c['r']
        # Ejecta rays
        for rx0, ry0, rx1, ry1 in c['rays']:
            svg.append(f'    <line x1="{rx0:.2f}" y1="{ry0:.2f}" x2="{rx1:.2f}" y2="{ry1:.2f}" stroke="#ffffff" stroke-width="2.2" stroke-opacity="0.45" stroke-linecap="round" />')
        # Deep shadowed crater bowl
        svg.append(f'    <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{cr:.2f}" fill="#06080d" fill-opacity="0.98" />')
        # Terraced wall
        svg.append(f'    <circle cx="{cx + 1.2:.2f}" cy="{cy + 1.2:.2f}" r="{cr*0.75:.2f}" fill="#262c36" fill-opacity="0.92" />')
        # Crater floor
        svg.append(f'    <circle cx="{cx + 2.0:.2f}" cy="{cy + 2.0:.2f}" r="{cr*0.50:.2f}" fill="#10131a" fill-opacity="0.95" />')
        # Blazing sunlit rim
        svg.append(f'    <circle cx="{cx - 1.2:.2f}" cy="{cy - 1.2:.2f}" r="{cr*0.92:.2f}" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-opacity="0.98" />')
        # Central mountain peak in crater center!
        if c['has_peak']:
            pr = cr * 0.22
            svg.append(f'    <ellipse cx="{cx + pr*0.4:.2f}" cy="{cy + pr*0.5:.2f}" rx="{pr*1.1:.2f}" ry="{pr*0.7:.2f}" fill="#040608" fill-opacity="0.95" />')
            svg.append(f'    <ellipse cx="{cx - pr*0.3:.2f}" cy="{cy - pr*0.3:.2f}" rx="{pr*0.8:.2f}" ry="{pr*0.5:.2f}" fill="#ffffff" fill-opacity="0.95" />')
            
    # Lunar Rilles / Canyons (Борозды)
    for rille in lunar_rilles:
        pts = rille['pts']
        w = rille['width']
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in pts)
        # Deep shadow channel
        svg.append(f'    <polyline points="{pts_str}" fill="none" stroke="#040508" stroke-width="{w:.1f}" stroke-linecap="round" stroke-linejoin="round" />')
        # Sunlit canyon lip
        pts_lip = " ".join(f"{p[0]-1.4:.2f},{p[1]-1.4:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_lip}" fill="none" stroke="#ffffff" stroke-width="{w*0.55:.1f}" stroke-opacity="0.95" stroke-linecap="round" stroke-linejoin="round" />')
        
    # Mountain Massifs (Выпуклые горы)
    for massif in mountain_massifs:
        pts = massif['pts']
        w = massif['width']
        # Mountain slope shadow (lower-right)
        pts_sh = " ".join(f"{p[0]+2.2:.2f},{p[1]+2.2:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_sh}" fill="none" stroke="#060810" stroke-width="{w:.1f}" stroke-opacity="0.85" stroke-linecap="round" />')
        # Mountain sunward crest (upper-left)
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_str}" fill="none" stroke="#ffffff" stroke-width="{w*0.65:.1f}" stroke-opacity="0.95" stroke-linecap="round" />')
        
    # Fault Scarps (Тектонические уступы)
    for c_pts in fault_scarps:
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in c_pts)
        svg.append(f'    <polyline points="{pts_str}" fill="none" stroke="#030407" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" />')
        pts_rim = " ".join(f"{p[0]-1.2:.2f},{p[1]-1.2:.2f}" for p in c_pts)
        svg.append(f'    <polyline points="{pts_rim}" fill="none" stroke="#ffffff" stroke-width="1.5" stroke-opacity="0.95" stroke-linecap="round" stroke-linejoin="round" />')
        
    # Background micro-craters
    for cx, cy, cr in micro_craters:
        svg.append(f'    <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{cr:.2f}" fill="#0b0e14" fill-opacity="0.96" />')
        svg.append(f'    <circle cx="{cx + 0.5:.2f}" cy="{cy + 0.5:.2f}" r="{cr*0.65:.2f}" fill="#2e3440" fill-opacity="0.90" />')
        svg.append(f'    <circle cx="{cx - 0.8:.2f}" cy="{cy - 0.8:.2f}" r="{cr*0.88:.2f}" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-opacity="0.98" />')
    svg.append('  </g>')
    
    # LAYER 5: Sunlit Rim Highlight (Sunward edges only)
    svg.append('  <!-- 5. Sunlit Outer Rim (Top/Left edges only) -->')
    for p0, p1, dot_l in sunlit_rim_segments:
        op = 0.60 + dot_l * 0.38
        w_px = 1.4 + dot_l * 1.0
        svg.append(f'  <line x1="{p0[0]:.2f}" y1="{p0[1]:.2f}" x2="{p1[0]:.2f}" y2="{p1[1]:.2f}" stroke="#ffffff" stroke-width="{w_px:.1f}" stroke-opacity="{op:.2f}" stroke-linecap="round" />')
    
    # LAYER 6: Regolith Scree Fragments at Footing
    svg.append('  <!-- 6. Footing Scree / Basalt Boulders -->')
    svg.append('  <g id="scree-fragments">')
    for bx, by, br, b_pts in scree:
        svg.append(f'    <ellipse cx="{bx + br*0.3:.2f}" cy="{by + br*0.8:.2f}" rx="{br*1.2:.2f}" ry="{br*0.5:.2f}" fill="#040507" fill-opacity="0.78" filter="url(#scree-shadow)" />')
        b_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in b_pts)
        svg.append(f'    <polygon points="{b_str}" fill="url(#{pat_id})" stroke="#e2e8f5" stroke-width="0.7" />')
    svg.append('  </g>')
    
    svg.append('</svg>')
    return "\n".join(svg), view_w, view_h

if __name__ == '__main__':
    print("Testing perfect geological monolith generator...")
    # Test letters representing different archetypes:
    # 'А' (crater/rille/mountain depending on seed), 'Б', 'В', 'U'
    test_chars = ['А', 'Б', 'В', 'U']
    for ch in test_chars:
        code, vw, vh = create_perfect_lunar_stone(ch, seed=3333)
        fname = f"test_perfect_{ord(ch)}.svg"
        with open(fname, 'w', encoding='utf-8') as f:
            f.write(code)
        print(f"Generated {fname} ({vw}x{vh})")
