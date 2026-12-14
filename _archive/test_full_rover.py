from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math
import random

W, H = 2048, 1536
img = Image.new('RGB', (W, H), (42, 45, 52))
draw = ImageDraw.Draw(img)

# 1. Lunar regolith soil texture
random.seed(1337)
for y in range(0, H, 4):
    for x in range(0, W, 4):
        noise = random.randint(-16, 16)
        gray = max(24, min(75, 45 + noise))
        draw.rectangle([x, y, x+4, y+4], fill=(gray, gray+1, gray+3))

# Realistic micro-craters
for _ in range(70):
    cx = random.randint(40, W-40)
    cy = random.randint(40, H-40)
    cr = random.randint(12, 65)
    # Ejecta blanket / rim highlight
    draw.ellipse([cx-cr-4, cy-cr-4, cx+cr+4, cy+cr+4], fill=(78, 82, 90))
    # Crater floor
    draw.ellipse([cx-cr, cy-cr, cx+cr, cy+cr], fill=(22, 23, 26))
    # Inner shadow
    draw.arc([cx-cr+2, cy-cr+2, cx+cr-2, cy+cr-2], 45, 225, fill=(12, 13, 15), width=3)

# 2. Authentic Rover Wheel Tracks (Двойная колея лунохода с шевронами)
def draw_detailed_rover_track(center_x, width=150):
    half = width // 2
    # Depressed tire rut (darker compressed dust)
    for y in range(0, H, 2):
        draw.line([center_x - half, y, center_x + half, y], fill=(20, 21, 24), width=2)
    
    # Outer berm ridges (displaced regolith mounds)
    for y in range(0, H, 6):
        draw.line([center_x - half - 6, y, center_x - half - 2, y + 6], fill=(85, 90, 102), width=3)
        draw.line([center_x + half + 2, y, center_x + half + 6, y + 6], fill=(85, 90, 102), width=3)

    # Chevron treads (V-shaped wire mesh treads of Lunokhod / Apollo LRV)
    step = 26
    for y in range(0, H + step, step):
        tread_hi = (75, 82, 95)
        tread_sh = (12, 13, 16)
        # Deep groove shadow
        draw.line([center_x - half + 8, y, center_x, y + 16], fill=tread_sh, width=7)
        draw.line([center_x + half - 8, y, center_x, y + 16], fill=tread_sh, width=7)
        # Highlighted metal mesh rib
        draw.line([center_x - half + 8, y - 2, center_x, y + 14], fill=tread_hi, width=4)
        draw.line([center_x + half - 8, y - 2, center_x, y + 14], fill=tread_hi, width=4)

draw_detailed_rover_track(220, 150)
draw_detailed_rover_track(W - 220, 150)

# Secondary rover turn track crossing in the upper quadrant
for t in range(0, 120):
    frac = t / 120.0
    x = int(340 + frac * (W - 680) + math.sin(frac * math.pi) * 90)
    y = int(90 + frac * 180)
    draw.line([x - 40, y - 8, x, y + 6], fill=(18, 19, 22), width=6)
    draw.line([x + 40, y - 8, x, y + 6], fill=(18, 19, 22), width=6)
    draw.line([x - 40, y - 10, x, y + 4], fill=(70, 76, 88), width=3)
    draw.line([x + 40, y - 10, x, y + 4], fill=(70, 76, 88), width=3)

# 3. Parcel Foundation & Laser Engraving
fx1, fy1 = 360, 240
fx2, fy2 = W - 360, H - 160

# Foundation plate (smooth pressed soil)
draw.rounded_rectangle([fx1, fy1, fx2, fy2], radius=32, fill=(16, 18, 24), outline=(245, 203, 104), width=5)

# Corner L-brackets
bl = 45
col_gold = (245, 203, 104)
for ox, oy, dx, dy in [(fx1, fy1, 1, 1), (fx2, fy1, -1, 1), (fx1, fy2, 1, -1), (fx2, fy2, -1, -1)]:
    draw.line([ox, oy, ox + dx * bl, oy], fill=col_gold, width=8)
    draw.line([ox, oy, ox, oy + dy * bl], fill=col_gold, width=8)

# Header
try:
    font_head = ImageFont.truetype("arialbd.ttf", 40)
    font_names = ImageFont.truetype("georgiab.ttf", 78)
    font_msg = ImageFont.truetype("georgiai.ttf", 52)
    font_coords = ImageFont.truetype("arialbd.ttf", 34)
except:
    font_head = font_names = font_msg = font_coords = ImageFont.load_default()

head_text = "✦ ЛУНА ЛЮБВИ • СЕКТОР SEC-AM-0588438 ✦"
draw.text((W // 2, fy1 + 80), head_text, font=font_head, fill=col_gold, anchor="mm")

# Insignia subtitle
badge_text = "⛯ КАДАСТРОВЫЙ УЧАСТОК 1:1,000,000 • ЭКСПЕДИЦИЯ ЛУНОХОД-2026"
draw.text((W // 2, fy1 + 140), badge_text, font=font_coords, fill=(160, 180, 205), anchor="mm")

# Names
names_text = "Алексей & Мария"
draw.text((W // 2, fy1 + 290), names_text, font=font_names, fill=(255, 255, 255), anchor="mm")

# Message
msg_text = "«Ты — мой космос и моя бесконечность. С годовщиной!»"
draw.text((W // 2, fy1 + 450), msg_text, font=font_msg, fill=(235, 238, 245), anchor="mm")

# Footer
coord_text = "КООРДИНАТЫ: 14.16° N, 22.50° W  •  14.02.2026"
draw.text((W // 2, fy2 - 70), coord_text, font=font_coords, fill=col_gold, anchor="mm")

# Filter slight blur
img = img.filter(ImageFilter.GaussianBlur(radius=0.4))
img.save("rover_engraving_preview.png")
print("Saved rover_engraving_preview.png successfully")
