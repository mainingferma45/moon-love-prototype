import os
import math
import random
import base64
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import generate_vector_stone_font as gvs

def create_geological_monolith_svg(
    char='А',
    font_path='fonts/Exo2-Black.ttf',
    tex_path='textures/lunar_macro_surface.jpg',
    seed=101
):
    """
    Generates a true 3D geological lunar monolith:
    - Bulging 3D cross-section (mountain ridge / chiseled crest down strokes)
    - Side walls completely redesigned: raw mountain cliff with horizontal strata,
      cleavage cracks, side craters, and rough basalt texture
    - Unique lunar geology per letter: craters with central peaks, rilles/furrows (борозды),
      mountain ridges (горы), and tectonic fault scarps (уступы)
    """
    # Deterministic seed per character
    char_seed = (ord(char) * 2654435761 + seed) % 100000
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
    
    # 3D Extrusion settings (Monolith standing upright, camera slightly in front/below, sun from top-left)
    ext_angle = math.radians(58) # direction towards top-right (~2 o'clock)
    cos_a = math.cos(ext_angle)
    sin_a = math.sin(ext_angle)
    
    # Massive thickness: 68px depth (gives huge monolithic weight!)
    side_depth = 68.0
    dx_side = side_depth * cos_a
    dy_side = -side_depth * sin_a
    
    # Ground cast shadow
    sh_dx = side_depth * 1.35
    sh_dy = side_depth * 1.65
    
    padding = 95.0
    view_w = int(gw + abs(dx_side) + abs(sh_dx) + padding * 2)
    view_h = int(gh + abs(dy_side) + abs(sh_dy) + padding * 2)
    
    offset_x = padding - min_x
    offset_y = padding + abs(dy_side) - min_y
    
    # Sun light vector (-0.58, -0.81)
    lx, ly = -0.58, -0.81
    l_len = math.hypot(lx, ly)
    lx /= l_len; ly /= l_len
    
    # Process glyph geometry into:
    # 1. Base outer rock perimeter (footing)
    # 2. Mid flank contour (inward slope)
    # 3. Ridge crest contour (central mountain ridge for bulging 3D volume)
    # 4. Side cliff walls (back perimeter at depth)
    
    processed_parts = []
    
    for cp in clean_polys:
        ext_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in cp['exterior']]
        poly_base = Polygon(ext_shifted)
        
        # Resample outer contour
        resampled_ext = gvs.resample_ring(ext_shifted, step=14.0)
        n_ext = len(resampled_ext)
        
        # 1. Sculpt raw outer rock boundary: angular quarry cuts, chips, sheared corners
        sculpted_ext = []
        macro_noise = [random.uniform(-1.0, 1.0) for _ in range(n_ext)]
        micro_noise = [random.uniform(-1.0, 1.0) for _ in range(n_ext)]
        
        for i in range(n_ext):
            p0 = resampled_ext[(i - 1 + n_ext) % n_ext]
            p1 = resampled_ext[i]
            p2 = resampled_ext[(i + 1) % n_ext]
            dx = p2[0] - p0[0]; dy = p2[1] - p0[1]
            l = math.hypot(dx, dy)
            nx = dy / l if l > 0.001 else 0.0
            ny = -dx / l if l > 0.001 else -1.0
            
            # Multi-octave rock fracture displacement
            disp = macro_noise[i] * 6.5 + micro_noise[i] * 3.0
            # Sheared corner bites
            if i % 7 == 0 and random.random() < 0.45:
                disp -= random.uniform(6.0, 14.0)
                
            rx = p1[0] + nx * disp
            ry = p1[1] + ny * disp
            sculpted_ext.append((round(rx, 2), round(ry, 2)))
            
        # Holes
        sculpted_holes = []
        for hole in cp['interiors']:
            h_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in hole]
            h_res = gvs.resample_ring(h_shifted, step=12.0)
            hn = len(h_res)
            h_sculpt = []
            for i in range(hn):
                p0 = h_res[(i - 1 + hn) % hn]
                p1 = h_res[i]
                p2 = h_res[(i + 1) % hn]
                dx = p2[0] - p0[0]; dy = p2[1] - p0[1]
                l = math.hypot(dx, dy)
                nx = dy / l if l > 0.001 else 0.0
                ny = -dx / l if l > 0.001 else -1.0
                disp = -abs(random.uniform(1.0, 5.0))
                h_sculpt.append((round(p1[0] + nx * disp, 2), round(p1[1] + ny * disp, 2)))
            sculpted_holes.append(h_sculpt)
            
        poly_sculpted = Polygon(sculpted_ext, sculpted_holes)
        if not poly_sculpted.is_valid:
            poly_sculpted = poly_sculpted.buffer(0)
            
        # 2. BULGING 3D PROFILE:
        # Create Inset Flank (buffer -12) and Central Mountain Ridge (buffer -22)
        poly_flank = poly_sculpted.buffer(-11.0, join_style='bevel')
        poly_ridge = poly_sculpted.buffer(-22.0, join_style='bevel')
        
        # 3. BACK PERIMETER FOR SIDE WALL (Extrusion cliff with rock breaks)
        back_ext = []
        for i, p in enumerate(sculpted_ext):
            # Vary depth slightly along rock blocks (58 to 78 px)
            var_d = side_depth + 10.0 * math.sin(i * 0.4) + random.uniform(-4, 4)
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
            'poly_base': poly_sculpted,
            'poly_flank': poly_flank,
            'poly_ridge': poly_ridge
        })
        
    # Read texture base64
    with open(tex_path, 'rb') as f:
        tex_b64 = base64.b64encode(f.read()).decode('utf-8')
        
    # BUILD SIDE CLIFF WALL FACETS ("Грань - это буква сбоку")
    # Instead of small polygons:
    # 1. Side cliff walls are filled with the lunar rock texture
    # 2. Continuous solar Lambertian shading
    # 3. Horizontal basalt strata lines running along the depth of the cliff
    # 4. Vertical rock cleavage fractures
    # 5. Side wall impact craters!
    
    side_cliff_facets = []
    side_strata_lines = []
    side_cracks = []
    side_craters = []
    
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
                    # Sunlit plateau / cliff
                    brightness = min(1.0, sun_intensity)
                    shade_rgba = f"rgba(255, 255, 255, {0.20 + brightness * 0.50:.2f})"
                else:
                    # Deep cosmic basalt shadow
                    shade_rgba = "rgba(7, 9, 14, 0.86)"
                    
                facet_mid_y = (p0[1] + p1[1] + b0[1] + b1[1]) / 4.0
                side_cliff_facets.append({
                    'pts': [p0, p1, b1, b0],
                    'depth': facet_mid_y,
                    'shade_rgba': shade_rgba,
                    'is_top': is_top,
                    'p0': p0, 'p1': p1, 'b0': b0, 'b1': b1,
                    'nx': nx, 'ny': ny
                })
                
                # A. Basalt horizontal strata lines on the side cliff
                if not is_top and seg_len > 12:
                    # 2-3 strata levels along depth (from front p to back b)
                    for frac in [0.35, 0.68]:
                        s0 = (p0[0] + (b0[0] - p0[0]) * frac, p0[1] + (b0[1] - p0[1]) * frac)
                        s1 = (p1[0] + (b1[0] - p1[0]) * frac, p1[1] + (b1[1] - p1[1]) * frac)
                        side_strata_lines.append((s0, s1, shade_rgba))
                        
                # B. Vertical rock cleavage cracks on wide side walls
                if not is_top and (i % 4 == 0) and seg_len > 18:
                    # Crack cutting across depth
                    mid_p = ((p0[0] + p1[0])/2.0, (p0[1] + p1[1])/2.0)
                    mid_b = ((b0[0] + b1[0])/2.0, (b0[1] + b1[1])/2.0)
                    side_cracks.append((mid_p, mid_b))
                    
                # C. Occasional impact crater on the side cliff
                if not is_top and (i % 7 == 2):
                    c_center = ((p0[0] + b1[0])/2.0, (p0[1] + b1[1])/2.0)
                    c_rad = random.uniform(3.5, 7.5)
                    side_craters.append((c_center[0], c_center[1], c_rad))
                    
        # Inner holes side walls
        for h_idx in range(len(part['front_holes'])):
            f_h = part['front_holes'][h_idx]
            b_h = part['back_holes'][h_idx]
            hn = len(f_h)
            for i in range(hn):
                p0 = f_h[i]
                p1 = f_h[(i + 1) % hn]
                b0 = b_h[i]
                b1 = b_h[(i + 1) % hn]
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
                    side_cliff_facets.append({
                        'pts': [p0, p1, b1, b0],
                        'depth': (p0[1] + p1[1]) / 2.0,
                        'shade_rgba': shade_rgba,
                        'is_top': False,
                        'p0': p0, 'p1': p1, 'b0': b0, 'b1': b1,
                        'nx': nx, 'ny': ny
                    })
                    
    side_cliff_facets.sort(key=lambda f: f['depth'])
    
    # 5. UNIQUE LUNAR GEOLOGY PER LETTER (Кратеры, горы, борозды)
    # Archetype selector:
    geo_archetype = (char_seed % 4) # 0: Major Impact Crater + Peak, 1: Rilles/Canyons, 2: Mountain Ridge, 3: Fault Scarps
    
    box_min_x = min(p[0] for part in processed_parts for p in part['front_ext'])
    box_max_x = max(p[0] for part in processed_parts for p in part['front_ext'])
    box_min_y = min(p[1] for part in processed_parts for p in part['front_ext'])
    box_max_y = max(p[1] for part in processed_parts for p in part['front_ext'])
    footing_y = box_max_y - 8
    
    # Geological features containers
    major_craters = []     # (cx, cy, r, has_central_peak, ray_angles)
    lunar_rilles = []      # list of (polyline_pts, width) - борозды
    mountain_ridges = []   # list of (polyline_pts, width) - горные хребты
    micro_craters = []     # (cx, cy, r)
    fault_cracks = []      # list of polyline_pts
    
    # A. Always generate background field of micro-craters (12 to 20)
    for _ in range(random.randint(12, 18)):
        cx = random.uniform(box_min_x + 14, box_max_x - 14)
        cy = random.uniform(box_min_y + 14, box_max_y - 14)
        cr = random.uniform(3.5, 9.0)
        micro_craters.append((cx, cy, cr))
        
    # B. Archetype-specific features:
    if geo_archetype == 0:
        # ARCHETYPE 0: PROMINENT IMPACT CRATER WITH CENTRAL PEAK & RAYS (Тип Коперник/Тихо)
        # 1-2 massive impact craters
        for _ in range(random.randint(1, 2)):
            cx = random.uniform(box_min_x + gw * 0.25, box_min_x + gw * 0.75)
            cy = random.uniform(box_min_y + gh * 0.25, box_min_y + gh * 0.75)
            cr = random.uniform(22.0, 36.0) # Huge crater!
            # Ejecta rays
            rays = []
            for _ in range(random.randint(5, 8)):
                ang = random.uniform(0, math.pi * 2)
                r_len = cr * random.uniform(1.8, 3.2)
                rays.append((cx + math.cos(ang) * cr * 0.9, cy + math.sin(ang) * cr * 0.9,
                             cx + math.cos(ang) * r_len, cy + math.sin(ang) * r_len))
            major_craters.append({
                'cx': cx, 'cy': cy, 'r': cr,
                'has_peak': True,
                'rays': rays
            })
            
    elif geo_archetype == 1:
        # ARCHETYPE 1: LUNAR RILLES / CANYONS (Борозды типа Rima Hadley / Rima Ariadaeus)
        # 2-3 deep meandering rilles carving through the stone
        for _ in range(random.randint(2, 3)):
            sx = random.uniform(box_min_x + 10, box_max_x - 10)
            sy = random.uniform(box_min_y + 10, box_max_y - 10)
            ang = random.uniform(0, math.pi * 2)
            rille_pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            seg_count = random.randint(5, 9)
            for _ in range(seg_count):
                cur_x += math.cos(ang) * random.uniform(18, 38)
                cur_y += math.sin(ang) * random.uniform(18, 38)
                rille_pts.append((cur_x, cur_y))
                ang += random.uniform(-0.6, 0.6) # strong meandering
            lunar_rilles.append({
                'pts': rille_pts,
                'width': random.uniform(3.5, 6.0)
            })
            
    elif geo_archetype == 2:
        # ARCHETYPE 2: MOUNTAIN RIDGE SYSTEM (Горный хребет / Montes Apenninus)
        # Prominent raised crests with bright sunward cliffs and dark scree slopes
        for _ in range(random.randint(2, 3)):
            sx = random.uniform(box_min_x + 15, box_max_x - 15)
            sy = random.uniform(box_min_y + 15, box_max_y - 15)
            ang = random.uniform(-0.5, 0.5) # predominantly diagonal / vertical
            ridge_pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(4, 7)):
                cur_x += math.cos(ang) * random.uniform(22, 42)
                cur_y += math.sin(ang) * random.uniform(22, 42)
                ridge_pts.append((cur_x, cur_y))
                ang += random.uniform(-0.35, 0.35)
            mountain_ridges.append({
                'pts': ridge_pts,
                'width': random.uniform(5.0, 9.0)
            })
            
    else:
        # ARCHETYPE 3: FAULT SCARP & GRABEN CLEAVAGE (Тектонические разломы и уступы)
        for _ in range(random.randint(3, 5)):
            sx = random.uniform(box_min_x + 15, box_max_x - 15)
            sy = random.uniform(box_min_y + 15, box_max_y - 15)
            ang = random.uniform(0, math.pi * 2)
            c_pts = [(sx, sy)]
            cur_x, cur_y = sx, sy
            for _ in range(random.randint(4, 7)):
                cur_x += math.cos(ang) * random.uniform(16, 32)
                cur_y += math.sin(ang) * random.uniform(16, 32)
                c_pts.append((cur_x, cur_y))
                ang += random.uniform(-0.30, 0.30)
            fault_cracks.append(c_pts)
            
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
    compound_base = []
    compound_flank = []
    compound_ridge = []
    compound_shadow = []
    
    for part in processed_parts:
        compound_base.append(gvs.ring_to_svg_path(part['front_ext']))
        for h in part['front_holes']:
            compound_base.append(gvs.ring_to_svg_path(h))
            
        compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in part['front_ext']]))
        for h in part['front_holes']:
            compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in h]))
            
        # Flank path
        pf = part['poly_flank']
        if pf is not None and not pf.is_empty:
            geoms = [pf] if pf.geom_type == 'Polygon' else list(pf.geoms)
            for g in geoms:
                if g.geom_type == 'Polygon':
                    compound_flank.append(gvs.ring_to_svg_path(list(g.exterior.coords)))
                    for fh in g.interiors:
                        compound_flank.append(gvs.ring_to_svg_path(list(fh.coords)))
                        
        # Ridge path
        pr = part['poly_ridge']
        if pr is not None and not pr.is_empty:
            geoms = [pr] if pr.geom_type == 'Polygon' else list(pr.geoms)
            for g in geoms:
                if g.geom_type == 'Polygon':
                    compound_ridge.append(gvs.ring_to_svg_path(list(g.exterior.coords)))
                    for rh in g.interiors:
                        compound_ridge.append(gvs.ring_to_svg_path(list(rh.coords)))
                        
    base_path_data = " ".join(compound_base)
    flank_path_data = " ".join(compound_flank)
    ridge_path_data = " ".join(compound_ridge)
    shadow_path_data = " ".join(compound_shadow)
    
    # Sunlit front rim segments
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
    bump_filter_id = f"deep-bump-{ord(char)}-{seed}"
    
    svg = []
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_w} {view_h}" width="{view_w}" height="{view_h}">')
    svg.append('  <defs>')
    # Soft ground shadow blur
    svg.append('    <filter id="shadow-blur" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="12" />')
    svg.append('    </filter>')
    svg.append('    <filter id="scree-shadow" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="3.5" />')
    svg.append('    </filter>')
    
    # Lunar basalt rock texture pattern
    svg.append(f'    <pattern id="{pat_id}" patternUnits="userSpaceOnUse" width="800" height="800">')
    svg.append(f'      <image href="data:image/jpeg;base64,{tex_b64}" width="800" height="800" preserveAspectRatio="none" />')
    svg.append('    </pattern>')
    
    # POWERFUL 3D EMBOSSED RELIEF FILTER (Surface Scale 20 - massive physical relief!)
    svg.append(f'    <filter id="{bump_filter_id}" x="-20%" y="-20%" width="140%" height="140%">')
    svg.append('      <feGaussianBlur in="SourceAlpha" stdDeviation="8" result="bevelSlope" />')
    svg.append('      <feColorMatrix in="SourceGraphic" type="luminanceToAlpha" result="rockLuminance" />')
    svg.append('      <feGaussianBlur in="rockLuminance" stdDeviation="0.8" result="rockRelief" />')
    # Unified height field: 80% macro slope + 65% crater micro-relief
    svg.append('      <feComposite in="bevelSlope" in2="rockRelief" operator="arithmetic" k1="0" k2="0.80" k3="0.65" k4="0" result="combinedHeight" />')
    # Direct solar diffuse lighting (surfaceScale 20 = high tangible relief!)
    svg.append('      <feDiffuseLighting in="combinedHeight" surfaceScale="20" diffuseConstant="1.65" lighting-color="#ffffff" result="sunDiffuse">')
    svg.append('        <feDistantLight azimuth="225" elevation="44" />')
    svg.append('      </feDiffuseLighting>')
    # Specular glint on ridges and peaks
    svg.append('      <feSpecularLighting in="combinedHeight" surfaceScale="12" specularConstant="0.85" specularExponent="18" lighting-color="#ffffff" result="sunSpecular">')
    svg.append('        <feDistantLight azimuth="225" elevation="50" />')
    svg.append('      </feSpecularLighting>')
    # Composite lighting with photographic texture
    svg.append('      <feComposite in="SourceGraphic" in2="sunDiffuse" operator="arithmetic" k1="1.35" k2="0.18" k3="0" k4="0" result="litRock" />')
    svg.append('      <feComposite in="litRock" in2="sunSpecular" operator="arithmetic" k1="0" k2="1.0" k3="0.85" k4="0" result="chiseledStone" />')
    svg.append('      <feComposite in="chiseledStone" in2="SourceAlpha" operator="in" />')
    svg.append('    </filter>')
    
    # Linear gradient for vertical sunlight falloff
    svg.append('    <linearGradient id="face-sunlight" x1="15%" y1="0%" x2="85%" y2="100%">')
    svg.append('      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.38" />')
    svg.append('      <stop offset="55%" stop-color="#cfd8e8" stop-opacity="0.05" />')
    svg.append('      <stop offset="100%" stop-color="#080b12" stop-opacity="0.50" />')
    svg.append('    </linearGradient>')
    
    # Bevel Slope Lighting Gradient (Top-left sunward wash)
    svg.append('    <linearGradient id="ridge-light" x1="10%" y1="0%" x2="90%" y2="100%">')
    svg.append('      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.55" />')
    svg.append('      <stop offset="45%" stop-color="#cfd8e8" stop-opacity="0.10" />')
    svg.append('      <stop offset="100%" stop-color="#06080d" stop-opacity="0.65" />')
    svg.append('    </linearGradient>')
    
    svg.append(f'    <clipPath id="{clip_id}">')
    svg.append(f'      <path d="{base_path_data}" fill-rule="evenodd" />')
    svg.append('    </clipPath>')
    svg.append('  </defs>')
    
    # 1. Monolithic Ground Cast Shadow
    svg.append('  <!-- 1. Deep Monolithic Ground Shadow -->')
    svg.append(f'  <path d="{shadow_path_data}" fill="#030508" fill-opacity="0.68" filter="url(#shadow-blur)" fill-rule="evenodd" />')
    
    # 2. VOLUMETRIC SIDE CLIFF WALLS ("Грань - это буква сбоку")
    # Real mountain cliff: textured rock, solar shading, horizontal strata, vertical fissures, side craters
    svg.append('  <!-- 2. Volumetric Mountain Cliff Walls (Буква сбоку) -->')
    svg.append('  <g id="side-cliff-walls">')
    for w in side_cliff_facets:
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in w['pts'])
        # A. Basalt rock texture
        svg.append(f'    <polygon points="{pts_str}" fill="url(#{pat_id})" />')
        # B. Directional solar glaze
        svg.append(f'    <polygon points="{pts_str}" fill="{w["shade_rgba"]}" />')
        # C. Sunlit top rim highlight on plateaus
        if w['is_top']:
            b0 = w['b0']; b1 = w['b1']
            svg.append(f'    <line x1="{b0[0]:.2f}" y1="{b0[1]:.2f}" x2="{b1[0]:.2f}" y2="{b1[1]:.2f}" stroke="#ffffff" stroke-width="2.2" stroke-opacity="0.95" />')
            
    # Basalt horizontal strata lines on the side cliff
    for s0, s1, shade in side_strata_lines:
        svg.append(f'    <line x1="{s0[0]:.2f}" y1="{s0[1]:.2f}" x2="{s1[0]:.2f}" y2="{s1[1]:.2f}" stroke="#06080d" stroke-width="1.8" stroke-opacity="0.75" stroke-dasharray="14 6 22 5" />')
        svg.append(f'    <line x1="{s0[0]-0.8:.2f}" y1="{s0[1]-0.8:.2f}" x2="{s1[0]-0.8:.2f}" y2="{s1[1]-0.8:.2f}" stroke="#ffffff" stroke-width="0.8" stroke-opacity="0.45" stroke-dasharray="14 6 22 5" />')
        
    # Vertical rock cleavage cracks cutting across the side cliff
    for c0, c1 in side_cracks:
        svg.append(f'    <line x1="{c0[0]:.2f}" y1="{c0[1]:.2f}" x2="{c1[0]:.2f}" y2="{c1[1]:.2f}" stroke="#040609" stroke-width="2.4" stroke-opacity="0.85" />')
        svg.append(f'    <line x1="{c0[0]-0.8:.2f}" y1="{c0[1]-0.8:.2f}" x2="{c1[0]-0.8:.2f}" y2="{c1[1]-0.8:.2f}" stroke="#ffffff" stroke-width="1.0" stroke-opacity="0.60" />')
        
    # Side cliff craters
    for cx, cy, cr in side_craters:
        svg.append(f'    <ellipse cx="{cx:.2f}" cy="{cy:.2f}" rx="{cr*1.2:.2f}" ry="{cr*0.7:.2f}" fill="#06080d" fill-opacity="0.90" />')
        svg.append(f'    <ellipse cx="{cx-0.8:.2f}" cy="{cy-0.8:.2f}" rx="{cr*1.1:.2f}" ry="{cr*0.65:.2f}" fill="none" stroke="#ffffff" stroke-width="1.2" stroke-opacity="0.80" />')
    svg.append('  </g>')
    
    # 3. BULGING 3D FRONT FACE (Mountain flank + Central Ridge Crest)
    svg.append('  <!-- 3. Bulging 3D Front Face (Mountain Flank & Central Ridge) -->')
    # A. Base rock face with deep 3D bump relief
    svg.append(f'  <path d="{base_path_data}" fill="url(#{pat_id})" filter="url(#{bump_filter_id})" fill-rule="evenodd" />')
    svg.append(f'  <path d="{base_path_data}" fill="url(#face-sunlight)" fill-rule="evenodd" />')
    
    # B. Mid Flank (Volumetric slope rising towards the center)
    if flank_path_data:
        svg.append('  <!-- Flank Elevation Step -->')
        svg.append(f'  <path d="{flank_path_data}" fill="url(#{pat_id})" filter="url(#{bump_filter_id})" fill-rule="evenodd" />')
        svg.append(f'  <path d="{flank_path_data}" fill="url(#ridge-light)" fill-rule="evenodd" />')
        # Chiseled ridge crease
        svg.append(f'  <path d="{flank_path_data}" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-opacity="0.82" fill-rule="evenodd" />')
        svg.append(f'  <path d="{flank_path_data}" fill="none" stroke="#05070c" stroke-width="1.2" stroke-opacity="0.65" fill-rule="evenodd" transform="translate(1.2, 1.4)" />')
        
    # C. Central Ridge Crest (Highest peak of the bulging letter)
    if ridge_path_data:
        svg.append('  <!-- Central Mountain Ridge Crest -->')
        svg.append(f'  <path d="{ridge_path_data}" fill="url(#{pat_id})" filter="url(#{bump_filter_id})" fill-rule="evenodd" />')
        svg.append(f'  <path d="{ridge_path_data}" fill="#ffffff" fill-opacity="0.18" fill-rule="evenodd" />')
        svg.append(f'  <path d="{ridge_path_data}" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-opacity="0.95" fill-rule="evenodd" />')
        
    # 4. UNIQUE LUNAR GEOLOGY (Clipped strictly to front face)
    svg.append('  <!-- 4. Unique Geological Features (Кратеры, Горы, Борозды) -->')
    svg.append(f'  <g clip-path="url(#{clip_id})">')
    
    # Feature 1: Major Craters with Central Mountain Peaks (Тип Коперник)
    for c in major_craters:
        cx = c['cx']; cy = c['cy']; cr = c['r']
        # Ejecta rays
        for rx0, ry0, rx1, ry1 in c['rays']:
            svg.append(f'    <line x1="{rx0:.2f}" y1="{ry0:.2f}" x2="{rx1:.2f}" y2="{ry1:.2f}" stroke="#ffffff" stroke-width="2.0" stroke-opacity="0.45" stroke-linecap="round" />')
        # Deep shadowed crater bowl
        svg.append(f'    <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{cr:.2f}" fill="#080a10" fill-opacity="0.98" />')
        # Stepped terraced crater wall
        svg.append(f'    <circle cx="{cx + 1.2:.2f}" cy="{cy + 1.2:.2f}" r="{cr*0.75:.2f}" fill="#2a303c" fill-opacity="0.92" />')
        # Terraced floor
        svg.append(f'    <circle cx="{cx + 2.0:.2f}" cy="{cy + 2.0:.2f}" r="{cr*0.50:.2f}" fill="#141820" fill-opacity="0.95" />')
        # Blazing sunlit crater rim
        svg.append(f'    <circle cx="{cx - 1.2:.2f}" cy="{cy - 1.2:.2f}" r="{cr*0.92:.2f}" fill="none" stroke="#ffffff" stroke-width="3.2" stroke-opacity="0.98" />')
        # Central mountain peak in crater center!
        if c['has_peak']:
            pr = cr * 0.22
            # Peak shadow
            svg.append(f'    <ellipse cx="{cx + pr*0.4:.2f}" cy="{cy + pr*0.5:.2f}" rx="{pr*1.1:.2f}" ry="{pr*0.7:.2f}" fill="#040608" fill-opacity="0.95" />')
            # Peak sunlit summit
            svg.append(f'    <ellipse cx="{cx - pr*0.3:.2f}" cy="{cy - pr*0.3:.2f}" rx="{pr*0.8:.2f}" ry="{pr*0.5:.2f}" fill="#ffffff" fill-opacity="0.95" />')
            
    # Feature 2: Lunar Rilles / Canyons (Борозды)
    for rille in lunar_rilles:
        pts = rille['pts']
        w = rille['width']
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in pts)
        # Deep canyon floor shadow
        svg.append(f'    <polyline points="{pts_str}" fill="none" stroke="#040508" stroke-width="{w:.1f}" stroke-linecap="round" stroke-linejoin="round" />')
        # Blazing sunward canyon rim lip
        pts_lip = " ".join(f"{p[0]-1.4:.2f},{p[1]-1.4:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_lip}" fill="none" stroke="#ffffff" stroke-width="{w*0.5:.1f}" stroke-opacity="0.95" stroke-linecap="round" stroke-linejoin="round" />')
        
    # Feature 3: Mountain Ridges (Горные хребты)
    for ridge in mountain_ridges:
        pts = ridge['pts']
        w = ridge['width']
        # Mountain slope shadow (lower-right)
        pts_sh = " ".join(f"{p[0]+1.8:.2f},{p[1]+1.8:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_sh}" fill="none" stroke="#080a12" stroke-width="{w:.1f}" stroke-opacity="0.80" stroke-linecap="round" />')
        # Mountain sunward crest (upper-left)
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in pts)
        svg.append(f'    <polyline points="{pts_str}" fill="none" stroke="#ffffff" stroke-width="{w*0.6:.1f}" stroke-opacity="0.92" stroke-linecap="round" />')
        
    # Feature 4: Fault Cleavage Cracks (Тектонические уступы)
    for c_pts in fault_cracks:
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
    
    # 5. Sunlit Rim Highlight (Sunward edges only)
    svg.append('  <!-- 5. Sunlit Outer Rim (Top/Left edges only) -->')
    for p0, p1, dot_l in sunlit_rim_segments:
        op = 0.60 + dot_l * 0.38
        w_px = 1.4 + dot_l * 1.0
        svg.append(f'  <line x1="{p0[0]:.2f}" y1="{p0[1]:.2f}" x2="{p1[0]:.2f}" y2="{p1[1]:.2f}" stroke="#ffffff" stroke-width="{w_px:.1f}" stroke-opacity="{op:.2f}" stroke-linecap="round" />')
    
    # 6. Regolith Scree Fragments at Footing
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
    print("Testing geological monolith prototype on diverse characters...")
    chars_to_test = ['А', 'Б', 'В', 'U']
    for ch in chars_to_test:
        code, vw, vh = create_geological_monolith_svg(ch, seed=2026)
        fname = f"test_geo_{ord(ch)}.svg"
        with open(fname, 'w', encoding='utf-8') as f:
            f.write(code)
        print(f"Generated {fname} ({vw}x{vh})")
