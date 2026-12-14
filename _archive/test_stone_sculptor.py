import random
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps, ImageEnhance

def generate_noise_map(w, h, scale=20.0):
    """Simple multi-octave value noise for rock texture and strata."""
    img = Image.new('L', (w // 4, h // 4))
    pixels = img.load()
    for y in range(h // 4):
        for x in range(w // 4):
            pixels[x, y] = random.randint(0, 255)
    img = img.resize((w, h), Image.Resampling.BICUBIC)
    return img

def create_rock_letter_mask(letter, font_path, size=700, padding=150, seed=42):
    """
    Renders a letter with chiseled rock fractures, broken corners, 
    craggy edges, impact pits, and fissures.
    """
    random.seed(seed)
    font = ImageFont.truetype(font_path, size)
    
    # 1. Base clean glyph mask
    temp_img = Image.new('L', (size * 2, size * 2), 0)
    temp_draw = ImageDraw.Draw(temp_img)
    bbox = font.getbbox(letter)
    gw = bbox[2] - bbox[0]
    gh = bbox[3] - bbox[1]
    
    W = gw + padding * 2
    H = gh + padding * 2
    
    img = Image.new('L', (W, H), 0)
    draw = ImageDraw.Draw(img)
    # Center glyph
    gx = padding - bbox[0]
    gy = padding - bbox[1]
    draw.text((gx, gy), letter, font=font, fill=255)
    
    # 2. Extract edge pixels to find contours
    edge_img = img.filter(ImageFilter.FIND_EDGES)
    edge_pixels = []
    e_data = edge_img.load()
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            if e_data[x, y] > 80:
                edge_pixels.append((x, y))
                
    # 3. Chisel chips & bites along edges and corners (carve out rock gouges)
    num_chips = int(len(edge_pixels) * 0.04) + 15
    chip_draw = ImageDraw.Draw(img)
    for _ in range(num_chips):
        if not edge_pixels:
            break
        cx, cy = random.choice(edge_pixels)
        chip_rad = random.randint(8, 28)
        # Polygonal bite/chip
        pts = []
        n_pts = random.randint(4, 7)
        for i in range(n_pts):
            ang = (i / n_pts) * math.pi * 2 + random.uniform(-0.3, 0.3)
            r = chip_rad * random.uniform(0.6, 1.4)
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        # Carve out
        chip_draw.polygon(pts, fill=0)
        
    # 4. Add rough craggy rock protrusions (stone teeth)
    num_bumps = int(len(edge_pixels) * 0.03) + 10
    for _ in range(num_bumps):
        if not edge_pixels:
            break
        cx, cy = random.choice(edge_pixels)
        bump_rad = random.randint(6, 18)
        pts = []
        n_pts = random.randint(3, 6)
        for i in range(n_pts):
            ang = (i / n_pts) * math.pi * 2 + random.uniform(-0.3, 0.3)
            r = bump_rad * random.uniform(0.5, 1.3)
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        chip_draw.polygon(pts, fill=255)
        
    # 5. Micro-roughness along edge
    noise = generate_noise_map(W, H, 10.0)
    n_data = noise.load()
    m_data = img.load()
    # Dilate/erode slightly with threshold noise
    blur_edge = img.filter(ImageFilter.GaussianBlur(3.0))
    b_data = blur_edge.load()
    
    rough_img = Image.new('L', (W, H), 0)
    r_data = rough_img.load()
    for y in range(H):
        for x in range(W):
            val = b_data[x, y]
            if val > 10:
                n_val = (n_data[x, y] - 128) * 0.28
                if val + n_val > 120:
                    r_data[x, y] = 255
                    
    return rough_img, (W, H)

def render_3d_stone_monolith(letter, font_path, macro_bg_path, size=550, seed=101):
    """
    Renders a monolithic 3D stone letter standing on lunar ground, 
    matching the visual fidelity of the reference image.
    """
    mask_face, (W, H) = create_rock_letter_mask(letter, font_path, size=size, seed=seed)
    
    # Dimensions of final letter canvas with extrusion and shadow room
    ext_x = 70   # extrusion offset in X (towards right/back)
    ext_y = -80  # extrusion offset in Y (towards top/back, letter stands upright)
    sh_x = 110   # cast shadow offset X
    sh_y = 130   # cast shadow offset Y
    
    canvas_w = W + abs(ext_x) + abs(sh_x) + 160
    canvas_h = H + abs(ext_y) + abs(sh_y) + 160
    
    origin_x = 80
    origin_y = abs(ext_y) + 80
    
    result = Image.new('RGBA', (canvas_w, canvas_h), (0, 0, 0, 0))
    
    # 1. Cast Shadow onto lunar ground
    shadow_layer = Image.new('RGBA', (canvas_w, canvas_h), (0, 0, 0, 0))
    sh_draw = ImageDraw.Draw(shadow_layer)
    
    # Create elongated ground shadow projection
    num_sh_steps = 45
    for s in range(num_sh_steps, 0, -1):
        t = s / float(num_sh_steps)
        # Perspective shadow stretch
        ox = origin_x + int(s * 2.4)
        oy = origin_y + int(s * 2.8)
        alpha = int(180 * ((1.0 - t) ** 1.35))
        if alpha > 0:
            shadow_layer.paste((8, 10, 14, alpha), (ox, oy), mask_face)
            
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(12))
    result = Image.alpha_composite(result, shadow_layer)
    
    # 2. 3D Volumetric Extrusion (Rock Bedrock Strata)
    # Extrude along direction vector (ext_x, ext_y)
    num_ext_steps = 40
    ext_layer = Image.new('RGBA', (canvas_w, canvas_h), (0, 0, 0, 0))
    
    # Load lunar rock texture for sidewalls and face
    macro_tex = Image.open(macro_bg_path).convert('RGBA')
    macro_tex_w, macro_tex_h = macro_tex.size
    
    # Sub-crop texture
    rx0 = (seed * 97) % (macro_tex_w - canvas_w)
    ry0 = (seed * 131) % (macro_tex_h - canvas_h)
    tex_crop = macro_tex.crop((rx0, ry0, rx0 + canvas_w, ry0 + canvas_h))
    
    # Build stratified side walls from back (deepest) to front
    for s in range(num_ext_steps, 0, -1):
        t = s / float(num_ext_steps)
        ox = origin_x + int(t * ext_x)
        oy = origin_y + int(t * ext_y)
        
        # Geological rock strata coloring: variations in darkness with height
        strata_var = 0.85 + 0.30 * math.sin(t * 14.0 + (seed % 7))
        # Base tone: darker at bottom/back, catching light at top
        r = int(55 + (1.0 - t) * 75 * strata_var)
        g = int(60 + (1.0 - t) * 78 * strata_var)
        b = int(68 + (1.0 - t) * 85 * strata_var)
        
        # Step layer
        step_img = Image.new('RGBA', (canvas_w, canvas_h), (0, 0, 0, 0))
        step_img.paste((r, g, b, 255), (ox, oy), mask_face)
        ext_layer = Image.alpha_composite(ext_layer, step_img)
        
    # Apply vertical chiseled texture to sidewalls
    side_noise = generate_noise_map(canvas_w, canvas_h, 8.0)
    side_noise = side_noise.filter(ImageFilter.GaussianBlur(1.0))
    ext_layer = Image.composite(
        ImageEnhance.Brightness(ext_layer).enhance(1.2),
        ImageEnhance.Brightness(ext_layer).enhance(0.7),
        side_noise
    )
    result = Image.alpha_composite(result, ext_layer)
    
    # 3. Front Face: Lunar Rock Texture & Sculpted Relief
    face_ox = origin_x
    face_oy = origin_y
    
    # Crop texture for the face
    face_tex = tex_crop.copy()
    face_tex = ImageEnhance.Contrast(face_tex).enhance(1.6)
    face_tex = ImageEnhance.Brightness(face_tex).enhance(1.25)
    
    # Micro-craters on the face
    f_draw = ImageDraw.Draw(face_tex)
    random.seed(seed * 31)
    num_craters = random.randint(18, 35)
    for _ in range(num_craters):
        cx = random.randint(face_ox, face_ox + W)
        cy = random.randint(face_oy, face_oy + H)
        cr = random.randint(4, 18)
        
        # Crater inner shadow (top-left)
        f_draw.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=(30, 34, 42, 220))
        # Crater floor
        f_draw.ellipse([cx - cr * 0.75, cy - cr * 0.75, cx + cr * 0.75, cy + cr * 0.75], fill=(55, 60, 70, 200))
        # Sunlit rim highlight (bottom-right crescent)
        f_draw.arc([cx - cr - 1, cy - cr - 1, cx + cr + 1, cy + cr + 1], start=30, end=180, fill=(255, 255, 255, 240), width=2)
        
    # Deep fracture cracks penetrating the face
    num_cracks = random.randint(3, 6)
    for _ in range(num_cracks):
        start_x = random.randint(face_ox, face_ox + W)
        start_y = random.randint(face_oy, face_oy + H)
        crack_len = random.randint(40, 120)
        ang = random.uniform(0, math.pi * 2)
        cur_x, cur_y = start_x, start_y
        for _ in range(random.randint(4, 8)):
            next_x = cur_x + math.cos(ang) * (crack_len / 6.0) + random.uniform(-6, 6)
            next_y = cur_y + math.sin(ang) * (crack_len / 6.0) + random.uniform(-6, 6)
            # Crack shadow
            f_draw.line([(cur_x, cur_y), (next_x, next_y)], fill=(15, 18, 24, 255), width=random.randint(2, 3))
            # Crack sunlit edge
            f_draw.line([(cur_x - 1, cur_y - 1), (next_x - 1, next_y - 1)], fill=(240, 245, 255, 180), width=1)
            cur_x, cur_y = next_x, next_y
            ang += random.uniform(-0.4, 0.4)
            
    # Paste face onto result using mask_face
    face_crop = face_tex.crop((face_ox, face_oy, face_ox + W, face_oy + H))
    face_composite = Image.new('RGBA', (canvas_w, canvas_h), (0, 0, 0, 0))
    face_composite.paste(face_crop, (face_ox, face_oy), mask_face)
    result = Image.alpha_composite(result, face_composite)
    
    # 4. Chiseled Bevel Highlights & Shadows on Face Rim
    bevel_img = Image.new('RGBA', (canvas_w, canvas_h), (0, 0, 0, 0))
    b_draw = ImageDraw.Draw(bevel_img)
    
    # Sunlit highlight rim (bright crystalline frost) on top and left
    bevel_sun = Image.new('RGBA', (canvas_w, canvas_h), (0, 0, 0, 0))
    bevel_sun.paste((255, 255, 255, 210), (face_ox - 2, face_oy - 2), mask_face)
    
    # Chiseled notch shadow on bottom and right
    bevel_sh = Image.new('RGBA', (canvas_w, canvas_h), (0, 0, 0, 0))
    bevel_sh.paste((20, 24, 30, 180), (face_ox + 2, face_oy + 2), mask_face)
    
    # Combine bevels
    result = Image.alpha_composite(result, bevel_sh)
    result = Image.alpha_composite(result, bevel_sun)
    # Re-stamp face to ensure crisp interior
    result.paste(face_composite, (0, 0), face_composite)
    
    # 5. Scree and Loose Rock Fragments at Footing
    scree_draw = ImageDraw.Draw(result)
    footing_y = face_oy + H - 30
    for _ in range(random.randint(12, 22)):
        sx = random.randint(face_ox - 20, face_ox + W + 20)
        sy = footing_y + random.randint(-15, 30)
        sr = random.randint(3, 10)
        
        # Small lunar rock boulder
        pts = []
        n_p = random.randint(4, 6)
        for i in range(n_p):
            a = (i / n_p) * math.pi * 2
            pts.append((sx + sr * math.cos(a) * random.uniform(0.7, 1.3), 
                        sy + sr * math.sin(a) * random.uniform(0.7, 1.3)))
        # Shadow
        scree_draw.ellipse([sx - sr + 2, sy + sr * 0.5, sx + sr * 1.5, sy + sr * 1.2], fill=(10, 12, 16, 160))
        # Rock body
        scree_draw.polygon(pts, fill=(160, 170, 185, 255))
        # Rock highlight
        scree_draw.line([pts[0], pts[1]], fill=(255, 255, 255, 200), width=1)
        
    return result

if __name__ == '__main__':
    print("Testing stone letter sculpture...")
    font_p = 'fonts/Exo2-Black.ttf'
    tex_p = 'textures/lunar_macro_surface.jpg'
    
    # 1. Test letter 'А'
    img_a = render_3d_stone_monolith('А', font_p, tex_p, size=520, seed=101)
    img_a.save('test_stone_letter_A.png')
    print("test_stone_letter_A.png generated")
    
    # 2. Test word 'USA' (to directly compare with user's reference)
    letters = ['U', 'S', 'A']
    imgs = [render_3d_stone_monolith(l, font_p, tex_p, size=480, seed=200 + i * 37) for i, l in enumerate(letters)]
    
    total_w = sum(im.width - 140 for im in imgs) + 200
    max_h = max(im.height for im in imgs) + 100
    comp = Image.new('RGBA', (total_w, max_h), (0, 0, 0, 0))
    
    cur_x = 50
    for im in imgs:
        comp.alpha_composite(im, (cur_x, 30))
        cur_x += im.width - 140
        
    comp.save('test_stone_monolith_USA.png')
    print("test_stone_monolith_USA.png generated")
