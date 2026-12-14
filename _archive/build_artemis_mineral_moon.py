"""
Build Hyper-Realistic Full-Color Mineral Moon Texture (4096x2048)
Based on NASA Artemis 2 / Andrew McCarthy / Reid Wiseman Astrophotography data.
Incorporates:
1. Titanium-rich basaltic maria (Cobalt / Indigo / Navy blue)
2. Iron-rich basaltic plains and margins (Amber / Terracotta / Copper)
3. Anorthositic highland crust on both near and far side (Warm silvery-tan / Champagne)
4. South Pole-Aitken mantle basin on far side (Deep bronze / Dusky violet)
5. Radiant impact ray networks (Pearlescent cyan-silver & electric ice-blue)
6. Deep crater floor cavity shadows for sculptured 3D contrast on far side
"""
from PIL import Image, ImageEnhance, ImageFilter
import math

print("1. Loading base albedo and topographic elevation maps...")
albedo_im = Image.open('textures/moon_8k.jpg').convert('L').resize((4096, 2048), Image.Resampling.LANCZOS)
height_im = Image.open('textures/moon_displacement_2k.jpg').convert('L').resize((4096, 2048), Image.Resampling.LANCZOS)

# Create high-pass filter of albedo for razor-sharp micro-crater details
albedo_blur = albedo_im.filter(ImageFilter.GaussianBlur(radius=3))
albedo_sharp = Image.blend(albedo_im, albedo_im.filter(ImageFilter.UnsharpMask(radius=2, percent=160, threshold=2)), 0.7)

alb_bytes = albedo_sharp.tobytes()
h_bytes = height_im.tobytes()
w, h = 4096, 2048

out_bytes = bytearray(w * h * 3)

# Key lunar geographic centers (lonDeg, latDeg, radiusDeg, type)
# Types: 'ti_blue' (Titanium basalt), 'fe_amber' (Iron basalt), 'ray_cyan' (Fresh impact rays), 'spa_bronze' (Mantle basin)
MINERAL_CENTERS = [
    # Front Maria
    (31.0, 8.5, 22.0, 'ti_blue', 1.0),      # Mare Tranquillitatis (famous deep blue titanium)
    (-20.0, 15.0, 32.0, 'fe_amber', 0.85),  # Oceanus Procellarum / Imbrium
    (18.0, 28.0, 18.0, 'fe_amber', 0.9),    # Mare Serenitatis center
    (15.0, 26.0, 24.0, 'ti_blue', 0.6),     # Mare Serenitatis titanium rim
    (59.0, 17.0, 16.0, 'fe_amber', 0.95),   # Mare Crisium
    (48.0, -3.0, 20.0, 'fe_amber', 0.8),    # Mare Fecunditatis
    (34.0, -15.0, 16.0, 'fe_amber', 0.85),  # Mare Nectaris
    (-15.0, -20.0, 18.0, 'fe_amber', 0.85), # Mare Nubium
    (-39.0, -24.0, 15.0, 'ti_blue', 0.75),  # Mare Humorum
    (-95.0, -19.0, 26.0, 'ti_blue', 0.9),   # Mare Orientale core & rings (limb)

    # Far Side Maria & Basins
    (148.0, 27.0, 16.0, 'ti_blue', 0.95),   # Mare Moscoviense
    (163.0, -34.0, 16.0, 'ti_blue', 0.85),  # Mare Ingenii
    (129.0, -20.0, 12.0, 'ti_blue', 1.1),   # Crater Tsiolkovskiy (basalt floor)
    (170.0, -50.0, 48.0, 'spa_bronze', 0.8),# South Pole-Aitken Basin (huge far side mantle basin)
    (-140.0, -45.0, 36.0, 'spa_bronze', 0.75), # South Pole-Aitken western lobe

    # Major Ray Crater Systems
    (-11.2, -43.3, 35.0, 'ray_cyan', 1.0),  # Tycho (immense rays over southern hemisphere)
    (-20.0, 9.6, 24.0, 'ray_cyan', 0.95),   # Copernicus
    (-38.0, 8.1, 15.0, 'ray_cyan', 0.85),   # Kepler
    (-163.0, 22.0, 30.0, 'ray_cyan', 1.05), # Jackson (magnificent far-side ray starburst!)
    (120.0, 5.5, 20.0, 'ray_cyan', 0.9),    # King (far side bright ray system)
    (103.0, 36.0, 18.0, 'ray_cyan', 0.95),  # Giordano Bruno (youngest major far-side impact)
]

print("2. Synthesizing multi-spectral mineral palettes across lunar coordinates...")

for y in range(h):
    lat = 90.0 - (y / (h - 1)) * 180.0
    lat_rad = math.radians(lat)
    cos_lat = math.cos(lat_rad)

    for x in range(w):
        lon = (x / w) * 360.0 - 180.0
        idx = y * w + x

        alb = alb_bytes[idx]   # Base LRO albedo (0..255)
        elev = h_bytes[idx]   # LOLA elevation (0..255, 128 is mean datum)

        # Baseline: Anorthositic lunar crust (warm silvery-tan / champagne)
        # Non-flat, warm and luminous: R > G > B slightly
        base_r = alb * 1.05
        base_g = alb * 0.97
        base_b = alb * 0.93

        # Far side subtle warmth vs near side
        is_farside = abs(lon) > 85.0
        if is_farside:
            # Far side highlands: rich warm bronze/tan tones
            base_r *= 1.03
            base_g *= 1.00
            base_b *= 0.96

        # Mineral influence weights
        ti_weight = 0.0
        fe_weight = 0.0
        ray_weight = 0.0
        spa_weight = 0.0

        for cx, cy, rad, mtype, strength in MINERAL_CENTERS:
            # Great-circle angular distance
            dlon = abs(lon - cx)
            if dlon > 180.0:
                dlon = 360.0 - dlon
            dlat = abs(lat - cy)
            dist = math.sqrt((dlon * cos_lat) ** 2 + dlat ** 2)

            if dist < rad:
                factor = (1.0 - (dist / rad)) ** 1.8 * strength
                if mtype == 'ti_blue':
                    ti_weight += factor
                elif mtype == 'fe_amber':
                    fe_weight += factor
                elif mtype == 'ray_cyan':
                    ray_weight += factor
                elif mtype == 'spa_bronze':
                    spa_weight += factor

        # Topographic gating: maria only exist in depressions (elev < 125)
        # In dark smooth maria (alb < 110, elev < 125):
        mare_mask = max(0.0, min(1.0, (120 - alb) / 50.0)) * max(0.0, min(1.0, (132 - elev) / 35.0))

        # Fresh ray mask: very bright features (alb > 145)
        bright_mask = max(0.0, min(1.0, (alb - 138) / 60.0))

        # Deep crater floor shadow enhancement (cavity shading to prevent washed-out far side)
        cavity_shadow = 1.0
        if alb < 65 and elev < 120:
            cavity_shadow = 0.72 + (alb / 65.0) * 0.28

        # 1. Apply Titanium-rich basalt coloring (deep cobalt / indigo blue)
        if ti_weight > 0 or (mare_mask > 0.4 and elev < 112):
            w_ti = min(1.0, ti_weight * 1.2 + mare_mask * 0.45)
            # Cobalt / navy / indigo shift: boost blue, suppress red slightly
            base_r = base_r * (1.0 - w_ti * 0.42)
            base_g = base_g * (1.0 - w_ti * 0.22) + (alb * 0.90) * (w_ti * 0.22)
            base_b = base_b * (1.0 - w_ti * 0.10) + (alb * 1.38 + 22) * (w_ti * 0.55)

        # 2. Apply Iron-rich basalt coloring (warm amber / terracotta / copper)
        if fe_weight > 0 or (mare_mask > 0.2 and ti_weight < 0.3):
            w_fe = min(1.0, fe_weight * 1.1 + mare_mask * 0.40)
            base_r = base_r * (1.0 - w_fe * 0.10) + (alb * 1.35 + 18) * (w_fe * 0.50)
            base_g = base_g * (1.0 - w_fe * 0.15) + (alb * 1.02 + 8) * (w_fe * 0.35)
            base_b = base_b * (1.0 - w_fe * 0.45)

        # 3. Apply South Pole-Aitken mantle basin bronze / dusky violet
        if spa_weight > 0 and elev < 125:
            w_spa = min(0.85, spa_weight * (1.0 - elev / 135.0))
            base_r = base_r * (1.0 - w_spa * 0.15) + (alb * 1.18 + 12) * (w_spa * 0.4)
            base_g = base_g * (1.0 - w_spa * 0.30)
            base_b = base_b * (1.0 - w_spa * 0.12) + (alb * 1.08 + 10) * (w_spa * 0.3)

        # 4. Apply Radiant Impact Ray coloring (brilliant pearlescent cyan-silver & electric ice-blue)
        total_ray = min(1.0, ray_weight * 1.3 * bright_mask + bright_mask * 0.45)
        if total_ray > 0:
            # Electric ice-blue / turquoise highlights
            base_r = base_r * (1.0 - total_ray * 0.12) + (alb * 1.02) * (total_ray * 0.2)
            base_g = base_g * (1.0 - total_ray * 0.05) + (alb * 1.14 + 10) * (total_ray * 0.4)
            base_b = base_b * (1.0 - total_ray * 0.00) + (alb * 1.32 + 25) * (total_ray * 0.6)

        # Apply cavity shadow to preserve deep crater relief and avoid flatness
        base_r *= cavity_shadow
        base_g *= cavity_shadow
        base_b *= cavity_shadow

        # Clamp RGB (0..255)
        out_idx = idx * 3
        out_bytes[out_idx] = max(0, min(255, int(base_r)))
        out_bytes[out_idx + 1] = max(0, min(255, int(base_g)))
        out_bytes[out_idx + 2] = max(0, min(255, int(base_b)))

print("3. Finalizing image buffers and color grading...")
result_im = Image.frombytes('RGB', (w, h), bytes(out_bytes))

# Boost color saturation and fine-tune contrast matching Andrew McCarthy astrophotography
enhancer = ImageEnhance.Color(result_im)
result_im = enhancer.enhance(1.45)

contrast = ImageEnhance.Contrast(result_im)
result_im = contrast.enhance(1.18)

sharp = ImageEnhance.Sharpness(result_im)
result_im = sharp.enhance(1.30)

output_path = 'textures/moon_mineral_4k.jpg'
result_im.save(output_path, 'JPEG', quality=95, optimize=True)
print(f"Master mineral moon texture successfully saved to {output_path} ({os.path.getsize(output_path)} bytes)")
