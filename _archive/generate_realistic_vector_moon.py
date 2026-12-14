import math
import random
from PIL import Image, ImageDraw, ImageFilter

def generate_realistic_vector_moon(W=2048, H=1024):
    print("Generating authentic vector lunar surface...")
    
    # 1. Base Albedo: Lunar Highlands (silvery-gray anorthosite, ~75 albedo)
    # and subtle large-scale crust variation
    albedo = Image.new('L', (W, H), 92)
    heightmap = Image.new('L', (W, H), 128) # 128 is ground level
    
    draw_alb = ImageDraw.Draw(albedo)
    draw_h = ImageDraw.Draw(heightmap)
    
    # 2. Lunar Maria (Dark basalt seas)
    # Geographic definitions: (lon, lat, rx, ry, angle, depth, dark_level)
    maria = [
        # Oceanus Procellarum (Ocean of Storms)
        (-45, 18, 52, 42, 15, 20, 48),
        (-55, -8, 38, 32, -10, 18, 46),
        # Mare Imbrium (Sea of Rains - massive circular impact basin)
        (-16, 36, 34, 28, 0, 24, 42),
        # Mare Serenitatis (Sea of Serenity)
        (18, 28, 22, 20, 5, 20, 44),
        # Mare Tranquillitatis (Sea of Tranquility - Apollo 11)
        (31, 8, 26, 22, -15, 18, 40),
        # Mare Fecunditatis
        (51, -4, 24, 20, 25, 16, 48),
        # Mare Crisium (isolated sharp circular sea)
        (59, 17, 16, 15, 0, 22, 38),
        # Mare Nubium
        (-16, -21, 24, 18, 10, 18, 46),
        # Mare Humorum
        (-39, -24, 15, 15, 0, 20, 42),
        # Mare Nectaris
        (35, -15, 16, 15, 0, 18, 44),
        # Mare Frigoris (northern elongated sea)
        (0, 56, 60, 9, 0, 14, 52),
        # Mare Orientale (concentric ring basin on far western limb)
        (-94, -19, 18, 18, 0, 26, 40),
        # Mare Moscoviense (Far side sea)
        (147, 27, 14, 12, 0, 20, 46),
        # South Pole-Aitken Basin (Huge far side dark basin)
        (170, -50, 50, 35, 20, 22, 54),
    ]
    
    for lon, lat, rx_deg, ry_deg, ang, depth, dark in maria:
        cx = int((lon + 180) / 360 * W)
        cy = int((90 - lat) / 180 * H)
        rx = int(rx_deg / 360 * W)
        ry = int(ry_deg / 180 * H)
        
        # Draw soft organic basin
        for step in range(5):
            f = 1.0 - step * 0.16
            cur_rx = int(rx * f)
            cur_ry = int(ry * f)
            val_a = int(dark + (92 - dark) * (step / 5.0))
            val_h = int(128 - depth * (1.0 - step / 5.0))
            draw_alb.ellipse([cx - cur_rx, cy - cur_ry, cx + cur_rx, cy + cur_ry], fill=val_a)
            draw_h.ellipse([cx - cur_rx, cy - cur_ry, cx + cur_rx, cy + cur_ry], fill=val_h)

    # 3. Ray systems for young prominent craters (Tycho, Copernicus, Kepler)
    # Bright ejecta rays across maria and highlands
    ray_systems = [
        (-11.2, -43.3, 32, 120, 180), # Tycho (massive rays extending across whole moon)
        (-20.0, 9.7, 24, 85, 160),    # Copernicus
        (-38.0, 8.1, 18, 55, 150),    # Kepler
        (-47.5, 23.7, 12, 40, 175),   # Aristarchus (brightest plateau)
        (47.4, 27.8, 14, 45, 140),    # Proclus (bright rays into Mare Crisium)
    ]
    
    random.seed(101)
    for c_lon, c_lat, n_rays, max_len_deg, ray_brightness in ray_systems:
        cx = int((c_lon + 180) / 360 * W)
        cy = int((90 - c_lat) / 180 * H)
        for r_i in range(n_rays):
            angle = (r_i / n_rays) * 2 * math.pi + random.uniform(-0.12, 0.12)
            length = random.uniform(max_len_deg * 0.4, max_len_deg) * (W / 360.0)
            ex = cx + math.cos(angle) * length
            ey = cy + math.sin(angle) * length
            w = random.randint(1, 3)
            draw_alb.line([(cx, cy), (ex, ey)], fill=ray_brightness, width=w)

    # 4. Authentic Lunar Craters (Major Named + Geological Formations)
    # (lon, lat, radius_deg, depth, has_central_peak, is_bright)
    craters = [
        # Named Prominent Craters
        (-11.2, -43.3, 4.8, 28, True, True),   # Tycho
        (-20.0, 9.7, 5.2, 30, True, True),     # Copernicus
        (-38.0, 8.1, 3.2, 22, True, True),     # Kepler
        (-47.5, 23.7, 2.8, 20, False, True),   # Aristarchus
        (-9.3, 51.6, 5.5, 18, False, False),   # Plato (flat dark floor)
        (-4.0, 29.7, 4.5, 22, False, False),   # Archimedes
        (-14.4, -58.4, 8.2, 26, True, False),  # Clavius (giant basin)
        (26.3, -11.4, 5.4, 28, True, False),   # Theophilus (huge central peaks)
        (60.4, -25.3, 6.2, 25, True, False),   # Petavius
        (61.0, -8.9, 5.5, 26, True, False),    # Langrenus
        (-39.9, -17.5, 5.2, 20, True, False),  # Gassendi
        (29.9, 31.8, 4.8, 22, False, False),   # Posidonius
        (-11.3, 14.5, 3.6, 24, True, False),   # Eratosthenes
        (-22.2, -20.7, 3.5, 22, True, False),  # Bullialdus
        (-17.0, -9.0, 4.0, 24, False, False),  # Fra Mauro
        (1.0, 2.0, 4.2, 24, False, False),     # Ptolemaeus
        (1.4, -9.2, 4.0, 26, True, False),     # Alphonsus
        (1.9, -15.4, 4.4, 26, True, False),    # Arzachel
    ]
    
    # Add 450 secondary and tertiary craters across Highlands and Maria edges
    random.seed(2026)
    for _ in range(450):
        # Distribution: more craters in highlands
        c_lat = random.uniform(-75, 75)
        c_lon = random.uniform(-178, 178)
        r_deg = random.uniform(0.6, 2.4)
        c_depth = random.uniform(12, 22)
        has_peak = r_deg > 1.8 and random.random() > 0.4
        craters.append((c_lon, c_lat, r_deg, c_depth, has_peak, False))

    # Add 800 micro-craterlets for fine texture
    for _ in range(800):
        c_lat = random.uniform(-78, 78)
        c_lon = random.uniform(-179, 179)
        r_deg = random.uniform(0.25, 0.6)
        craters.append((c_lon, c_lat, r_deg, 8, False, False))

    # Draw each crater into both albedo and heightmap:
    for c_lon, c_lat, r_deg, depth, has_peak, is_bright in craters:
        cx = int((c_lon + 180) / 360 * W)
        cy = int((90 - c_lat) / 180 * H)
        rx = max(2, int(r_deg / 360 * W))
        ry = max(2, int(r_deg / 180 * H))
        
        # 1. Heightmap: Raised rim (elevated ridge above 128)
        # Rim crest is at distance 1.05 * r, height +15 to +25
        rim_rx = int(rx * 1.15)
        rim_ry = int(ry * 1.15)
        draw_h.ellipse([cx - rim_rx, cy - rim_ry, cx + rim_rx, cy + rim_ry], fill=int(128 + depth * 0.45))
        
        # 2. Heightmap: Depressed bowl cavity (below 128)
        bowl_h = max(20, int(128 - depth * 1.2))
        draw_h.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=bowl_h)
        
        # 3. Heightmap: Central peak
        if has_peak and rx >= 6:
            peak_r = max(1, int(rx * 0.18))
            draw_h.ellipse([cx - peak_r, cy - peak_r, cx + peak_r, cy + peak_r], fill=int(bowl_h + depth * 0.85))
            
        # 4. Albedo: Bright rim crest and shadowed bowl floor
        rim_col = 170 if is_bright else 125
        draw_alb.ellipse([cx - rim_rx, cy - rim_ry, cx + rim_rx, cy + rim_ry], outline=rim_col, width=max(1, int(rx * 0.12)))
        
        # Bowl floor tone
        floor_col = 110 if is_bright else 55
        draw_alb.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=floor_col)
        
        if has_peak and rx >= 6:
            peak_r = max(1, int(rx * 0.18))
            draw_alb.ellipse([cx - peak_r, cy - peak_r, cx + peak_r, cy + peak_r], fill=180 if is_bright else 140)

    # 5. Smooth heightmap to create natural geological gradients
    heightmap = heightmap.filter(ImageFilter.GaussianBlur(radius=1.2))
    albedo = albedo.filter(ImageFilter.GaussianBlur(radius=0.8))
    
    # 6. Compute True 3D Normal Map from Heightmap
    print("Computing 3D normal map from vector heightmap...")
    h_data = heightmap.load()
    normal_img = Image.new('RGB', (W, H), (128, 128, 255))
    norm_data = normal_img.load()
    
    # Scale factor for crater slope relief
    normal_scale = 1.8
    for y in range(H):
        y_prev = max(0, y - 1)
        y_next = min(H - 1, y + 1)
        for x in range(W):
            x_prev = (x - 1) % W
            x_next = (x + 1) % W
            
            # Finite differences
            dz_dx = (h_data[x_next, y] - h_data[x_prev, y]) * normal_scale
            dz_dy = (h_data[x, y_next] - h_data[x, y_prev]) * normal_scale
            
            # Normal vector (-dz/dx, -dz/dy, 1.0) normalized
            nx = -dz_dx
            ny = -dz_dy
            nz = 255.0
            length = math.sqrt(nx*nx + ny*ny + nz*nz)
            
            # Convert to [0, 255] RGB normal map (R=X, G=Y, B=Z)
            r = int((nx / length * 0.5 + 0.5) * 255)
            g = int((ny / length * 0.5 + 0.5) * 255)
            b = int((nz / length * 0.5 + 0.5) * 255)
            norm_data[x, y] = (r, g, b)
            
    # Save textures
    albedo_rgb = Image.merge('RGB', (albedo, albedo, albedo))
    albedo_rgb.save('textures/vector_moon_albedo.jpg', quality=95)
    normal_img.save('textures/vector_moon_normal.jpg', quality=95)
    heightmap.save('textures/vector_moon_height.jpg', quality=95)
    print("Vector Moon textures successfully created in textures/!")

generate_realistic_vector_moon()
