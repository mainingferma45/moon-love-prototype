import math
import random
from PIL import Image, ImageDraw, ImageFilter

def generate_vector_lunar_map(width=2048, height=1024):
    # Create base dark basalt maria background
    img = Image.new('RGB', (width, height), (38, 40, 46))
    draw = ImageDraw.Draw(img)
    
    # 1. Major Lunar Maria (Seas of basalt - dark smooth regions)
    # Positions in (lon_deg, lat_deg, radius_lon, radius_lat, opacity)
    maria = [
        # Oceanus Procellarum (Ocean of Storms - huge western sea)
        (-40, 15, 45, 40, (26, 28, 33)),
        (-50, -10, 35, 30, (24, 26, 31)),
        # Mare Imbrium (Sea of Rains)
        (-15, 35, 30, 22, (22, 24, 29)),
        # Mare Serenitatis (Sea of Serenity)
        (18, 28, 20, 18, (25, 27, 32)),
        # Mare Tranquillitatis (Sea of Tranquility - Apollo 11)
        (30, 8, 24, 20, (23, 25, 30)),
        # Mare Fecunditatis
        (50, -3, 22, 20, (26, 28, 32)),
        # Mare Crisium (isolated circular sea)
        (58, 17, 14, 14, (20, 22, 27)),
        # Mare Nubium
        (-15, -20, 22, 18, (25, 27, 31)),
        # Mare Humorum
        (-38, -24, 14, 14, (24, 26, 30)),
        # Mare Nectaris
        (35, -15, 15, 14, (24, 26, 30)),
    ]
    
    # Draw maria as soft organic elliptical layers
    for m_lon, m_lat, r_lon, r_lat, col in maria:
        cx = int((m_lon + 180) / 360 * width)
        cy = int((90 - m_lat) / 180 * height)
        rx = int(r_lon / 360 * width)
        ry = int(r_lat / 180 * height)
        
        # Multi-layer soft blend
        for layer in range(4):
            f = 1.0 - layer * 0.18
            lrx = int(rx * f)
            lry = int(ry * f)
            draw.ellipse([cx - lrx, cy - lry, cx + lrx, cy + lry], fill=col)

    # 2. Lunar Highlands (Bright anorthosite crust - lighter gray/white cratered terrain)
    # The highlands cover the south and far side, with lighter tone
    # Let's add highland brightness gradient towards South and Far Side
    for y in range(height):
        lat = 90 - (y / height) * 180
        # South pole and polar regions are brighter
        if lat < -15:
            bright = int(min(30, (-15 - lat) * 0.55))
            # Blend
            for x in range(0, width, 4):
                p = img.getpixel((x, y))
                img.putpixel((x, y), (min(255, p[0] + bright), min(255, p[1] + bright), min(255, p[2] + bright)))

    # 3. Vector Craters with 3D illumination (Light rim, dark shadow bowl, central peak)
    # Famous named craters with coordinates (lon, lat, radius_deg, ray_count)
    craters = [
        # Tycho (Spectacular southern crater with global rays)
        (-11.2, -43.3, 5.0, 18, True),
        # Copernicus (Grand central crater with vast ray system)
        (-20.0, 9.7, 5.5, 14, True),
        # Kepler (Bright ray system in Oceanus Procellarum)
        (-38.0, 8.1, 3.5, 10, True),
        # Aristarchus (Brightest spot on the Moon!)
        (-47.5, 23.7, 3.2, 8, True),
        # Plato (Dark-floored circular walled plain)
        (-9.3, 51.6, 4.8, 0, False),
        # Archimedes
        (-4.0, 29.7, 4.2, 0, False),
        # Clavius (Enormous ancient crater with craterlet arc inside)
        (-14.4, -58.4, 8.5, 0, False),
        # Grimaldi (Dark basin on western limb)
        (-68.3, -5.2, 7.0, 0, False),
        # Langrenus
        (61.0, -8.9, 5.2, 6, False),
        # Petavius
        (60.4, -25.3, 6.0, 0, False),
        # Theophilus
        (26.3, -11.4, 4.8, 0, False),
        # Posidonius
        (29.9, 31.8, 4.5, 0, False),
        # Gassendi
        (-39.9, -17.5, 4.6, 0, False),
        # Eratosthenes
        (-11.3, 14.5, 3.8, 0, False),
        # Bullialdus
        (-22.2, -20.7, 3.5, 0, False),
    ]

    # Generate hundreds of smaller craters across highlands
    random.seed(42)
    for _ in range(350):
        c_lon = random.uniform(-175, 175)
        c_lat = random.uniform(-75, 75)
        c_r = random.uniform(0.8, 2.5)
        # More craters in highlands than in maria
        craters.append((c_lon, c_lat, c_r, 0, False))

    # Draw ejecta ray systems first (behind craters)
    for c_lon, c_lat, c_r, ray_count, has_rays in craters:
        if has_rays and ray_count > 0:
            cx = int((c_lon + 180) / 360 * width)
            cy = int((90 - c_lat) / 180 * height)
            for ray_idx in range(ray_count):
                angle = (ray_idx / ray_count) * 2 * math.pi + random.uniform(-0.1, 0.1)
                length = random.uniform(c_r * 6, c_r * 18) * (width / 360)
                ex = cx + math.cos(angle) * length
                ey = cy + math.sin(angle) * length
                # Draw translucent glowing ray streak
                draw.line([(cx, cy), (ex, ey)], fill=(120, 125, 135), width=int(max(1, c_r * 0.4)))

    # Draw craters with 3D relief:
    # Sunlight from upper right (approx 45 degrees: dx > 0, dy < 0)
    for c_lon, c_lat, c_r, _, _ in craters:
        cx = int((c_lon + 180) / 360 * width)
        cy = int((90 - c_lat) / 180 * height)
        rx = max(2, int(c_r / 360 * width))
        ry = max(2, int(c_r / 180 * height))
        
        # 1. Outer ejecta rim (soft bright halo)
        draw.ellipse([cx - rx - 2, cy - ry - 2, cx + rx + 2, cy + ry + 2], outline=(90, 92, 100), width=1)
        
        # 2. Sunlit illuminated rim crest (upper-right arc)
        # 3. Shadowed inner wall (upper-right inside bowl)
        # 4. Sunlit inner wall (lower-left inside bowl)
        draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(18, 19, 23), outline=(130, 135, 145), width=max(1, int(rx*0.12)))
        
        # Crescent shadow inside crater (facing sun)
        s_off_x = int(rx * 0.25)
        s_off_y = -int(ry * 0.25)
        draw.ellipse([cx - rx + s_off_x, cy - ry + s_off_y, cx + rx + s_off_x, cy + ry + s_off_y], fill=(12, 13, 16))
        
        # Crescent illuminated inner floor (opposite sun)
        if rx >= 6:
            draw.arc([cx - int(rx*0.8), cy - int(ry*0.8), cx + int(rx*0.8), cy + int(ry*0.8)], start=120, end=260, fill=(160, 165, 175), width=2)
            
        # Central peak (for larger craters)
        if rx >= 8:
            peak_r = max(1, int(rx * 0.15))
            draw.ellipse([cx - peak_r + 1, cy - peak_r - 1, cx + peak_r + 1, cy + peak_r - 1], fill=(180, 185, 195))

    # Apply slight blur to blend naturally like geological terrain
    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))
    img.save('vector_lunar_map.jpg', quality=95)
    print("vector_lunar_map.jpg generated successfully!")

generate_vector_lunar_map()
