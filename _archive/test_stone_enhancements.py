import math
import random
import base64
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import generate_vector_stone_font as gvs

def create_enhanced_stone_svg(char='A', font_path='fonts/Exo2-Black.ttf', tex_path='textures/lunar_macro_surface.jpg', seed=101):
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
    
    padding = 80.0
    ext_angle = math.radians(62)
    # Varying extrusion depth: mean 55px, ranging from 35 to 75px
    mean_depth = 55.0
    dx_base = mean_depth * math.cos(ext_angle)
    dy_base = -mean_depth * math.sin(ext_angle)
    
    sh_len = 75.0
    sh_dx = sh_len * 1.15
    sh_dy = sh_len * 1.50
    
    view_w = int(gw + abs(dx_base) + abs(sh_dx) + padding * 2)
    view_h = int(gh + abs(dy_base) + abs(sh_dy) + padding * 2)
    
    offset_x = padding - min_x
    offset_y = padding + abs(dy_base) - min_y
    
    # Process each polygon part
    # For realistic chiseled look:
    # 1. Base outer boundary (outer footing)
    # 2. Beveled inner plateau (buffer -12px)
    # 3. Side extrusion walls with varying shear planes and rock texture
    
    sculpted_parts = []
    for p_idx, cp in enumerate(clean_polys):
        ext_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in cp['exterior']]
        ext_poly = Polygon(ext_shifted)
        
        # Resample outer contour
        ext_resampled = gvs.resample_ring(ext_shifted, step=18.0)
        
        # Sculpt outer edge: varied chisel chips and sheared planes
        n_pts = len(ext_resampled)
        # Generate macro shear noise (large chunks sheared off)
        macro_shear = [random.uniform(-1.0, 1.0) for _ in range(n_pts)]
        micro_noise = [random.uniform(-1.0, 1.0) for _ in range(n_pts)]
        
        # Vary extrusion depth per segment (broken and sheared rock planes)
        # Group adjacent segments into distinct rock slabs (3 to 6 segments per slab)
        slab_depths = []
        cur_depth = mean_depth
        for i in range(n_pts):
            if i % 4 == 0:
                # New rock slab depth: sheared plane or protruding terrace
                cur_depth = mean_depth + random.choice([-18, -8, 0, 12, 22])
            slab_depths.append(cur_depth)
            
        ext_sculpted = []
        ext_back = []
        
        for i in range(n_pts):
            p0 = ext_resampled[(i - 1 + n_pts) % n_pts]
            p1 = ext_resampled[i]
            p2 = ext_resampled[(i + 1) % n_pts]
            
            dx_seg = p2[0] - p0[0]
            dy_seg = p2[1] - p0[1]
            seg_len = math.hypot(dx_seg, dy_seg)
            if seg_len < 0.0001:
                nx, ny = 0.0, -1.0
            else:
                nx = dy_seg / seg_len
                ny = -dx_seg / seg_len
                
            # Sheared corner chip or fracture
            disp = macro_shear[i] * 9.0 + micro_noise[i] * 4.0
            if i % 7 == 0 and random.random() < 0.5:
                disp -= random.uniform(6.0, 16.0) # deep angular bite
                
            fx = p1[0] + nx * disp
            fy = p1[1] + ny * disp
            ext_sculpted.append((round(fx, 2), round(fy, 2)))
            
            # Back point with varied slab depth
            d = slab_depths[i]
            bx = fx + d * math.cos(ext_angle) + random.uniform(-3, 3)
            by = fy - d * math.sin(ext_angle) + random.uniform(-3, 3)
            ext_back.append((round(bx, 2), round(by, 2)))
            
        # Also process holes
        sculpted_holes = []
        holes_back = []
        for h_idx, hole in enumerate(cp['interiors']):
            h_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in hole]
            h_resampled = gvs.resample_ring(h_shifted, step=14.0)
            hn = len(h_resampled)
            h_sculpted = []
            h_b = []
            for i in range(hn):
                p0 = h_resampled[(i - 1 + hn) % hn]
                p1 = h_resampled[i]
                p2 = h_resampled[(i + 1) % hn]
                dx_seg = p2[0] - p0[0]
                dy_seg = p2[1] - p0[1]
                l = math.hypot(dx_seg, dy_seg)
                nx = dy_seg / l if l > 0.001 else 0.0
                ny = -dx_seg / l if l > 0.001 else -1.0
                disp = -abs(random.uniform(1.0, 5.0))
                fx = p1[0] + nx * disp
                fy = p1[1] + ny * disp
                h_sculpted.append((round(fx, 2), round(fy, 2)))
                d = mean_depth * 0.85
                bx = fx + d * math.cos(ext_angle)
                by = fy - d * math.sin(ext_angle)
                h_b.append((round(bx, 2), round(by, 2)))
            sculpted_holes.append(h_sculpted)
            holes_back.append(h_b)
            
        sculpted_parts.append({
            'front_ext': ext_sculpted,
            'back_ext': ext_back,
            'front_holes': sculpted_holes,
            'back_holes': holes_back,
            'slab_depths': slab_depths
        })
        
    # Read texture base64
    with open(tex_path, 'rb') as f:
        tex_b64 = base64.b64encode(f.read()).decode('utf-8')
        
    # Sun light direction: (-0.65, -0.76)
    lx, ly = -0.65, -0.76
    
    # Side facets (extrusion side walls)
    # Each facet will have:
    # 1. Base lunar rock texture fill
    # 2. Lighting & strata shading overlay
    side_facets = []
    
    for sp in sculpted_parts:
        f_ext = sp['front_ext']
        b_ext = sp['back_ext']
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
            vis = nx * dx_base + ny * dy_base
            if vis > 0.04:
                dot_l = nx * lx + ny * ly
                intensity = max(0.0, min(1.0, 0.40 + 0.60 * dot_l))
                
                # Facet classification:
                # Top sheared face: intensely sunlit
                # Left diffuse face: medium stone
                # Right shadowed wall: deep basalt shade
                if ny < -0.35:
                    shade_color = f"rgba(255, 255, 255, {0.35 + intensity * 0.45:.2f})"
                    tone_mult = 1.3
                elif nx < -0.2:
                    shade_color = f"rgba(180, 195, 215, {0.20 + intensity * 0.35:.2f})"
                    tone_mult = 1.0
                else:
                    shade_color = f"rgba(10, 12, 18, {0.75 - intensity * 0.35:.2f})"
                    tone_mult = 0.4
                    
                side_facets.append({
                    'pts': [p0, p1, b1, b0],
                    'depth': (p0[1] + p1[1]) / 2.0,
                    'shade_color': shade_color,
                    'is_top': ny < -0.35,
                    'dot_l': dot_l,
                    'tone_mult': tone_mult
                })
                
        # Inner holes side facets
        for h_idx in range(len(sp['front_holes'])):
            f_h = sp['front_holes'][h_idx]
            b_h = sp['back_holes'][h_idx]
            hn = len(f_h)
            for i in range(hn):
                p0 = f_h[i]
                p1 = f_h[(i + 1) % hn]
                b0 = b_h[i]
                b1 = b_h[(i + 1) % hn]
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
                        shade_color = "rgba(220, 230, 245, 0.45)"
                    else:
                        shade_color = "rgba(12, 14, 20, 0.85)"
                    side_facets.append({
                        'pts': [p0, p1, b1, b0],
                        'depth': (p0[1] + p1[1]) / 2.0,
                        'shade_color': shade_color,
                        'is_top': False,
                        'dot_l': dot_l,
                        'tone_mult': 0.6
                    })
                    
    side_facets.sort(key=lambda f: f['depth'])
    
    # Microcraters & cracks on front face
    craters = []
    num_craters = random.randint(16, 26)
    box_min_x = min(p[0] for sp in sculpted_parts for p in sp['front_ext'])
    box_max_x = max(p[0] for sp in sculpted_parts for p in sp['front_ext'])
    box_min_y = min(p[1] for sp in sculpted_parts for p in sp['front_ext'])
    box_max_y = max(p[1] for sp in sculpted_parts for p in sp['front_ext'])
    
    for _ in range(num_craters):
        cx = random.uniform(box_min_x + 12, box_max_x - 12)
        cy = random.uniform(box_min_y + 12, box_max_y - 12)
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
            cur_x += math.cos(ang) * random.uniform(14, 28) + random.uniform(-4, 4)
            cur_y += math.sin(ang) * random.uniform(14, 28) + random.uniform(-4, 4)
            c_pts.append((cur_x, cur_y))
            ang += random.uniform(-0.4, 0.4)
        cracks.append(c_pts)
        
    # Scree fragments at footing
    scree = []
    footing_y = box_max_y - 8
    for _ in range(random.randint(10, 18)):
        bx = random.uniform(box_min_x - 15, box_max_x + 15)
        by = footing_y + random.uniform(-6, 26)
        br = random.uniform(3.0, 9.0)
        pts = []
        for i in range(5):
            a = (i / 5.0) * math.pi * 2
            pts.append((bx + br * math.cos(a) * random.uniform(0.7, 1.3),
                        by + br * math.sin(a) * random.uniform(0.7, 1.3)))
        scree.append((bx, by, br, pts))
        
    # Compound SVG paths
    compound_front = []
    for sp in sculpted_parts:
        compound_front.append(gvs.ring_to_svg_path(sp['front_ext']))
        for h in sp['front_holes']:
            compound_front.append(gvs.ring_to_svg_path(h))
    front_path_data = " ".join(compound_front)
    
    compound_shadow = []
    for sp in sculpted_parts:
        compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in sp['front_ext']]))
        for h in sp['front_holes']:
            compound_shadow.append(gvs.ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in h]))
    shadow_path_data = " ".join(compound_shadow)
    
    # SVG document with ADVANCED 3D RELIEF FILTER & TEXTURED FACETS
    pat_id = f"lunar-pat-{seed}"
    clip_id = f"clip-front-{seed}"
    bump_filter_id = f"stone-relief-{seed}"
    
    svg = []
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_w} {view_h}" width="{view_w}" height="{view_h}">')
    svg.append('  <defs>')
    # 1. Soft shadow filter
    svg.append('    <filter id="shadow-blur" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="10" />')
    svg.append('    </filter>')
    svg.append('    <filter id="scree-shadow" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="3" />')
    svg.append('    </filter>')
    
    # 2. Lunar rock texture pattern
    svg.append(f'    <pattern id="{pat_id}" patternUnits="userSpaceOnUse" width="800" height="800">')
    svg.append(f'      <image href="data:image/jpeg;base64,{tex_b64}" width="800" height="800" preserveAspectRatio="none" />')
    svg.append('    </pattern>')
    
    # 3. Dynamic Pseudo-Relief / Bump Lighting Filter for front face
    svg.append(f'    <filter id="{bump_filter_id}" x="-10%" y="-10%" width="120%" height="120%">')
    # Extract luminance as height map
    svg.append('      <feColorMatrix type="matrix" values="0.33 0.33 0.33 0 0  0.33 0.33 0.33 0 0  0.33 0.33 0.33 0 0  0 0 0 1 0" result="gray"/>')
    # Diffuse bump lighting: Sun from upper-left (azimuth 225, elevation 48)
    svg.append('      <feDiffuseLighting in="gray" surfaceScale="7.5" diffuseConstant="1.35" lighting-color="#ffffff" result="diffuseBump">')
    svg.append('        <feDistantLight azimuth="225" elevation="48" />')
    svg.append('      </feDiffuseLighting>')
    # Specular glint on sharp rock ridges
    svg.append('      <feSpecularLighting in="gray" surfaceScale="5.0" specularConstant="0.45" specularExponent="16" lighting-color="#ffffff" result="specularBump">')
    svg.append('        <feDistantLight azimuth="225" elevation="55" />')
    svg.append('      </feSpecularLighting>')
    # Composite bump light with original graphic texture
    svg.append('      <feComposite in="SourceGraphic" in2="diffuseBump" operator="arithmetic" k1="1.25" k2="0.30" k3="0.0" k4="0.0" result="litTexture"/>')
    svg.append('      <feComposite in="litTexture" in2="specularBump" operator="arithmetic" k1="0.0" k2="1.0" k3="0.65" k4="0.0" result="finalBump"/>')
    svg.append('    </filter>')
    
    # Linear gradient for vertical sunlight falloff across the front face
    svg.append('    <linearGradient id="face-sunlight" x1="20%" y1="0%" x2="80%" y2="100%">')
    svg.append('      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.35" />')
    svg.append('      <stop offset="60%" stop-color="#d0d9e8" stop-opacity="0.08" />')
    svg.append('      <stop offset="100%" stop-color="#121620" stop-opacity="0.40" />')
    svg.append('    </linearGradient>')
    
    # Clip path
    svg.append(f'    <clipPath id="{clip_id}">')
    svg.append(f'      <path d="{front_path_data}" fill-rule="evenodd" />')
    svg.append('    </clipPath>')
    svg.append('  </defs>')
    
    # LAYER 1: Ground cast shadow
    svg.append('  <!-- 1. Deep Monolithic Ground Shadow -->')
    svg.append(f'  <path d="{shadow_path_data}" fill="#05070a" fill-opacity="0.62" filter="url(#shadow-blur)" fill-rule="evenodd" />')
    
    # LAYER 2: 3D Side Walls (Extrusion) WITH LUNAR ROCK STRUCTURE & STRATA
    svg.append('  <!-- 2. Volumetric 3D Rock Facets with Lunar Basalt Structure -->')
    svg.append('  <g id="extrusion-facets">')
    for f in side_facets:
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in f['pts'])
        # A. Base lunar texture on facet
        svg.append(f'    <polygon points="{pts_str}" fill="url(#{pat_id})" />')
        # B. Directional lighting & basalt shade overlay
        svg.append(f'    <polygon points="{pts_str}" fill="{f["shade_color"]}" stroke="#1e222d" stroke-width="0.8" />')
        # C. Basalt strata striation lines across the side depth
        p0, p1, b1, b0 = f['pts']
        # Mid-strata line
        m0 = ((p0[0] + b0[0]) / 2.0, (p0[1] + b0[1]) / 2.0)
        m1 = ((p1[0] + b1[0]) / 2.0, (p1[1] + b1[1]) / 2.0)
        svg.append(f'    <line x1="{m0[0]:.2f}" y1="{m0[1]:.2f}" x2="{m1[0]:.2f}" y2="{m1[1]:.2f}" stroke="#0b0e14" stroke-width="1.2" stroke-opacity="0.65" stroke-dasharray="8 4 12 3" />')
        if f['is_top']:
            # Sunlit rim highlight on top facets
            svg.append(f'    <line x1="{b0[0]:.2f}" y1="{b0[1]:.2f}" x2="{b1[0]:.2f}" y2="{b1[1]:.2f}" stroke="#ffffff" stroke-width="1.5" stroke-opacity="0.85" />')
    svg.append('  </g>')
    
    # LAYER 3: Front Face WITH 3D PSEUDO-RELIEF BUMP MAPPING
    svg.append('  <!-- 3. Front Face with True 3D Pseudo-Relief Bump Mapping -->')
    # A. Relief-mapped lunar rock surface
    svg.append(f'  <path d="{front_path_data}" fill="url(#{pat_id})" filter="url(#{bump_filter_id})" fill-rule="evenodd" />')
    # B. Vertical sunlight gradient overlay
    svg.append(f'  <path d="{front_path_data}" fill="url(#face-sunlight)" fill-rule="evenodd" />')
    
    # LAYER 4: Micro-craters and Chiseled Fractures (clipped to front face)
    svg.append(f'  <g clip-path="url(#{clip_id})">')
    for cx, cy, cr in craters:
        # Deep shadowed crater bowl
        svg.append(f'    <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{cr:.2f}" fill="#161a22" fill-opacity="0.92" />')
        # Stepped crater floor
        svg.append(f'    <circle cx="{cx + 0.5:.2f}" cy="{cy + 0.5:.2f}" r="{cr*0.68:.2f}" fill="#3e4654" fill-opacity="0.88" />')
        # Harsh sunlit rim (lunar terminator effect)
        svg.append(f'    <circle cx="{cx - 0.8:.2f}" cy="{cy - 0.8:.2f}" r="{cr*0.88:.2f}" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-opacity="0.95" />')
        
    for c_pts in cracks:
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in c_pts)
        # Deep shadow cleft
        svg.append(f'    <polyline points="{pts_str}" fill="none" stroke="#080a0f" stroke-width="2.6" stroke-linecap="round" />')
        # Bright sunward chiseled lip
        pts_rim = " ".join(f"{p[0]-1.0:.2f},{p[1]-1.0:.2f}" for p in c_pts)
        svg.append(f'    <polyline points="{pts_rim}" fill="none" stroke="#ffffff" stroke-width="1.2" stroke-opacity="0.90" />')
    svg.append('  </g>')
    
    # LAYER 5: Chiseled Chamfer / Bevel Highlight along the front contour
    svg.append('  <!-- 5. Chiseled Bevel / Chamfer Contour -->')
    svg.append(f'  <path d="{front_path_data}" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-opacity="0.92" fill-rule="evenodd" />')
    # Inner dark shadow crease along bottom/right edge
    svg.append(f'  <path d="{front_path_data}" fill="none" stroke="#0e1118" stroke-width="1.2" stroke-opacity="0.70" fill-rule="evenodd" transform="translate(1.0, 1.0)" />')
    
    # LAYER 6: Footing Scree / Boulders
    svg.append('  <!-- 6. Regolith Scree Fragments at Footing -->')
    svg.append('  <g id="scree-fragments">')
    for bx, by, br, b_pts in scree:
        svg.append(f'    <ellipse cx="{bx + br*0.3:.2f}" cy="{by + br*0.8:.2f}" rx="{br*1.2:.2f}" ry="{br*0.5:.2f}" fill="#06070a" fill-opacity="0.75" filter="url(#scree-shadow)" />')
        b_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in b_pts)
        svg.append(f'    <polygon points="{b_str}" fill="url(#{pat_id})" stroke="#e2e8f5" stroke-width="0.8" />')
    svg.append('  </g>')
    
    svg.append('</svg>')
    return "\n".join(svg), view_w, view_h

if __name__ == '__main__':
    print("Generating enhanced 3D stone letters A and U...")
    for ch in ['А', 'U']:
        code, vw, vh = create_enhanced_stone_svg(ch, seed=202)
        out_name = f"test_enhanced_{ch}.svg"
        with open(out_name, 'w', encoding='utf-8') as f:
            f.write(code)
        print(f"Generated {out_name} ({vw}x{vh})")
