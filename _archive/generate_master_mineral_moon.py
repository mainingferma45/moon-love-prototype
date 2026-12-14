"""
Generate Master Artemis 2 Mineral Moon Albedo Texture (4096x2048)
Strictly adheres to true lunar geology and Andrew McCarthy / Reid Wiseman color science:
- Deep titanium basalt maria: cobalt, navy, indigo (B > R > G)
- Iron-rich basalt maria: warm amber, terracotta, bronze (R > G > B)
- Anorthositic highlands: luminous warm silvery-tan / champagne (R=184, G=160, B=166)
- Fresh impact crater rays: brilliant pearlescent cyan-silver (B=217, R=209, G=199)
- South Pole-Aitken Basin: deep bronze and dusky violet mantle excavated terrain
- Far side relief contrast: deep crater bowl cavity shading and crisp rim highlights
"""
import os
import math
from PIL import Image, ImageEnhance, ImageFilter

print("1. Loading LRO 8K albedo and LOLA 2K elevation...")
# Load at 4096x2048
alb_raw = Image.open('textures/moon_8k.jpg').convert('L').resize((4096, 2048), Image.Resampling.LANCZOS)
elev_raw = Image.open('textures/moon_displacement_2k.jpg').convert('L').resize((4096, 2048), Image.Resampling.LANCZOS)

# Create crisp micro-relief unsharp mask
alb_sharp = Image.blend(alb_raw, alb_raw.filter(ImageFilter.UnsharpMask(radius=2, percent=180, threshold=2)), 0.65)

# Calculate high-frequency ray mask (Laplacian / edge detection of bright features)
ray_detail = alb_raw.filter(ImageFilter.Kernel((3, 3), [
    -1, -1, -1,
    -1,  8, -1,
    -1, -1, -1
], scale=1, offset=128))

w, h = 4096, 2048
alb_data = alb_sharp.tobytes()
elev_data = elev_raw.tobytes()
ray_data = ray_detail.tobytes()

out = bytearray(w * h * 3)

# Titanium richness field: defined by actual lunar titanium geology
# Major High-Ti zones:
# 1. Mare Tranquillitatis: lon ~ 31, lat ~ 8.5
# 2. Oceanus Procellarum titanium belts: lon ~ -45 to -60, lat ~ 10 to 30
# 3. Mare Humorum: lon ~ -39, lat ~ -24
# 4. Mare Orientale basalt core: lon ~ -95, lat ~ -19
# 5. Mare Moscoviense (far side): lon ~ 148, lat ~ 27
# 6. Crater Tsiolkovskiy floor (far side): lon ~ 129, lat ~ -20
# 7. Mare Ingenii (far side): lon ~ 163, lat ~ -34

def get_titanium_fraction(lon, lat):
    """Calculates geological titanium basalt affinity (0.0 to 1.0)"""
    score = 0.0
    # Tranquillitatis
    d = math.hypot((lon - 31.0) * math.cos(math.radians(lat)), lat - 8.5)
    if d < 18.0: score = max(score, (1.0 - d / 18.0) ** 1.5 * 1.0)
    
    # Procellarum western belt
    d = math.hypot((lon - (-52.0)) * math.cos(math.radians(lat)), lat - 20.0)
    if d < 22.0: score = max(score, (1.0 - d / 22.0) ** 1.5 * 0.75)

    # Humorum
    d = math.hypot((lon - (-39.0)) * math.cos(math.radians(lat)), lat - (-24.0))
    if d < 12.0: score = max(score, (1.0 - d / 12.0) ** 1.5 * 0.85)

    # Orientale
    d = math.hypot((lon - (-95.0)) * math.cos(math.radians(lat)), lat - (-19.0))
    if d < 16.0: score = max(score, (1.0 - d / 16.0) ** 1.5 * 0.95)

    # Moscoviense (far side)
    d = math.hypot((lon - 148.0) * math.cos(math.radians(lat)), lat - 27.0)
    if d < 14.0: score = max(score, (1.0 - d / 14.0) ** 1.5 * 0.95)

    # Tsiolkovskiy (far side)
    d = math.hypot((lon - 129.0) * math.cos(math.radians(lat)), lat - (-20.0))
    if d < 8.0: score = max(score, (1.0 - d / 8.0) ** 1.2 * 1.1)

    # Ingenii (far side)
    d = math.hypot((lon - 163.0) * math.cos(math.radians(lat)), lat - (-34.0))
    if d < 12.0: score = max(score, (1.0 - d / 12.0) ** 1.5 * 0.8)

    return min(1.0, score)

def get_spa_fraction(lon, lat):
    """South Pole-Aitken mantle basin affinity (far side south)"""
    # SPA basin centered at lon ~ 170, lat ~ -53, radius ~ 42 deg
    d = math.hypot((lon - 170.0) * math.cos(math.radians(lat)), lat - (-53.0))
    if d < 44.0:
        return (1.0 - d / 44.0) ** 1.3
    # West lobe
    d2 = math.hypot((lon - (-155.0)) * math.cos(math.radians(lat)), lat - (-48.0))
    if d2 < 34.0:
        return (1.0 - d2 / 34.0) ** 1.3 * 0.8
    return 0.0

print("2. Computing geological color mapping pixel-by-pixel...")

for y in range(h):
    lat = 90.0 - (y / (h - 1)) * 180.0
    lat_rad = math.radians(lat)
    cos_lat = math.cos(lat_rad)

    for x in range(w):
        lon = (x / w) * 360.0 - 180.0
        idx = y * w + x

        alb = alb_data[idx]       # Albedo (0..255)
        elev = elev_data[idx]     # Topographic elevation (0..255)
        ray_val = ray_data[idx]   # Ray edge detail

        # Geological classification:
        # 1. Mare Basalts: low elevation (< 126) and low albedo (< 115)
        is_mare_affinity = max(0.0, min(1.0, (126 - elev) / 30.0)) * max(0.0, min(1.0, (115 - alb) / 45.0))

        # 2. Fresh Ray Material: high albedo (> 136) plus ray edge prominence
        ray_intensity = max(0.0, min(1.0, (alb - 136) / 65.0))
        if ray_val > 140 and alb > 120:
            ray_intensity = min(1.0, ray_intensity + (ray_val - 140) / 160.0)

        # 3. Cavity Shading: deep crater bowl shadows (alb < 55)
        shadow_intensity = max(0.0, min(1.0, (55 - alb) / 55.0))

        # Baseline: Anorthositic Crust (McCarthy Artemis values: R/G=1.15, B/G=1.04)
        # R = alb * 1.15, G = alb * 1.00, B = alb * 1.04
        r = alb * 1.15
        g = alb * 1.00
        b = alb * 1.04

        # Far side subtle warmth (anorthosite crust is thicker, older, less weathered)
        if abs(lon) > 80.0:
            r *= 1.04
            b *= 0.98

        # --- A. MARE MINERALS ---
        if is_mare_affinity > 0.05:
            ti = get_titanium_fraction(lon, lat)
            m_weight = is_mare_affinity

            # Titanium basalt target: R=89.6, G=71.8, B=100.0 (B/G=1.39, R/G=1.25)
            # High-Ti: deep cobalt/indigo blue
            # Low-Ti / High-Fe: warm amber / terracotta (R=138, G=113, B=100)
            ti_factor = ti * m_weight
            fe_factor = (1.0 - ti * 0.85) * m_weight

            # Blue Titanium component
            r = r * (1.0 - ti_factor * 0.45) + (alb * 0.95) * (ti_factor * 0.45)
            g = g * (1.0 - ti_factor * 0.35) + (alb * 0.80) * (ti_factor * 0.35)
            b = b * (1.0 - ti_factor * 0.15) + (alb * 1.48 + 18) * (ti_factor * 0.55)

            # Warm Iron component
            r = r * (1.0 - fe_factor * 0.10) + (alb * 1.35 + 16) * (fe_factor * 0.50)
            g = g * (1.0 - fe_factor * 0.20) + (alb * 1.05 + 5) * (fe_factor * 0.35)
            b = b * (1.0 - fe_factor * 0.40) + (alb * 0.85) * (fe_factor * 0.20)

        # --- B. SOUTH POLE-AITKEN BASIN ---
        spa = get_spa_fraction(lon, lat)
        if spa > 0.05 and elev < 130:
            spa_w = spa * max(0.0, min(1.0, (130 - elev) / 35.0)) * 0.85
            # Dusky bronze / terracotta / violet
            r = r * (1.0 - spa_w * 0.15) + (alb * 1.25 + 12) * (spa_w * 0.45)
            g = g * (1.0 - spa_w * 0.30) + (alb * 0.90) * (spa_w * 0.25)
            b = b * (1.0 - spa_w * 0.10) + (alb * 1.15 + 14) * (spa_w * 0.40)

        # --- C. FRESH IMPACT RAYS ---
        if ray_intensity > 0.05:
            rw = ray_intensity
            # Pearlescent cyan-silver & electric ice-blue: R=209, G=199, B=217 (B > R > G)
            r = r * (1.0 - rw * 0.10) + (alb * 1.02) * (rw * 0.30)
            g = g * (1.0 - rw * 0.05) + (alb * 1.12 + 8) * (rw * 0.45)
            b = b * (1.0 - rw * 0.00) + (alb * 1.35 + 24) * (rw * 0.65)

        # --- D. CAVITY SHADOW & RELIEF SCULPTING ---
        if shadow_intensity > 0.05:
            # Deep shadows in craters are not flat grey: they have subtle space indigo tint
            sw = shadow_intensity
            r = r * (1.0 - sw * 0.40)
            g = g * (1.0 - sw * 0.40)
            b = b * (1.0 - sw * 0.25) + 8 * sw

        out_idx = idx * 3
        out[out_idx] = max(0, min(255, int(r)))
        out[out_idx + 1] = max(0, min(255, int(g)))
        out[out_idx + 2] = max(0, min(255, int(b)))

print("3. Post-processing color grade & micro-contrast...")
master_im = Image.frombytes('RGB', (w, h), bytes(out))

# Astrophotography color boost
color_enh = ImageEnhance.Color(master_im)
master_im = color_enh.enhance(1.48)

# Contrast boost for crisp crater details
cont_enh = ImageEnhance.Contrast(master_im)
master_im = cont_enh.enhance(1.15)

# Micro-sharpness for crater rims
sharp_enh = ImageEnhance.Sharpness(master_im)
master_im = sharp_enh.enhance(1.25)

out_file = 'textures/moon_mineral_4k.jpg'
master_im.save(out_file, 'JPEG', quality=95, optimize=True)
print(f"[SUCCESS] Master Artemis 2 Mineral Moon generated: {out_file} ({os.path.getsize(out_file)} bytes)")
