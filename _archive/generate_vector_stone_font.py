import os
import math
import random
import base64
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

def decompose_qcurve(p0, pts):
    """Decomposes a TrueType quadratic spline into standard quadratic beziers."""
    if len(pts) == 1:
        return [(p0, pts[0], pts[0])]
    if len(pts) == 2:
        return [(p0, pts[0], pts[1])]
    
    segments = []
    curr = p0
    off_curves = pts[:-1]
    end_pt = pts[-1]
    
    for i in range(len(off_curves) - 1):
        c1 = off_curves[i]
        c2 = off_curves[i+1]
        mid = ((c1[0] + c2[0]) / 2.0, (c1[1] + c2[1]) / 2.0)
        segments.append((curr, c1, mid))
        curr = mid
    segments.append((curr, off_curves[-1], end_pt))
    return segments

def sample_quad(p0, p1, p2, n=6):
    """Samples n points along a quadratic bezier."""
    pts = []
    for s in range(1, n + 1):
        t = s / float(n)
        x = (1 - t)**2 * p0[0] + 2 * (1 - t) * t * p1[0] + t**2 * p2[0]
        y = (1 - t)**2 * p0[1] + 2 * (1 - t) * t * p1[1] + t**2 * p2[1]
        pts.append((x, y))
    return pts

def polygon_area(ring):
    """Computes signed area of a 2D polygon (positive = clockwise in SVG coordinates)."""
    area = 0.0
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        area += (x1 * y2 - x2 * y1)
    return area / 2.0

def extract_glyph_clean_polygons(font_path, char, samples_per_curve=6):
    """
    Extracts topologically clean, non-overlapping Polygons (exteriors & interiors)
    for any character (including composites like Ё, Й) using TTF decomposing pens and Shapely.
    Coordinates are returned in SVG space (Y down).
    """
    font = TTFont(font_path)
    cmap = font.getBestCmap()
    codepoint = ord(char)
    if codepoint not in cmap:
        raise ValueError(f"Character '{char}' (U+{codepoint:04X}) not found in font.")
    
    glyph_name = cmap[codepoint]
    glyph_set = font.getGlyphSet()
    pen = DecomposingRecordingPen(glyph_set)
    glyph_set[glyph_name].draw(pen)
    
    raw_rings = []
    curr_ring = []
    curr_pt = (0, 0)
    
    for cmd, args in pen.value:
        if cmd == 'moveTo':
            if curr_ring:
                raw_rings.append(curr_ring)
            curr_pt = args[0]
            curr_ring = [curr_pt]
        elif cmd == 'lineTo':
            curr_pt = args[0]
            curr_ring.append(curr_pt)
        elif cmd == 'qCurveTo':
            segs = decompose_qcurve(curr_pt, args)
            for p0, p1, p2 in segs:
                curr_ring.extend(sample_quad(p0, p1, p2, samples_per_curve))
            curr_pt = args[-1]
        elif cmd == 'closePath':
            if curr_ring:
                raw_rings.append(curr_ring)
                curr_ring = []
    if curr_ring:
        raw_rings.append(curr_ring)
        
    # Flip Y to SVG space: (x, -y)
    svg_rings = []
    for r in raw_rings:
        if len(r) >= 3:
            svg_rings.append([(p[0], -p[1]) for p in r])
            
    # Classify by signed area in SVG space:
    # Outer contours have positive area (clockwise in SVG)
    # Inner holes have negative area (counter-clockwise in SVG)
    outer_polys = []
    hole_polys = []
    
    for r in svg_rings:
        area = polygon_area(r)
        p = Polygon(r).buffer(0)
        if not p.is_valid or p.is_empty:
            continue
        if area < 0:
            hole_polys.append(p)
        else:
            outer_polys.append(p)
            
    if not outer_polys and hole_polys:
        # Fallback if font had inverted winding
        outer_polys = hole_polys
        hole_polys = []
        
    poly_outer = unary_union(outer_polys)
    if hole_polys and poly_outer:
        poly_holes = unary_union(hole_polys)
        final_geom = poly_outer.difference(poly_holes)
    else:
        final_geom = poly_outer
        
    # Extract clean list of (exterior_ring, [interior_rings])
    result_polys = []
    if final_geom is not None and not final_geom.is_empty:
        geoms = [final_geom] if final_geom.geom_type == 'Polygon' else list(final_geom.geoms)
        for g in geoms:
            if g.geom_type == 'Polygon':
                ext = list(g.exterior.coords)
                # Ensure exterior is clockwise (positive area in SVG)
                if polygon_area(ext) < 0:
                    ext.reverse()
                holes = []
                for h in g.interiors:
                    h_pts = list(h.coords)
                    # Ensure interior is counter-clockwise (negative area in SVG)
                    if polygon_area(h_pts) > 0:
                        h_pts.reverse()
                    holes.append(h_pts)
                result_polys.append({'exterior': ext, 'interiors': holes})
                
    return result_polys

def resample_ring(ring, step=15.0):
    """Resamples a polygon ring with uniform spacing along the perimeter."""
    if not ring or len(ring) < 3:
        return ring
    
    # Remove duplicate closing point if present
    pts = ring[:-1] if (ring[0] == ring[-1] and len(ring) > 3) else list(ring)
    
    dists = [0.0]
    total_len = 0.0
    for i in range(len(pts)):
        p1 = pts[i]
        p2 = pts[(i + 1) % len(pts)]
        seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        total_len += seg_len
        dists.append(total_len)
        
    num_pts = max(8, int(round(total_len / step)))
    new_ring = []
    
    for k in range(num_pts):
        target_d = (k / float(num_pts)) * total_len
        idx = 0
        while idx < len(dists) - 1 and dists[idx + 1] < target_d:
            idx += 1
        seg_len = dists[idx + 1] - dists[idx]
        t = 0.0 if seg_len < 0.0001 else (target_d - dists[idx]) / seg_len
        p1 = pts[idx % len(pts)]
        p2 = pts[(idx + 1) % len(pts)]
        nx = p1[0] + t * (p2[0] - p1[0])
        ny = p1[1] + t * (p2[1] - p1[1])
        new_ring.append((nx, ny))
        
    return new_ring

def sculpt_rock_ring(ring, is_outer=True, seed=42):
    """
    Applies multi-frequency chiseled rock displacement and corner fractures to a ring.
    Uses outward normal for consistent deformation.
    """
    random.seed(seed)
    n = len(ring)
    res = []
    
    oct1 = [random.uniform(-1.0, 1.0) for _ in range(n)]
    oct2 = [random.uniform(-1.0, 1.0) for _ in range(n)]
    
    disp_scale = 8.5 if is_outer else 3.8
    
    for i in range(n):
        p0 = ring[(i - 1 + n) % n]
        p1 = ring[i]
        p2 = ring[(i + 1) % n]
        
        dx = p2[0] - p0[0]
        dy = p2[1] - p0[1]
        length = math.hypot(dx, dy)
        if length < 0.0001:
            nx, ny = 0.0, -1.0
        else:
            # Outward normal for clockwise SVG ring
            nx = dy / length
            ny = -dx / length
            
        d1 = oct1[i] * disp_scale
        d2 = oct2[i] * (disp_scale * 0.35)
        
        chip = 0.0
        if is_outer and (i % 8 == 0) and (random.random() < 0.40):
            chip = -random.uniform(4.0, 12.0)
            
        total_disp = d1 + d2 + chip
        if not is_outer:
            total_disp = -abs(total_disp) * 0.55
            
        rx = p1[0] + nx * total_disp
        ry = p1[1] + ny * total_disp
        res.append((round(rx, 2), round(ry, 2)))
        
    return res

def ring_to_svg_path(ring):
    """Converts a list of (x,y) points into an SVG path data string."""
    if not ring:
        return ""
    d = [f"M {ring[0][0]:.2f} {ring[0][1]:.2f}"]
    for p in ring[1:]:
        d.append(f"L {p[0]:.2f} {p[1]:.2f}")
    d.append("Z")
    return " ".join(d)

def generate_vector_stone_letter_svg(char, font_path='fonts/Exo2-Black.ttf', tex_path='textures/lunar_macro_surface.jpg', seed=101):
    """
    Generates a production-quality, fully scalable 3D stone letter in SVG format.
    """
    clean_polys = extract_glyph_clean_polygons(font_path, char)
    if not clean_polys:
        raise ValueError(f"Could not extract geometry for character '{char}'")
        
    # Calculate bounding box of all raw polygons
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
    
    # 3D Extrusion settings (Monolith standing upright, light from top-left)
    ext_depth = 46.0
    ext_angle = math.radians(62)  # towards top-right (~2 o'clock)
    dx = ext_depth * math.cos(ext_angle)
    dy = -ext_depth * math.sin(ext_angle)
    
    sh_len = 65.0
    sh_dx = sh_len * 1.15
    sh_dy = sh_len * 1.50
    
    padding = 70.0
    view_w = int(gw + abs(dx) + abs(sh_dx) + padding * 2)
    view_h = int(gh + abs(dy) + abs(sh_dy) + padding * 2)
    
    offset_x = padding - min_x
    offset_y = padding + abs(dy) - min_y
    
    # Resample and sculpt each polygon's exterior and interiors
    sculpted_polys = []
    poly_seed = seed
    for idx, cp in enumerate(clean_polys):
        # Shift to centered viewport
        ext_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in cp['exterior']]
        ext_resampled = resample_ring(ext_shifted, step=15.0)
        ext_sculpted = sculpt_rock_ring(ext_resampled, is_outer=True, seed=poly_seed + idx * 43)
        
        sculpted_holes = []
        for h_idx, hole in enumerate(cp['interiors']):
            h_shifted = [(p[0] + offset_x, p[1] + offset_y) for p in hole]
            h_resampled = resample_ring(h_shifted, step=13.0)
            h_sculpted = sculpt_rock_ring(h_resampled, is_outer=False, seed=poly_seed + 100 + h_idx * 29)
            sculpted_holes.append(h_sculpted)
            
        sculpted_polys.append({
            'exterior': ext_sculpted,
            'interiors': sculpted_holes
        })
        
    # Light direction: (-0.6, -0.8) from top-left
    lx, ly = -0.6, -0.8
    l_len = math.hypot(lx, ly)
    lx /= l_len; ly /= l_len
    
    extruded_facets = []
    
    for cp in sculpted_polys:
        # 1. Outer boundary extrusion
        r = cp['exterior']
        n = len(r)
        for i in range(n):
            p0 = r[i]
            p1 = r[(i + 1) % n]
            
            seg_x = p1[0] - p0[0]
            seg_y = p1[1] - p0[1]
            seg_len = math.hypot(seg_x, seg_y)
            if seg_len < 0.001:
                continue
            
            # Outward normal
            nx = seg_y / seg_len
            ny = -seg_x / seg_len
            
            # Visibility test with extrusion vector
            vis = nx * dx + ny * dy
            if vis > 0.05:
                b0 = (p0[0] + dx, p0[1] + dy)
                b1 = (p1[0] + dx, p1[1] + dy)
                
                dot_l = nx * lx + ny * ly
                intensity = max(0.0, min(1.0, 0.45 + 0.55 * dot_l))
                
                if ny < -0.4:  # Top facing surface - highlight
                    r_c = int(185 + intensity * 60)
                    g_c = int(192 + intensity * 58)
                    b_c = int(205 + intensity * 50)
                elif nx < -0.2: # Left facing surface - diffuse sunlight
                    r_c = int(120 + intensity * 60)
                    g_c = int(128 + intensity * 60)
                    b_c = int(140 + intensity * 60)
                else:          # Shadowed wall
                    r_c = int(35 + intensity * 50)
                    g_c = int(38 + intensity * 52)
                    b_c = int(45 + intensity * 55)
                    
                color_hex = f"#{r_c:02x}{g_c:02x}{b_c:02x}"
                extruded_facets.append({
                    'pts': [p0, p1, b1, b0],
                    'color': color_hex,
                    'depth': (p0[1] + p1[1]) / 2.0
                })
                
        # 2. Inner hole walls extrusion (visible inside counters)
        for hole in cp['interiors']:
            hn = len(hole)
            for i in range(hn):
                p0 = hole[i]
                p1 = hole[(i + 1) % hn]
                
                seg_x = p1[0] - p0[0]
                seg_y = p1[1] - p0[1]
                seg_len = math.hypot(seg_x, seg_y)
                if seg_len < 0.001:
                    continue
                
                # Normal pointing into hole
                nx = seg_y / seg_len
                ny = -seg_x / seg_len
                
                # In hole, we see the inner walls facing the camera/extrusion
                vis = nx * dx + ny * dy
                if vis > 0.05:
                    b0 = (p0[0] + dx, p0[1] + dy)
                    b1 = (p1[0] + dx, p1[1] + dy)
                    
                    dot_l = nx * lx + ny * ly
                    intensity = max(0.0, min(1.0, 0.35 + 0.65 * dot_l))
                    
                    if dot_l > 0.2: # Sunlit inner wall
                        r_c = int(140 + intensity * 70)
                        g_c = int(145 + intensity * 70)
                        b_c = int(155 + intensity * 65)
                    else:          # Shadowed inner wall
                        r_c = int(25 + intensity * 35)
                        g_c = int(28 + intensity * 38)
                        b_c = int(35 + intensity * 40)
                        
                    color_hex = f"#{r_c:02x}{g_c:02x}{b_c:02x}"
                    extruded_facets.append({
                        'pts': [p0, p1, b1, b0],
                        'color': color_hex,
                        'depth': (p0[1] + p1[1]) / 2.0
                    })
                    
    # Sort facets by Y
    extruded_facets.sort(key=lambda f: f['depth'])
    
    # Micro-craters on front face (deterministic vector circles)
    random.seed(seed * 73)
    craters = []
    num_craters = random.randint(14, 22)
    box_min_x = min(p[0] for cp in sculpted_polys for p in cp['exterior'])
    box_max_x = max(p[0] for cp in sculpted_polys for p in cp['exterior'])
    box_min_y = min(p[1] for cp in sculpted_polys for p in cp['exterior'])
    box_max_y = max(p[1] for cp in sculpted_polys for p in cp['exterior'])
    
    for _ in range(num_craters):
        cx = random.uniform(box_min_x + 15, box_max_x - 15)
        cy = random.uniform(box_min_y + 15, box_max_y - 15)
        cr = random.uniform(3.5, 10.0)
        craters.append((cx, cy, cr))
        
    # Rock Fissures & Cracks (vector polylines)
    cracks = []
    num_cracks = random.randint(3, 5)
    for _ in range(num_cracks):
        sx = random.uniform(box_min_x + 20, box_max_x - 20)
        sy = random.uniform(box_min_y + 20, box_max_y - 20)
        ang = random.uniform(0, math.pi * 2)
        c_pts = [(sx, sy)]
        cur_x, cur_y = sx, sy
        for _ in range(random.randint(3, 5)):
            cur_x += math.cos(ang) * random.uniform(14, 26) + random.uniform(-4, 4)
            cur_y += math.sin(ang) * random.uniform(14, 26) + random.uniform(-4, 4)
            c_pts.append((cur_x, cur_y))
            ang += random.uniform(-0.35, 0.35)
        cracks.append(c_pts)
        
    # Scree / Rock Rubble at Footing
    scree = []
    footing_y = box_max_y - 10
    for _ in range(random.randint(8, 14)):
        bx = random.uniform(box_min_x - 10, box_max_x + 10)
        by = footing_y + random.uniform(-6, 22)
        br = random.uniform(3.0, 7.5)
        pts = []
        for i in range(5):
            a = (i / 5.0) * math.pi * 2
            pts.append((bx + br * math.cos(a) * random.uniform(0.7, 1.3),
                        by + br * math.sin(a) * random.uniform(0.7, 1.3)))
        scree.append((bx, by, br, pts))
        
    # Base64 embed lunar rock texture
    with open(tex_path, 'rb') as f:
        tex_b64 = base64.b64encode(f.read()).decode('utf-8')
        
    # Build front face compound path (with holes)
    compound_front_path = []
    for cp in sculpted_polys:
        compound_front_path.append(ring_to_svg_path(cp['exterior']))
        for h in cp['interiors']:
            compound_front_path.append(ring_to_svg_path(h))
    front_path_data = " ".join(compound_front_path)
    
    # Shadow path: shifted compound path
    compound_shadow_path = []
    for cp in sculpted_polys:
        compound_shadow_path.append(ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in cp['exterior']]))
        for h in cp['interiors']:
            compound_shadow_path.append(ring_to_svg_path([(p[0] + sh_dx, p[1] + sh_dy) for p in h]))
    shadow_path_data = " ".join(compound_shadow_path)
    
    # Compose SVG document
    clip_id = f"clip-face-{ord(char)}-{seed}"
    pat_id = f"lunar-rock-pat-{ord(char)}-{seed}"
    
    svg = []
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_w} {view_h}" width="{view_w}" height="{view_h}">')
    svg.append('  <defs>')
    svg.append('    <filter id="shadow-blur" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="9" />')
    svg.append('    </filter>')
    svg.append('    <filter id="scree-shadow" x="-30%" y="-30%" width="160%" height="160%">')
    svg.append('      <feGaussianBlur stdDeviation="2.5" />')
    svg.append('    </filter>')
    svg.append(f'    <pattern id="{pat_id}" patternUnits="userSpaceOnUse" width="800" height="800">')
    svg.append(f'      <image href="data:image/jpeg;base64,{tex_b64}" width="800" height="800" preserveAspectRatio="none" />')
    svg.append('    </pattern>')
    svg.append(f'    <clipPath id="{clip_id}">')
    svg.append(f'      <path d="{front_path_data}" fill-rule="evenodd" />')
    svg.append('    </clipPath>')
    svg.append('  </defs>')
    
    # 1. Ground Cast Shadow Layer
    svg.append('  <!-- 1. Soft Ground Cast Shadow -->')
    svg.append(f'  <path d="{shadow_path_data}" fill="#06080c" fill-opacity="0.55" filter="url(#shadow-blur)" fill-rule="evenodd" />')
    
    # 2. 3D Extrusion Side Wall Facets
    svg.append('  <!-- 2. Volumetric 3D Rock Facets (Bedrock Strata) -->')
    svg.append('  <g id="extrusion-facets">')
    for f in extruded_facets:
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in f['pts'])
        svg.append(f'    <polygon points="{pts_str}" fill="{f["color"]}" stroke="{f["color"]}" stroke-width="0.75" />')
    svg.append('  </g>')
    
    # 3. Front Face with Texture & Chiseled Contours
    svg.append('  <!-- 3. Front Face (Lunar Rock Anorthosite) -->')
    svg.append(f'  <path d="{front_path_data}" fill="url(#{pat_id})" fill-rule="evenodd" />')
    svg.append(f'  <path d="{front_path_data}" fill="#dbe3ef" fill-opacity="0.28" fill-rule="evenodd" />')
    
    # Craters & Cracks (strictly clipped to front face)
    svg.append(f'  <g clip-path="url(#{clip_id})">')
    for cx, cy, cr in craters:
        svg.append(f'    <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{cr:.2f}" fill="#242832" fill-opacity="0.80" />')
        svg.append(f'    <circle cx="{cx + 0.4:.2f}" cy="{cy + 0.4:.2f}" r="{cr*0.7:.2f}" fill="#586274" fill-opacity="0.85" />')
        svg.append(f'    <circle cx="{cx - 0.7:.2f}" cy="{cy - 0.7:.2f}" r="{cr*0.85:.2f}" fill="none" stroke="#ffffff" stroke-width="1.6" stroke-opacity="0.90" />')
        
    for c_pts in cracks:
        pts_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in c_pts)
        svg.append(f'    <polyline points="{pts_str}" fill="none" stroke="#12151c" stroke-width="2.2" stroke-linecap="round" />')
        pts_rim = " ".join(f"{p[0]-0.8:.2f},{p[1]-0.8:.2f}" for p in c_pts)
        svg.append(f'    <polyline points="{pts_rim}" fill="none" stroke="#f0f5ff" stroke-width="1.0" stroke-opacity="0.85" />')
    svg.append('  </g>')
    
    # 4. Chiseled Bevel Highlights along contours
    svg.append('  <!-- 4. Chiseled Edge Highlights -->')
    svg.append(f'  <path d="{front_path_data}" fill="none" stroke="#ffffff" stroke-width="1.8" stroke-opacity="0.85" fill-rule="evenodd" />')
    
    # 5. Scree / Boulders at Footing
    svg.append('  <!-- 5. Footing Regolith Scree -->')
    svg.append('  <g id="scree-fragments">')
    for bx, by, br, b_pts in scree:
        svg.append(f'    <ellipse cx="{bx + br*0.3:.2f}" cy="{by + br*0.8:.2f}" rx="{br*1.2:.2f}" ry="{br*0.5:.2f}" fill="#080a0e" fill-opacity="0.65" filter="url(#scree-shadow)" />')
        b_str = " ".join(f"{p[0]:.2f},{p[1]:.2f}" for p in b_pts)
        svg.append(f'    <polygon points="{b_str}" fill="#a6b0c0" stroke="#dbe3f0" stroke-width="0.8" />')
    svg.append('  </g>')
    
    svg.append('</svg>')
    return "\n".join(svg), view_w, view_h

if __name__ == '__main__':
    print("Testing vector stone letter generation...")
    svg_code, vw, vh = generate_vector_stone_letter_svg('А', seed=101)
    with open('test_vector_stone_A.svg', 'w', encoding='utf-8') as f:
        f.write(svg_code)
    print(f"Generated test_vector_stone_A.svg ({vw}x{vh})")
