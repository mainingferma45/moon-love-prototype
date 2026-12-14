import os
import math
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps

FONT_PATH = 'fonts/Exo2-Black.ttf'
TEX_PATH = 'textures/lunar_macro_surface.jpg'

def sculpt_rock_glyph_mask(letter, font_path, size=500, padding=100, seed=101):
    """
    Creates an authentic chiseled stone glyph mask with:
    - Angular fractured corners
    - Jagged chiseled edge displacement
    - Solid structural strokes
    """
    random.seed(seed)
    font = ImageFont.truetype(font_path, size)
    
    bbox = font.getbbox(letter)
    gw = bbox[2] - bbox[0]
    gh = bbox[3] - bbox[1]
    
    W = gw + padding * 2
    H = gh + padding * 2
    
    # 1. Clean base glyph
    base_glyph = Image.new('L', (W, H), 0)
    draw = ImageDraw.Draw(base_glyph)
    gx = padding - bbox[0]
    gy = padding - bbox[1]
    draw.text((gx, gy), letter, font=font, fill=255)
    
    # 2. Extract edge pixels
    edges = base_glyph.filter(ImageFilter.FIND_EDGES)
    e_data = edges.load()
    
    outer_edge_pixels = []
    for y in range(2, H - 2, 2):
        for x in range(2, W - 2, 2):
            if e_data[x, y] > 100:
                outer_edge_pixels.append((x, y))
                
    # 3. Chisel chips ONLY along outer perimeter
    sculpted = base_glyph.copy()
    s_draw = ImageDraw.Draw(sculpted)
    
    num_chips = int(len(outer_edge_pixels) * 0.025) + 12
    for _ in range(num_chips):
        if not outer_edge_pixels:
            break
        cx, cy = random.choice(outer_edge_pixels)
        chip_w = random.randint(6, 15)
        chip_h = random.randint(6, 15)
        p1 = (cx, cy)
        p2 = (cx + random.randint(-chip_w, chip_w), cy + random.randint(-chip_h, chip_h))
        p3 = (cx + random.randint(-chip_w, chip_w), cy + random.randint(-chip_h, chip_h))
        s_draw.polygon([p1, p2, p3], fill=0)
        
    num_bumps = int(len(outer_edge_pixels) * 0.02) + 8
    for _ in range(num_bumps):
        if not outer_edge_pixels:
            break
        cx, cy = random.choice(outer_edge_pixels)
        bw = random.randint(4, 9)
        bh = random.randint(4, 9)
        p1 = (cx, cy)
        p2 = (cx + random.randint(-bw, bw), cy + random.randint(-bh, bh))
        p3 = (cx + random.randint(-bw, bw), cy + random.randint(-bh, bh))
        s_draw.polygon([p1, p2, p3], fill=255)
        
    # 4. Rough-hewn edge filtering
    blurred = sculpted.filter(ImageFilter.GaussianBlur(1.8))
    bl_data = blurred.load()
    
    final_mask = Image.new('L', (W, H), 0)
    fm_data = final_mask.load()
    
    grain = Image.new('L', (W // 2, H // 2))
    g_pix = grain.load()
    for y in range(H // 2):
        for x in range(W // 2):
            g_pix[x, y] = random.randint(0, 255)
    grain = grain.resize((W, H), Image.Resampling.BICUBIC)
    gr_data = grain.load()
    
    for y in range(H):
        for x in range(W):
            v = bl_data[x, y]
            if v > 15:
                jitter = (gr_data[x, y] - 128) * 0.22
                if v + jitter > 125:
                    fm_data[x, y] = 255
                    
    return final_mask, (W, H)

def render_stone_letter_image(letter, font_path=FONT_PATH, macro_tex_path=TEX_PATH, size=480, seed=101):
    """
    Renders an isolated 3D stone letter:
    - Neutral lunar gray stone color palette
    - Solid chiseled rock volume
    - 3D rock thickness with strata and vertical fissures
    - Real impact craters and surface fractures
    - Clean alpha transparency, tightly cropped
    """
    mask, (W, H) = sculpt_rock_glyph_mask(letter, font_path, size=size, seed=seed)
    
    # 3D Extrusion settings
    ext_depth = 40
    ext_angle = math.radians(65)
    dx = int(ext_depth * math.cos(ext_angle))
    dy = -int(ext_depth * math.sin(ext_angle))
    
    sh_depth = 50
    sh_dx = int(sh_depth * 1.1)
    sh_dy = int(sh_depth * 1.5)
    
    pad_box = 60
    can_w = W + abs(dx) + abs(sh_dx) + pad_box * 2
    can_h = H + abs(dy) + abs(sh_dy) + pad_box * 2
    
    base_x = pad_box
    base_y = pad_box + abs(dy)
    
    result = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    
    # 1. Soft Ground Cast Shadow
    shadow = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    num_sh = 32
    for s in range(num_sh, 0, -1):
        t = s / float(num_sh)
        ox = base_x + int(s * (sh_dx / float(num_sh)))
        oy = base_y + int(s * (sh_dy / float(num_sh)))
        alpha = int(185 * ((1.0 - t) ** 1.3))
        if alpha > 0:
            shadow.paste((6, 8, 12, alpha), (ox, oy), mask)
            
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    result = Image.alpha_composite(result, shadow)
    
    # 2. 3D Rock Monolith Extrusion Walls (Layered Basalt Bedrock)
    walls = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    num_steps = 30
    
    for s in range(num_steps, 0, -1):
        t = s / float(num_steps)
        ox = base_x + int(t * dx)
        oy = base_y + int(t * dy)
        strata = 0.88 + 0.22 * math.sin(t * 16.0 + (seed % 9))
        
        r = int((52 + (1.0 - t) * 78) * strata)
        g = int((56 + (1.0 - t) * 82) * strata)
        b = int((64 + (1.0 - t) * 92) * strata)
        
        step_layer = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
        step_layer.paste((r, g, b, 255), (ox, oy), mask)
        walls = Image.alpha_composite(walls, step_layer)
        
    wall_noise = Image.new('L', (can_w, can_h), 128)
    wn_pix = wall_noise.load()
    random.seed(seed * 43)
    for x in range(0, can_w, 3):
        v_val = random.randint(90, 165)
        for y in range(can_h):
            wn_pix[x, y] = v_val
            if x + 1 < can_w: wn_pix[x + 1, y] = v_val
    wall_noise = wall_noise.filter(ImageFilter.GaussianBlur(2.0))
    
    walls = Image.composite(
        ImageEnhance.Brightness(walls).enhance(1.22),
        ImageEnhance.Brightness(walls).enhance(0.78),
        wall_noise
    )
    result = Image.alpha_composite(result, walls)
    
    # 3. Front Face: Natural Lunar Rock Texture (Monochrome Cool Gray)
    macro_img = Image.open(macro_tex_path).convert('L')
    mw, mh = macro_img.size
    cx0 = (seed * 113) % (mw - W - 10)
    cy0 = (seed * 179) % (mh - H - 10)
    face_crop = macro_img.crop((cx0, cy0, cx0 + W, cy0 + H))
    
    face_crop = ImageEnhance.Contrast(face_crop).enhance(1.7)
    face_crop = ImageEnhance.Brightness(face_crop).enhance(1.35)
    face_rgb = ImageOps.colorize(face_crop, black="#2a2e38", white="#f0f4fa", mid="#8a94a6")
    
    # Micro-craters on face
    f_draw = ImageDraw.Draw(face_rgb)
    random.seed(seed * 71)
    num_craters = random.randint(12, 22)
    for _ in range(num_craters):
        cr_x = random.randint(15, W - 15)
        cr_y = random.randint(15, H - 15)
        if mask.getpixel((cr_x, cr_y)) > 150:
            cr_r = random.randint(3, 11)
            f_draw.ellipse([cr_x - cr_r, cr_y - cr_r, cr_x + cr_r, cr_y + cr_r], fill=(35, 40, 50))
            f_draw.ellipse([cr_x - cr_r*0.7, cr_y - cr_r*0.7, cr_x + cr_r*0.7, cr_y + cr_r*0.7], fill=(65, 72, 85))
            f_draw.arc([cr_x - cr_r - 1, cr_y - cr_r - 1, cr_x + cr_r + 1, cr_y + cr_r + 1], 
                       start=135, end=315, fill=(245, 250, 255), width=2)
            
    # Fine rock fracture lines
    num_cracks = random.randint(2, 4)
    for _ in range(num_cracks):
        sx = random.randint(20, W - 20)
        sy = random.randint(20, H - 20)
        if mask.getpixel((sx, sy)) > 150:
            clen = random.randint(25, 60)
            ang = random.uniform(0, math.pi * 2)
            cx, cy = sx, sy
            for _ in range(random.randint(3, 5)):
                nx = cx + math.cos(ang) * (clen / 4.0) + random.uniform(-3, 3)
                ny = cy + math.sin(ang) * (clen / 4.0) + random.uniform(-3, 3)
                f_draw.line([(cx, cy), (nx, ny)], fill=(18, 22, 28), width=2)
                f_draw.line([(cx - 1, cy - 1), (nx - 1, ny - 1)], fill=(235, 242, 255), width=1)
                cx, cy = nx, ny
                ang += random.uniform(-0.35, 0.35)
                
    face_layer = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    face_layer.paste(face_rgb, (base_x, base_y), mask)
    result = Image.alpha_composite(result, face_layer)
    
    # 4. Chiseled Bevel Facets
    sun_rim = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    sun_rim.paste((255, 255, 255, 220), (base_x - 2, base_y - 2), mask)
    sh_rim = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    sh_rim.paste((24, 28, 36, 190), (base_x + 2, base_y + 2), mask)
    
    result = Image.alpha_composite(result, sh_rim)
    result = Image.alpha_composite(result, sun_rim)
    result.paste(face_rgb, (base_x, base_y), mask)
    
    # 5. Footing Regolith Scree
    draw_res = ImageDraw.Draw(result)
    footing_y = base_y + H - 25
    for _ in range(random.randint(6, 12)):
        rx = random.randint(base_x - 10, base_x + W + 10)
        ry = footing_y + random.randint(-10, 20)
        rr = random.randint(2, 6)
        pts = []
        for i in range(5):
            a = (i / 5.0) * math.pi * 2
            pts.append((rx + rr * math.cos(a) * random.uniform(0.7, 1.3),
                        ry + rr * math.sin(a) * random.uniform(0.7, 1.3)))
        draw_res.ellipse([rx - rr, ry + rr*0.5, rx + rr*1.4, ry + rr*1.2], fill=(8, 10, 14, 140))
        draw_res.polygon(pts, fill=(155, 165, 178, 255))
        draw_res.line([pts[0], pts[1]], fill=(245, 250, 255, 200), width=1)
        
    # Crop to non-transparent bounding box with tight horizontal margins
    alpha = result.split()[3]
    bbox = alpha.getbbox()
    if bbox:
        # Keep horizontal bounds tight to letter rock, but preserve shadow
        cropped = result.crop(bbox)
        return cropped
    return result

def assemble_stone_text(text, target_width=1850, seed=42):
    """
    Composes a complete monumental text string from individually sculpted stone letters.
    """
    random.seed(seed)
    rendered_glyphs = {}
    
    # Pre-render needed characters
    for ch in set(text):
        if ch != ' ':
            rendered_glyphs[ch] = render_stone_letter_image(ch, size=460, seed=seed + ord(ch) * 19)
            
    # Measure total unscaled width with natural rock kerning
    total_raw_w = 0
    glyph_list = []
    
    for ch in text:
        if ch == ' ':
            glyph_list.append((' ', 90))
            total_raw_w += 90
        else:
            img = rendered_glyphs[ch]
            # Advance width is rock width minus shadow overhang
            adv = img.width - 45
            glyph_list.append((img, adv))
            total_raw_w += adv
            
    # Scale to target width if larger than target
    scale = 1.0
    if total_raw_w > target_width:
        scale = target_width / float(total_raw_w)
        
    max_h = max(g[0].height for g in glyph_list if g[0] != ' ')
    final_h = int(max_h * scale) + 120
    final_w = int(total_raw_w * scale) + 80
    
    comp = Image.new('RGBA', (final_w, final_h), (0, 0, 0, 0))
    
    cur_x = 40
    for g, adv in glyph_list:
        if g == ' ':
            cur_x += int(adv * scale)
        else:
            gw = int(g.width * scale)
            gh = int(g.height * scale)
            s_img = g.resize((gw, gh), Image.Resampling.LANCZOS)
            
            # Subtle organic rock vertical jitter (+- 3px)
            y_jit = random.randint(-3, 3)
            comp.alpha_composite(s_img, (cur_x, 40 + y_jit))
            cur_x += int(adv * scale)
            
    return comp

if __name__ == '__main__':
    print("Generating assembled stone monument texts...")
    t1 = assemble_stone_text("АЛЕКСЕЙ & МАРИЯ", target_width=1750, seed=101)
    t1.save("assembled_alexey_maria.png")
    print("Saved assembled_alexey_maria.png")
    
    t2 = assemble_stone_text("ДАНИЛ + КАТЯ", target_width=1500, seed=202)
    t2.save("assembled_danil_katya.png")
    print("Saved assembled_danil_katya.png")
