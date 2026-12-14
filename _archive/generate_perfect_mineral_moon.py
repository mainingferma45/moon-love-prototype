"""
Andrew McCarthy & Reid Wiseman Calibrated Mineral Moon Synthesizer (v4 - Seamless Antimeridian Wrap)
Uses raw 8K LRO photographic mosaic (textures/moon_8k.jpg) resized to 4K:
- Spherical metric distance wrapping across the 180° antimeridian (eliminates vertical seam line)
- Toroidal/cylindrical padding on blur passes for 100% seamless texture boundary
- Highlands: Andrew McCarthy Warm Champagne / Peach Sandstone (R: 1.08, G: 0.96, B: 0.95)
- Titanium Maria: Deep Royal Indigo / Cobalt (Tranquillitatis, Procellarum, Moscoviense, Tsiolkovskiy, Orientale, Ingenii)
- Iron Maria: Warm Terracotta / Amber / Burnt Ochre (Imbrium, Serenitatis, Crisium, Humorum)
- Fresh Impact Rays: Pearlescent Ice-Blue / Diamond Silver (Jackson, Giordano Bruno, King, Tycho, Copernicus)
- Crater Cavities: Deep Charcoal Shadow Shading (eliminates flat blowout)
"""
import math
from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageChops

print("1. Loading raw 8K LRO photographic mosaic and resizing to 4096x2048...")
raw_8k = Image.open('textures/moon_8k.jpg')
base = raw_8k.resize((4096, 2048), Image.Resampling.LANCZOS).convert('RGB')
w, h = base.size
gray = base.convert('L')

# Load displacement for geological elevation filtering
elev = Image.open('textures/moon_displacement_2k.jpg').convert('L').resize((w, h), Image.Resampling.BICUBIC)

def wrap_blur(img, radius):
    """Seamless cylindrical blur wrapping across 180° texture boundary."""
    pad = int(radius * 3) + 16
    left_slice = img.crop((0, 0, pad, h))
    right_slice = img.crop((w - pad, 0, w, h))
    padded = Image.new(img.mode, (w + 2 * pad, h))
    padded.paste(right_slice, (0, 0))
    padded.paste(img, (pad, 0))
    padded.paste(left_slice, (w + pad, 0))
    blurred = padded.filter(ImageFilter.GaussianBlur(radius=radius))
    return blurred.crop((pad, 0, w + pad, h))

def spherical_dist(lon1, lat1, lon2, lat2):
    """Exact angular distance in degrees accounting for 360° periodic wrapping."""
    d_lon = abs(lon1 - lon2) % 360.0
    if d_lon > 180.0:
        d_lon = 360.0 - d_lon
    cos_lat = math.cos(math.radians((lat1 + lat2) * 0.5))
    return math.hypot(d_lon * cos_lat, lat1 - lat2)

print("2. Generating seamless geological masks...")
elev_mare_mask = elev.point(lambda p: 255 if p < 124 else (int(255 * (124 - p) / -18) if p < 142 else 0))
elev_mare_mask = ImageOps.invert(elev_mare_mask)

albedo_dark = gray.point(lambda p: 255 if p < 108 else (int(255 * (128 - p) / 20) if p < 128 else 0))

mare_mask = ImageChops.multiply(elev_mare_mask, albedo_dark)
mare_mask = wrap_blur(mare_mask, radius=8)

ti_img = Image.new('L', (w, h), 0)
ti_draw = ti_img.load()

spa_img = Image.new('L', (w, h), 0)
spa_draw = spa_img.load()

for y in range(h):
    lat = 90.0 - (y / (h - 1)) * 180.0
    for x in range(w):
        lon = (x / w) * 360.0 - 180.0

        # Titanium centers with periodic longitude distance
        ti_val = 0.0
        # Tranquillitatis (lon 31, lat 8.5)
        d = spherical_dist(lon, lat, 31.0, 8.5)
        if d < 22.0: ti_val = max(ti_val, (1.0 - d / 22.0) ** 1.3)
        # Oceanus Procellarum west (lon -52, lat 20)
        d = spherical_dist(lon, lat, -52.0, 20.0)
        if d < 24.0: ti_val = max(ti_val, (1.0 - d / 24.0) ** 1.3 * 0.85)
        # Mare Humorum (lon -39, lat -24)
        d = spherical_dist(lon, lat, -39.0, -24.0)
        if d < 14.0: ti_val = max(ti_val, (1.0 - d / 14.0) ** 1.3 * 0.80)
        # Mare Orientale (lon -95, lat -19)
        d = spherical_dist(lon, lat, -95.0, -19.0)
        if d < 20.0: ti_val = max(ti_val, (1.0 - d / 20.0) ** 1.3 * 0.95)
        # Mare Moscoviense far side (lon 148, lat 27)
        d = spherical_dist(lon, lat, 148.0, 27.0)
        if d < 16.0: ti_val = max(ti_val, (1.0 - d / 16.0) ** 1.3 * 1.0)
        # Crater Tsiolkovskiy basalt floor (lon 129, lat -20)
        d = spherical_dist(lon, lat, 129.0, -20.0)
        if d < 10.0: ti_val = max(ti_val, (1.0 - d / 10.0) ** 1.1 * 1.1)
        # Mare Ingenii far side (lon 163, lat -34)
        d = spherical_dist(lon, lat, 163.0, -34.0)
        if d < 15.0: ti_val = max(ti_val, (1.0 - d / 15.0) ** 1.3 * 0.90)

        ti_draw[x, y] = int(min(255, ti_val * 255))

        # South Pole-Aitken basin (lon 170, lat -53) - wraps seamlessly across 180°!
        spa_d = spherical_dist(lon, lat, 170.0, -53.0)
        spa_v = 0.0
        if spa_d < 46.0: spa_v = (1.0 - spa_d / 46.0) ** 1.2
        spa_draw[x, y] = int(min(255, spa_v * 255))

ti_mask = wrap_blur(ti_img, radius=14)
ti_mare_mask = ImageChops.multiply(mare_mask, ti_mask)

inv_ti = ImageOps.invert(ti_mask)
fe_mare_mask = ImageChops.multiply(mare_mask, inv_ti)

# SPA mask on highlands (low elevation far side, seamless wrap)
spa_elev_mask = elev.point(lambda p: 255 if p < 130 else (int(255 * (145 - p) / 15) if p < 145 else 0))
spa_mask = ImageChops.multiply(wrap_blur(spa_img, radius=18), spa_elev_mask)

# Fresh impact ray mask
ray_mask = gray.point(lambda p: 0 if p < 165 else int(255 * (p - 165) / 70))
ray_mask = wrap_blur(ray_mask, radius=2)

print("3. Synthesizing spectral mineral layers...")
r_chan, g_chan, b_chan = base.split()
# Highlands: Warm Champagne / Sandstone (Andrew McCarthy ratio)
r_high = r_chan.point(lambda p: min(255, int(p * 1.08)))
g_high = g_chan.point(lambda p: min(255, int(p * 0.96)))
b_high = b_chan.point(lambda p: min(255, int(p * 0.95)))
highlands_img = Image.merge('RGB', (r_high, g_high, b_high))

# Titanium Maria: Deep Royal Indigo / Cobalt
r_ti = r_chan.point(lambda p: int(p * 0.65))
g_ti = g_chan.point(lambda p: int(p * 0.74))
b_ti = b_chan.point(lambda p: min(255, int(p * 1.42 + 14)))
ti_img_layer = Image.merge('RGB', (r_ti, g_ti, b_ti))

# Iron Maria: Warm Terracotta / Amber
r_fe = r_chan.point(lambda p: min(255, int(p * 1.38 + 14)))
g_fe = g_chan.point(lambda p: min(255, int(p * 1.04 + 4)))
b_fe = b_chan.point(lambda p: int(p * 0.72))
fe_img_layer = Image.merge('RGB', (r_fe, g_fe, b_fe))

# South Pole-Aitken Basin: Deep Bronze & Dusky Violet
r_spa = r_chan.point(lambda p: min(255, int(p * 1.15 + 8)))
g_spa = g_chan.point(lambda p: min(255, int(p * 0.88)))
b_spa = b_chan.point(lambda p: min(255, int(p * 1.12 + 10)))
spa_img_layer = Image.merge('RGB', (r_spa, g_spa, b_spa))

# Impact Rays: Pearlescent Ice-Blue / Diamond Silver
r_ray = r_chan.point(lambda p: min(255, int(p * 1.04 + 6)))
g_ray = g_chan.point(lambda p: min(255, int(p * 1.10 + 8)))
b_ray = b_chan.point(lambda p: min(255, int(p * 1.25 + 18)))
ray_img_layer = Image.merge('RGB', (r_ray, g_ray, b_ray))

print("4. Compositing layers with organic blending...")
comp = Image.composite(fe_img_layer, highlands_img, fe_mare_mask)
comp = Image.composite(ti_img_layer, comp, ti_mare_mask)
comp = Image.composite(spa_img_layer, comp, spa_mask)
comp = Image.composite(ray_img_layer, comp, ray_mask)

# Deep crater cavity shadow shading: preserve deep contrasts inside crater floors
cavity_mask = gray.point(lambda p: 255 if p > 70 else int(255 * (0.60 + 0.40 * p / 70)))
cr, cg, cb = comp.split()
cr = ImageChops.multiply(cr, cavity_mask)
cg = ImageChops.multiply(cg, cavity_mask)
cb = ImageChops.multiply(cb, cavity_mask)
comp = Image.merge('RGB', (cr, cg, cb))

print("5. Astrophotography finishing and calibration...")
comp = ImageEnhance.Color(comp).enhance(1.24)
comp = ImageEnhance.Contrast(comp).enhance(1.08)

out_path = 'textures/moon_mineral_4k.jpg'
comp.save(out_path, 'JPEG', quality=96, optimize=True)
print(f"[SUCCESS] Seamless Andrew McCarthy Calibrated Moon Texture saved to {out_path} ({w}x{h})")
