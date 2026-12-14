from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math
import random

W, H = 2048, 1536
img = Image.new('RGB', (W, H), (45, 48, 54))
draw = ImageDraw.Draw(img)

# 1. Regolith base noise
random.seed(42)
for y in range(0, H, 4):
    for x in range(0, W, 4):
        noise = random.randint(-18, 18)
        gray = max(25, min(75, 48 + noise))
        draw.rectangle([x, y, x+4, y+4], fill=(gray, gray+1, gray+3))

# Micro-craters
for _ in range(60):
    cx = random.randint(50, W-50)
    cy = random.randint(50, H-50)
    cr = random.randint(15, 75)
    # Rim highlight
    draw.ellipse([cx-cr-3, cy-cr-3, cx+cr+3, cy+cr+3], fill=(80, 84, 92))
    # Crater floor shadow
    draw.ellipse([cx-cr, cy-cr, cx+cr, cy+cr], fill=(24, 25, 28))

# 2. Rover Tracks (Two parallel tracks)
# Track 1 on left (x ~ 220), Track 2 on right (x ~ 1828)
def draw_rover_track(center_x, width=140):
    half = width // 2
    # Track depression
    for y in range(0, H, 2):
        draw.line([center_x - half, y, center_x + half, y], fill=(22, 23, 26), width=2)
    # Track chevron treads (Луноход / Rover mesh tire treads)
    step = 28
    for y in range(0, H, step):
        # Chevron pattern
        tread_color = (65, 70, 80)
        shadow_color = (15, 16, 18)
        # Left bar of chevron
        draw.line([center_x - half + 8, y, center_x, y + 16], fill=shadow_color, width=8)
        draw.line([center_x - half + 8, y - 2, center_x, y + 14], fill=tread_color, width=5)
        # Right bar of chevron
        draw.line([center_x + half - 8, y, center_x, y + 16], fill=shadow_color, width=8)
        draw.line([center_x + half - 8, y - 2, center_x, y + 14], fill=tread_color, width=5)
        # Ridge highlights on sides
        draw.line([center_x - half - 4, y, center_x - half - 4, y + step], fill=(85, 90, 100), width=4)
        draw.line([center_x + half + 4, y, center_x + half + 4, y + step], fill=(85, 90, 100), width=4)

draw_rover_track(230, 150)
draw_rover_track(W - 230, 150)

# Diagonal rover turn track in background
def draw_curved_rover_track():
    step = 32
    for t in range(0, 100):
        frac = t / 100.0
        x = int(320 + frac * (W - 640) + math.sin(frac * math.pi) * 80)
        y = int(80 + frac * 220)
        # Draw small chevron
        draw.line([x - 45, y - 10, x, y + 5], fill=(20, 22, 25), width=6)
        draw.line([x + 45, y - 10, x, y + 5], fill=(20, 22, 25), width=6)
        draw.line([x - 45, y - 12, x, y + 3], fill=(70, 75, 85), width=3)
        draw.line([x + 45, y - 12, x, y + 3], fill=(70, 75, 85), width=3)

draw_curved_rover_track()

# 3. Parcel Cadastral Frame in center
frame_x1, frame_y1 = 360, 260
frame_x2, frame_y2 = W - 360, H - 180

# Darkened ground foundation plate
draw.rounded_rectangle([frame_x1, frame_y1, frame_x2, frame_y2], radius=32, fill=(18, 20, 26, 220), outline=(230, 185, 95), width=6)

# Save preview
img = img.filter(ImageFilter.GaussianBlur(radius=0.5))
img.save("rover_ground_preview.png")
print("Saved rover_ground_preview.png successfully")
