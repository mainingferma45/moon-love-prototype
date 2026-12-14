from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math
import random
import os

W, H = 2048, 1536
img = Image.new('RGB', (W, H), (40, 43, 49))
draw = ImageDraw.Draw(img)

# 1. Natural lunar regolith texture base
random.seed(2026)
# Multi-scale regolith noise
for y in range(0, H, 4):
    for x in range(0, W, 4):
        n = random.randint(-14, 14)
        c = max(24, min(70, 44 + n))
        draw.rectangle([x, y, x+4, y+4], fill=(c, c+1, c+3))

# Subtle scattered regolith dust grains
for _ in range(4000):
    gx = random.randint(0, W-1)
    gy = random.randint(0, H-1)
    br = random.randint(65, 95)
    draw.point((gx, gy), fill=(br, br+1, br+3))

# Natural micro-craters across the parcel
for _ in range(80):
    cx = random.randint(20, W-20)
    cy = random.randint(20, H-20)
    cr = random.randint(8, 48)
    # Bright ejecta rim
    draw.ellipse([cx-cr-3, cy-cr-3, cx+cr+3, cy+cr+3], fill=(74, 78, 86))
    # Dark depression floor
    draw.ellipse([cx-cr, cy-cr, cx+cr, cy+cr], fill=(22, 23, 26))
    # Crater shadow crescent
    draw.arc([cx-cr+2, cy-cr+2, cx+cr-2, cy+cr-2], 40, 220, fill=(12, 13, 15), width=2)

# 2. Main Rover Perimeter Tracks (Top and Bottom perimeter tracks)
def draw_horizontal_rover_track(y_center, height=130):
    half = height // 2
    # Dark rut depression
    for x in range(0, W, 2):
        draw.line([x, y_center - half, x, y_center + half], fill=(20, 21, 24), width=2)
    
    # Outer ejecta ridges
    for x in range(0, W, 5):
        draw.line([x, y_center - half - 4, x + 5, y_center - half - 1], fill=(86, 92, 104), width=2)
        draw.line([x, y_center + half + 1, x + 5, y_center + half + 4], fill=(86, 92, 104), width=2)

    # Chevron treads
    step = 24
    for x in range(0, W + step, step):
        tread_sh = (12, 13, 15)
        tread_hi = (82, 88, 100)
        # Chevron shadow grooves
        draw.line([x, y_center - half + 8, x + 14, y_center], fill=tread_sh, width=7)
        draw.line([x + 14, y_center, x, y_center + half - 8], fill=tread_sh, width=7)
        # Chevron metal wire highlights
        draw.line([x - 2, y_center - half + 8, x + 12, y_center], fill=tread_hi, width=3)
        draw.line([x + 12, y_center, x - 2, y_center + half - 8], fill=tread_hi, width=3)

# Top and Bottom rover boundary treads
draw_horizontal_rover_track(80, 120)
draw_horizontal_rover_track(H - 80, 120)

# Left and Right side rover boundary tracks
def draw_vertical_rover_track(x_center, width=120):
    half = width // 2
    for y in range(0, H, 2):
        draw.line([x_center - half, y, x_center + half, y], fill=(20, 21, 24), width=2)
    step = 24
    for y in range(0, H + step, step):
        tread_sh = (12, 13, 15)
        tread_hi = (82, 88, 100)
        draw.line([x_center - half + 8, y, x_center, y + 14], fill=tread_sh, width=7)
        draw.line([x_center + half - 8, y, x_center, y + 14], fill=tread_sh, width=7)
        draw.line([x_center - half + 8, y - 2, x_center, y + 12], fill=tread_hi, width=3)
        draw.line([x_center + half - 8, y - 2, x_center, y + 12], fill=tread_hi, width=3)

draw_vertical_rover_track(80, 110)
draw_vertical_rover_track(W - 80, 110)

# 3. Corner Cadastral Target Crosshairs (+)
def draw_corner_cross(cx, cy, size=40):
    col_gold = (235, 195, 95)
    col_sh = (12, 13, 15)
    # Shadow
    draw.line([cx - size + 2, cy + 2, cx + size + 2, cy + 2], fill=col_sh, width=4)
    draw.line([cx + 2, cy - size + 2, cx + 2, cy + size + 2], fill=col_sh, width=4)
    # Highlight
    draw.line([cx - size, cy, cx + size, cy], fill=col_gold, width=3)
    draw.line([cx, cy - size, cx, cy + size], fill=col_gold, width=3)
    # Center ring
    draw.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], outline=col_gold, width=2)

draw_corner_cross(70, 70)
draw_corner_cross(W - 70, 70)
draw_corner_cross(70, H - 70)
draw_corner_cross(W - 70, H - 70)

# 4. Fonts
font_names = None
font_msg = None
font_sub = None
try:
    font_names = ImageFont.truetype("arialbd.ttf", 136)
    font_msg = ImageFont.truetype("georgiai.ttf", 66)
    font_sub = ImageFont.truetype("arialbd.ttf", 40)
except:
    font_names = font_msg = font_sub = ImageFont.load_default()

# 5. Drawing Names with Embossed Rover Tread Effect
names_text = "СЕРГЕЙ & АННА"
name_y = 520

# Create mask for names
mask = Image.new('L', (W, H), 0)
mask_draw = ImageDraw.Draw(mask)
mask_draw.text((W // 2, name_y), names_text, font=font_names, fill=255, anchor="mm")

# Emboss: Dark furrow shadow shifted up-left (-4, -4)
furrow_shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
furrow_draw = ImageDraw.Draw(furrow_shadow)
furrow_draw.text((W // 2 - 5, name_y - 5), names_text, font=font_names, fill=(10, 11, 14, 255), anchor="mm")

# Emboss: Regolith ejecta berm highlight shifted down-right (+4, +4)
berm_hi = Image.new('RGBA', (W, H), (0, 0, 0, 0))
berm_draw = ImageDraw.Draw(berm_hi)
berm_draw.text((W // 2 + 5, name_y + 5), names_text, font=font_names, fill=(145, 155, 175, 230), anchor="mm")

# Base letter body (compressed dark lunar soil)
letter_base = Image.new('RGBA', (W, H), (0, 0, 0, 0))
lb_draw = ImageDraw.Draw(letter_base)
lb_draw.text((W // 2, name_y), names_text, font=font_names, fill=(24, 26, 31, 255), anchor="mm")

# Fill letter interior with fine chevron treads
tread_overlay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
t_draw = ImageDraw.Draw(tread_overlay)
for y in range(name_y - 120, name_y + 120, 12):
    for x in range(160, W - 160, 24):
        t_draw.line([x, y, x + 8, y + 6], fill=(12, 13, 16, 210), width=3)
        t_draw.line([x + 8, y + 6, x + 16, y], fill=(12, 13, 16, 210), width=3)
        t_draw.line([x, y - 2, x + 8, y + 4], fill=(110, 120, 140, 160), width=2)
        t_draw.line([x + 8, y + 4, x + 16, y - 2], fill=(110, 120, 140, 160), width=2)

# Composite embossed letter
img.paste(Image.new('RGB', (W, H), (145, 155, 175)), (5, 5), mask) # Berm highlight
img.paste(Image.new('RGB', (W, H), (10, 11, 14)), (-5, -5), mask) # Shadow furrow
img.paste(Image.new('RGB', (W, H), (26, 28, 34)), (0, 0), mask)   # Body
img.paste(tread_overlay, (0, 0), mask)                             # Tire treads inside letters

# 6. Message in Lunar Regolith (Full cell width, high readability)
msg_text = "«Наш вечный след на Луне в день нашей свадьбы.»"
msg_y = 780

# Engraved furrow effect for message
# Shadow
draw.text((W // 2 - 2, msg_y - 2), msg_text, font=font_msg, fill=(12, 13, 16), anchor="mm")
# Highlight
draw.text((W // 2 + 2, msg_y + 2), msg_text, font=font_msg, fill=(155, 165, 185), anchor="mm")
# Main text
draw.text((W // 2, msg_y), msg_text, font=font_msg, fill=(240, 243, 250), anchor="mm")

# 7. Secondary Dedication / Sector Header
header_text = "✦ КАДАСТРОВЫЙ СЛЕД • ЛУНА ЛЮБВИ • 1:1,000,000 ✦"
draw.text((W // 2 - 2, 280), header_text, font=font_sub, fill=(14, 15, 18), anchor="mm")
draw.text((W // 2 + 2, 284), header_text, font=font_sub, fill=(120, 130, 150), anchor="mm")
draw.text((W // 2, 282), header_text, font=font_sub, fill=(235, 195, 95), anchor="mm")

# 8. Coordinates & Date Footer
footer_text = "СЕКТОР: SEC-VE-0612634  •  18.00° N, 48.24° E  •  2026-07-07"
draw.text((W // 2 - 2, H - 280), footer_text, font=font_sub, fill=(14, 15, 18), anchor="mm")
draw.text((W // 2 + 2, H - 276), footer_text, font=font_sub, fill=(120, 130, 150), anchor="mm")
draw.text((W // 2, H - 278), footer_text, font=font_sub, fill=(220, 185, 90), anchor="mm")

img = img.filter(ImageFilter.GaussianBlur(radius=0.4))
img.save("test_rover_treads_v3.png")
print("Saved test_rover_treads_v3.png successfully")
