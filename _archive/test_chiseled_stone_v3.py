import math
import random
import base64
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import generate_vector_stone_font as gvs

def create_monolithic_stone_svg(char='U', font_path='fonts/Exo2-Black.ttf', tex_path='textures/lunar_macro_surface.jpg', seed=303):
    random.seed(seed)
    clean_polys = gvs.extract_glyph_clean_polygons(font_path, char)
    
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
    
    padding = 85.0
    ext_angle = math.radians(60) # 2 o'clock direction
    
    # Base depth 58px
    base_depth = 58.0
    dx_base = base_depth * math.cos(ext_angle)
    dy_base = -base_depth * math.sin(ext_angle)
    
    sh_len = 80.0
    sh_dx = sh_len * 1.15
    sh_dy = sh_len * 1.50
    
    view_w = int(gw + abs(dx_base) + abs(sh_dx) + padding * 2)
    view_h = int(gh + abs(dy_base) + abs(sh_dy) + padding * 2)
    
    offset_x = padding - min_x
    offset_y = padding + abs(dy_base) - min_y
    
    # Process each polygon part
    parts = []
    for cp in clean_polys:
        ext_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in cp['exterior']]
        poly_outer = Polygon(ext_shifted)
        
        # 1. Simplify outer polygon to get BOLD, MONOLITHIC ROCK FACES (срезанные и ломанные грани)
        # Tolerance 9-11 gives bold architectural rock slabs instead of paper-thin strips!
        simplified = poly_outer.simplify(10.0, preserve_topology=True)
        raw_exterior = list(simplified.exterior.coords)[:-1]
        
        # 2. Add organic rock cuts & fractures to each segment
        # Some segments are sheared straight ("срезанные"), some are stepped/broken ("ломанные")
        sculpted_exterior = []
        n_ext = len(raw_exterior)
        
        # Depth per vertex: create terraced rock slabs (уступы и срезы)
        ext_depths = []
        
        for i in range(n_ext):
            p1 = raw_exterior[i]
            p2 = raw_exterior[(i + 1) % n_ext]
            
            seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            # Determine slab depth for this rock face (stepped quarry slabs)
            slab_d = base_depth + random.choice([-16, -6, 0, 10, 20])
            
            # Segment vector and normal
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            nx = dy / seg_len if seg_len > 0.001 else 0.0
            ny = -dx / seg_len if seg_len > 0.001 else -1.0
            
            # Subdivide long segments into 2-3 fractured / sheared sub-facets
            if seg_len > 60:
                num_sub = int(seg_len // 45) + 1
                for s in range(num_sub):
                    t = s / float(num_sub)
                    bx = p1[0] + t * dx
                    by = p1[1] + t * dy
                    
                    # Organic rock displacement
                    # Alternating between sheared flat and chiseled bite
                    if s == 0:
                        disp = random.uniform(-4, 4)
                    else:
                        is_shear = (random.random() < 0.45)
                        if is_shear:
                            disp = random.uniform(-8, -2) # clean shear cut
                        else:
                            disp = random.uniform(-5, 6)  # jagged fracture
                    
                    sculpted_exterior.append((round(bx + nx * disp, 2), round(by + ny * disp, 2)))
                    ext_depths.append(slab_d + random.uniform(-4, 4))
            else:
                disp = random.uniform(-4, 4)
                sculpted_exterior.append((round(p1[0] + nx * disp, 2), round(p1[1] + ny * disp, 2)))
                ext_depths.append(slab_d)
                
        # 3. Process holes (if any)
        sculpted_holes = []
        holes_depths = []
        for hole in cp['interiors']:
            h_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in hole]
            h_poly = Polygon(h_shifted).simplify(8.0, preserve_topology=True)
            h_raw = list(h_poly.exterior.coords)[:-1]
            h_sculpt = []
            h_d = []
            hn = len(h_raw)
            for i in range(hn):
                p1 = h_raw[i]
                p2 = h_raw[(i + 1) % hn]
                seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                dx = p2[0] - p1[0]
                dy = p2[1] - p1[1]
                nx = dy / seg_len if seg_len > 0.001 else 0.0
                ny = -dx / seg_len if seg_len > 0.001 else -1.0
                disp = -abs(random.uniform(1.0, 5.0))
                h_sculpt.append((round(p1[0] + nx * disp, 2), round(p1[1] + ny * disp, 2)))
                h_d.append(base_depth * 0.85)
            sculpted_holes.append(h_sculpt)
            holes_depths.append(h_d)
            
        # 4. Generate Chiseled Inner Bevel Plateau (V-carve chamfer for 3D pseudo-relief)
        # Using polygon buffer -14px
        sculpted_poly = Polygon(sculpted_exterior, sculpted_holes)
        if not sculpted_poly.is_valid:
            sculpted_poly = sculpted_poly.buffer(0)
            
        bevel_poly = sculpted_poly.buffer(-14.0, join_style='bevel')
        
        parts.append({
            'exterior': sculpted_exterior,
            'ext_depths': ext_depths,
            'holes': sculpted_holes,
            'holes_depths': holes_depths,
            'poly': sculpted_poly,
            'bevel_poly': bevel_poly
        })
        
    # Read texture base64
    with open(tex_path, 'rb') as f:
        tex_b64 = base64.b64encode(f.read()).decode('utf-8')
        
    # Sun light direction: from top-left (-0.62, -0.78)
    lx, ly = -0.62, -0.78
    l_len = math.hypot(lx, ly)
    lx /= l_len; ly /= l_len
    
    # 5. Build Extruded Side Rock Walls (Massive, textured basalt blocks)
    # Each wall is a major sheared rock face with texture, lighting, and no fake strokes!
    side_walls = []
    
    for part in parts:
        ext = part['exterior']
        depths = part['ext_depths']
        n = len(ext)
        
        for i in range(n):
            p0 = ext[i]
            p1 = ext[(i + 1) % n]
            d0 = depths[i]
            d1 = depths[(i + 1) % n]
            
            # Back vertices
            b0 = (p0[0] + d0 * math.cos(ext_angle), p0[1] - d0 * math.sin(ext_angle))
            b1 = (p1[0] + d1 * math.cos(ext_angle), p1[1] - d1 * math.sin(ext_angle))
            
            dx_seg = p1[0] - p0[0]
            dy_seg = p1[1] - p0[1]
            seg_len = math.hypot(dx_seg, dy_seg)
            if seg_len < 0.001: continue
            
            # Outward normal
            nx = dy_seg / seg_len
            ny = -dx_seg / seg_len
            
            # Visibility test with extrusion direction
            vis = nx * dx_base + ny * dy_base
            if vis > 0.04:
                dot_l = nx * lx + ny * ly
                intensity = max(0.0, min(1.0, 0.45 + 0.55 * dot_l))
                
                # Classify face orientation:
                # Top sheared plateau: dazzling white sunlight
                # Upper-left face: strong diffuse light
                # Right/bottom face: deep basalt shadow
                if ny < -0.35: # Top plateau
                    shade_rgba = f"rgba(255, 255, 255, {0.35 + intensity * 0.40:.2f})"
                    is_top = True
                elif nx < -0.15: # Left face
                    shade_rgba = f"rgba(190, 205, 225, {0.20 + intensity * 0.30:.2f})"
                    is_top = False
                else: # Shadow wall
                    shade_rgba = f"rgba(10, 13, 20, {0.78 - intensity * 0.35:.2f})"
                    is_top = False
                    
                side_walls.append({
                    'pts': [p0, p1, b1, b0],
                    'depth': (p0[1] + p1[1]) / 2.0,
                    'shade_rgba': shade_rgba,
                    'is_top': is_top,
                    'p0': p0, 'p1': p1, 'b0': b0, 'b1': b1,
                    'nx': nx, 'ny': ny
                })
                
        # Inner holes side walls
        for h_idx in range(len(part['holes'])):
            h = part['holes'][h_idx]
            hn = len(h)
            h_d = part['holes_depths'][h_idx]
            for i in range(hn):
                p0 = h[i]
                p1 = h[(i + 1) % hn]
                d = h_d[i]
                b0 = (p0[0] + d * math.cos(ext_angle), p0[1] - d * math.sin(ext_angle))
                b1 = (p1[0] + d * math.cos(ext_angle), p1[1] - d * math.sin(ext_angle))
                dx_seg = p1[0] - p0[0]
                dy_seg = p1[1] - p0[1]
                l = math.hypot(dx_seg, dy_seg)
                if l < 0.001: continue
                nx = dy_seg / l
                ny = -dx_seg / l
                vis = nx * dx_base + ny * dy_base
                if vis > 0.04:
                    dot_l = nx * lx + ny * ly
                    if dot_l > 0.2:
                        shade_rgba = "rgba(220, 235, 250, 0.40)"
                    else:
                        shade_rgba = "rgba(12, 15, 22, 0.88)"
                    side_walls.append({
                        'pts': [p0, p1, b1, b0],
                        'depth': (p0[1] + p1[1]) / 2.0,
                        'shade_rgba': shade_rgba,
                        'is_top': False,
                        'p0': p0, 'p1': p1, 'b0': b0, 'b1': b1,
                        'nx': nx, 'ny': ny
                    })
                    
    # Sort side walls from back to front
    side_walls.sort(key=lambda f: f['depth'])
    
    # Microcraters and chiseled fissures on the front face
    craters = []
    num_craters = random.randint(16, 26)
    box_min_x = min(p[0] for part in parts for p in part['exterior'])
    box_max_x = max(p[0] for part in parts for p in part['exterior'])
    box_min_y = min(p[1] for part in parts for p in part['exterior'])
    box_max_y = max(p[1] for part in parts for p in part['exterior'])
    
    for _ in range(num_craters):
        cx = random.uniform(box_min_x + 14, box_max_x - 14)
        cy = random.uniform(box_min_y + 14, box_max_y - 14)
        cr = random.uniform(3.5, 12.0)
        craters.append((cx, cy, cr))
        
    cracks = []
    for _ in range(random.randint(4, 7)):
        sx = random.uniform(box_min_x + 15, box_max_x - 15)
        sy = random.uniform(box_min_y + 15, box_max_y - 15)
        ang = random.uniform(0, math.pi * 2)
        c_pts = [(sx, sy)]
        cur_x, cur_y = sx, sy
        for _ in range(random.randint(3, 6)):
            cur_x += math.cos(ang) * random.uniform(14, 30) + random.uniform(-4, 4)
            cur_y += math.sin(ang) * random.uniform(14, 30) + random.uniform(-4, 4)
            c_pts.append((cur_x, cur_y))
            ang += random.uniform(-0.35, 0.35)
        cracks.append(c_pts)
        
    # Scree fragments at footing
    scree = []
    footing_y = box_max_y - 8
    for _ in range(random.randint(12, 18)):
        bx = random.uniform(box_min_x - 15, box_max_x + 15)
        by = footing_y + random.uniform(-6, 26)
        br = random.uniform(3.5, 9.5)
        pts = []
        for i in range(5):
            a = (i / 5.0) * math.pi * 2
            pts.append((bx + br * math.cos(a) * random.uniform(0.7, 1.3),
                        by + br * math.sin(a) * random.uniform(0.7, 1.3)))
        scree.append((bx, by, br, pts))
        
    # Paths for outer front face and inner bevel plateau
    compound_outer_front = []
    compound_inner_plateau = []
    compound_shadow = []
    
    for part in parts:
        compound_outer_front.append(gvs.ring_to_svg_path(part['exterior']))
        for h in part['holes']:
            compound_outer_front.append(gvs.ring_to_svg_path(h))
            
        compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in part['exterior']]))
        for h in part['holes']:
            compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in h]))
            
        bp = part['bevel_poly']
        if bp is not None and not bp.is_empty:
            geoms = [bp] if bp.geom_type == 'Polygon' else list(bp.geoms)
            for g in geoms:
                if g.geom_type == 'Polygon':
                    compound_inner_plateau.append(gvs.ring_to_svg_path(list(g.exterior.coords)))
                    for bh in g.interiors:
                        compound_inner_plateau.append(gvs.ring_to_svg_path(list(bh.coords)))
                        
    outer_front_path = " ".join(compound_outer_front)
    inner_plateau_path = " ".join(compound_inner_plateau)
    shadow_path_data = " ".join(compound_shadow)
    
    pat_id = f"lunar-pat-{seed}"
    clip_outer_id = f"clip-outer-{seed}"
    clip_plateau_id = f"clip-plateau-{seed}"
    bump_filter_id = f"stone-bump-{seed}"
    
    svg = []
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_w} {view_h}" width="{view_w}" height="{view_h}">')
    svg.append('  <defs>')
    # 1. Soft ground shadow blur
    svg.append('    <filter id="shadow-blur" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="11" />')
    svg.append('    </filter>')
    svg.append('    <filter id="scree-shadow" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="3" />')
    svg.append('    </filter>')
    
    # 2. Lunar rock texture pattern
    svg.append(f'    <pattern id="{pat_id}" patternUnits="userSpaceOnUse" width="800" height="800">')
    svg.append(f'      <image href="data:image/jpeg;base64,{tex_b64}" width="800" height="800" preserveAspectRatio="none" />')
    svg.append('    </pattern>')
    
    # 3. High-Contrast 3D Relief Filter for Face & Bevels (Embossing)
    svg.append(f'    <filter id="{bump_filter_id}" x="-10%" y="-10%" width="120%" height="120%">')
    svg.append('      <feColorMatrix type="matrix" values="0.33 0.33 0.33 0 0  0.33 0.33 0.33 0 0  0.33 0.33 0.33 0 0  0 0 0 1 0" result="gray"/>')
    # Diffuse lighting from top-left (azimuth 225, elevation 45)
    svg.append('      <feDiffuseLighting in="gray" surfaceScale="8.5" diffuseConstant="1.45" lighting-color="#ffffff" result="diffLight">')
    svg.append('        <feDistantLight azimuth="225" elevation="45" />')
    svg.append('      </feDiffuseLighting>')
    # Specular glint on ridges
    svg.append('      <feSpecularLighting in="gray" surfaceScale="6.0" specularConstant="0.55" specularExponent="18" lighting-color="#ffffff" result="specLight">')
    svg.append('        <feDistantLight azimuth="225" elevation="52" />')
    svg.append('      </feSpecularLighting>')
    # Composite with source texture
    svg.append('      <feComposite in="SourceGraphic" in2="diffLight" operator="arithmetic" k1="1.35" k2="0.25" k3="0.0" k4="0.0" result="litTex"/>')
    svg.append('      <feComposite in="litTex" in2="specLight" operator="arithmetic" k1="0.0" k2="1.0" k3="0.75" k4="0.0" result="finalBump"/>')
    svg.append('    </filter>')
    
    # Linear gradient for vertical sunlight falloff across the front face
    svg.append('    <linearGradient id="face-sunlight" x1="15%" y1="0%" x2="85%" y2="100%">')
    svg.append('      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.38" />')
    svg.append('      <stop offset="50%" stop-color="#cfd8e8" stop-opacity="0.05" />')
    svg.append('      <stop offset="100%" stop-color="#0a0d14" stop-opacity="0.48" />')
    svg.append('    </linearGradient>')
    
    # Bevel Chamfer Highlight Gradient (Top-Left to Bottom-Right)
    svg.append('    <linearGradient id="bevel-light" x1="0%" y1="0%" x2="100%" y2="100%">')
    svg.append('      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.65" />')
    svg.append('      <stop offset="40%" stop-color="#c5d0e0" stop-opacity="0.20" />')
    svg.append('      <stop offset="80%" stop-color="#0e121a" stop-opacity="0.60" />')
    svg.append('      <stop offset="100%" stop-color="#06080c" stop-opacity="0.85" />')
    svg.append('    </linearGradient>')
    
    svg.append(f'    <clipPath id="{clip_outer_id}">')
    svg.append(f'      <path d="{outer_front_path}" fill-rule="evenodd" />')
    svg.append('    </clipPath>')
    
    if inner_plateau_path:
        svg.append(f'    <clipPath id="{clip_plateau_id}">')
        svg.append(f'      <path d="{inner_plateau_path}" fill-rule="evenodd" />')
        svg.append('    </clipPath>')
    svg.append('  </defs>')
    
    # 1. Monolithic Ground Cast Shadow
    svg.append('  <!-- 1. Monolithic Ground Cast Shadow -->')
    svg.append(f'  <path d="{shadow_path_data}" fill="#040609" fill-opacity="0.65" filter="url(#shadow-blur)" fill-rule="evenodd" />')
    
    # 2. Volumetric Side Walls (Massive Basalt Slabs with Lunar Texture)
    svg.append('  <!-- 2. Volumetric Side Walls with Lunar Rock Texture & Sheared Slabs -->')
    svg.append('  <g id="extrusion-slabs">')
    for w in side_walls:
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in w['pts'])
        # A. Base lunar texture on slab
        svg.append(f'    <polygon points="{pts_str}" fill="url(#{pat_id})" />')
        # B. Directional lighting glaze (no fake wireframe strokes!)
        svg.append(f'    <polygon points="{pts_str}" fill="{w["shade_rgba"]}" />')
        # C. Sunlit rim on top plateau edges
        if w['is_top']:
            p0, p1, b1, b0 = w['pts']
            svg.append(f'    <line x1="{b0[0]:.2f}" y1="{b0[1]:.2f}" x2="{b1[0]:.2f}" y2="{b1[1]:.2f}" stroke="#ffffff" stroke-width="1.8" stroke-opacity="0.90" />')
    # Natural fracture joints between major rock slabs
    for w in side_walls:
        p0, p1, b1, b0 = w['pts']
        # Major vertical fracture at slab joint
        svg.append(f'    <line x1="{p1[0]:.2f}" y1="{p1[1]:.2f}" x2="{b1[0]:.2f}" y2="{b1[1]:.2f}" stroke="#080a0f" stroke-width="1.6" stroke-opacity="0.75" />')
        svg.append(f'    <line x1="{p1[0]-0.8:.2f}" y1="{p1[1]-0.8:.2f}" x2="{b1[0]-0.8:.2f}" y2="{b1[1]-0.8:.2f}" stroke="#ffffff" stroke-width="0.8" stroke-opacity="0.60" />')
    svg.append('  </g>')
    
    # 3. Base Front Face (The Outer Bevel Zone with Relief Bump Mapping)
    svg.append('  <!-- 3. Front Face: Base with 3D Relief Bump Mapping -->')
    svg.append(f'  <path d="{outer_front_path}" fill="url(#{pat_id})" filter="url(#{bump_filter_id})" fill-rule="evenodd" />')
    # Bevel lighting glaze across the whole front face
    svg.append(f'  <path d="{outer_front_path}" fill="url(#bevel-light)" fill-rule="evenodd" />')
    
    # 4. Raised Inner Plateau (True 3D Chiseled Monolith Face)
    if inner_plateau_path:
        svg.append('  <!-- 4. Raised Inner Plateau (Chiseled Face) -->')
        # Inner plateau texture with bump filter
        svg.append(f'  <path d="{inner_plateau_path}" fill="url(#{pat_id})" filter="url(#{bump_filter_id})" fill-rule="evenodd" />')
        # Sunlight gradient on raised plateau
        svg.append(f'  <path d="{inner_plateau_path}" fill="url(#face-sunlight)" fill-rule="evenodd" />')
        # Chiseled ridge highlight between bevel and plateau
        svg.append(f'  <path d="{inner_plateau_path}" fill="none" stroke="#ffffff" stroke-width="1.5" stroke-opacity="0.85" fill-rule="evenodd" />')
        # Soft shadow cast by the inner plateau ridge
        svg.append(f'  <path d="{inner_plateau_path}" fill="none" stroke="#080a10" stroke-width="1.0" stroke-opacity="0.60" fill-rule="evenodd" transform="translate(1.0, 1.2)" />')
        
    # 5. Micro-craters and Chiseled Fractures (clipped to outer face)
    svg.append('  <!-- 5. Micro-craters and Impact Fractures -->')
    svg.append(f'  <g clip-path="url(#{clip_outer_id})">')
    for cx, cy, cr in craters:
        # Deep shadowed crater bowl
        svg.append(f'    <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{cr:.2f}" fill="#10131a" fill-opacity="0.95" />')
        # Stepped crater floor
        svg.append(f'    <circle cx="{cx + 0.6:.2f}" cy="{cy + 0.6:.2f}" r="{cr*0.65:.2f}" fill="#353b47" fill-opacity="0.90" />')
        # Lunar terminator sunlit rim
        svg.append(f'    <circle cx="{cx - 0.9:.2f}" cy="{cy - 0.9:.2f}" r="{cr*0.88:.2f}" fill="none" stroke="#ffffff" stroke-width="2.0" stroke-opacity="0.98" />')
        
    for c_pts in cracks:
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in c_pts)
        # Deep shadow cleft
        svg.append(f'    <polyline points="{pts_str}" fill="none" stroke="#05060a" stroke-width="2.8" stroke-linecap="round" />')
        # Sunward chiseled lip
        pts_rim = " ".join(f"{p[0]-1.0:.2f},{p[1]-1.0:.2f}" for p in c_pts)
        svg.append(f'    <polyline points="{pts_rim}" fill="none" stroke="#ffffff" stroke-width="1.3" stroke-opacity="0.92" />')
    svg.append('  </g>')
    
    # 6. Outer Bevel Sunlit Edge
    svg.append('  <!-- 6. Outer Chiseled Edge Highlights -->')
    svg.append(f'  <path d="{outer_front_path}" fill="none" stroke="#ffffff" stroke-width="2.0" stroke-opacity="0.90" fill-rule="evenodd" />')
    
    # 7. Regolith Scree Fragments at Footing
    svg.append('  <!-- 7. Footing Scree / Basalt Boulders -->')
    svg.append('  <g id="scree-fragments">')
    for bx, by, br, b_pts in scree:
        svg.append(f'    <ellipse cx="{bx + br*0.3:.2f}" cy="{by + br*0.8:.2f}" rx="{br*1.2:.2f}" ry="{br*0.5:.2f}" fill="#050608" fill-opacity="0.75" filter="url(#scree-shadow)" />')
        b_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in b_pts)
        svg.append(f'    <polygon points="{b_str}" fill="url(#{pat_id})" stroke="#e2e8f5" stroke-width="0.7" />')
    svg.append('  </g>')
    
    svg.append('</svg>')
    return "\n".join(svg), view_w, view_h

if __name__ == '__main__':
    print("Generating monolithic chiseled stone U and A...")
    for ch in ['U', 'А']:
        code, vw, vh = create_monolithic_stone_svg(ch, seed=404)
        fname = f"test_monolith_{ch}.svg"
        with open(fname, 'w', encoding='utf-8') as f:
            f.write(code)
        print(f"Generated {fname} ({vw}x{vh})")
