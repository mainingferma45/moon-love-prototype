import math
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps

def get_lunar_rock_palette():
    """Authentic lunar anorthosite/basalt tones (neutral silver-grey, mineral charcoal)."""
    return {
        'face_base': (195, 202, 212),       # Light anorthosite highland rock
        'face_highlight': (248, 250, 255),  # Sunlit crystalline specular
        'bevel_sun': (235, 240, 248),       # Sunlit chiseled facet
        'bevel_shadow': (75, 82, 94),       # Fractured shadow facet
        'wall_light': (130, 138, 150),      # Grazing light rock wall
        'wall_mid': (85, 92, 102),          # Mid-tone basalt
        'wall_dark': (42, 46, 54),          # Deep shadow rock
        'fissure': (20, 23, 28),            # Deep crevice / fracture crack
        'cast_shadow': (6, 8, 12)           # Ground shadow on regolith
    }

def sculpt_rock_glyph_mask(letter, font_path, size=500, padding=120, seed=101):
    """
    Creates an authentic chiseled stone glyph mask with:
    - Angular fractured corners (rock spalling)
    - Jagged chiseled edge displacement
    - Solid structural strokes (no perforated Swiss-cheese holes)
    """
    random.seed(seed)
    font = ImageFont.truetype(font_path, size)
    
    # Measure glyph
    temp = Image.new('L', (size * 2, size * 2), 0)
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
    b_data = base_glyph.load()
    
    outer_edge_pixels = []
    for y in range(2, H - 2, 2):
        for x in range(2, W - 2, 2):
            if e_data[x, y] > 100:
                outer_edge_pixels.append((x, y))
                
    # 3. Chisel chips ONLY along outer perimeter (cutting angular rock chips)
    sculpted = base_glyph.copy()
    s_draw = ImageDraw.Draw(sculpted)
    
    # Corner fractures: cut small triangular/polygonal rock chips
    num_chips = int(len(outer_edge_pixels) * 0.025) + 12
    for _ in range(num_chips):
        if not outer_edge_pixels:
            break
        cx, cy = random.choice(outer_edge_pixels)
        chip_w = random.randint(6, 16)
        chip_h = random.randint(6, 16)
        # Triangular chip
        p1 = (cx, cy)
        p2 = (cx + random.randint(-chip_w, chip_w), cy + random.randint(-chip_h, chip_h))
        p3 = (cx + random.randint(-chip_w, chip_w), cy + random.randint(-chip_h, chip_h))
        s_draw.polygon([p1, p2, p3], fill=0)
        
    # Micro rock bumps (chiseled tooth protrusions)
    num_bumps = int(len(outer_edge_pixels) * 0.02) + 8
    for _ in range(num_bumps):
        if not outer_edge_pixels:
            break
        cx, cy = random.choice(outer_edge_pixels)
        bw = random.randint(4, 10)
        bh = random.randint(4, 10)
        p1 = (cx, cy)
        p2 = (cx + random.randint(-bw, bw), cy + random.randint(-bh, bh))
        p3 = (cx + random.randint(-bw, bw), cy + random.randint(-bh, bh))
        s_draw.polygon([p1, p2, p3], fill=255)
        
    # 4. Rough-hewn edge filtering (gives the outline an authentic fractured rock appearance)
    # Blur slightly then threshold with subtle noise
    blurred = sculpted.filter(ImageFilter.GaussianBlur(1.8))
    bl_data = blurred.load()
    
    final_mask = Image.new('L', (W, H), 0)
    fm_data = final_mask.load()
    
    # Generate fine grain rock noise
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
                # Add jagged rock threshold jitter
                jitter = (gr_data[x, y] - 128) * 0.22
                if v + jitter > 125:
                    fm_data[x, y] = 255
                    
    return final_mask, (W, H), (gx, gy, gw, gh)

def render_authentic_stone_letter(letter, font_path, macro_tex_path, size=520, seed=101):
    """
    Renders an isolated 3D stone letter:
    - Neutral lunar gray stone color palette
    - Solid chiseled rock volume
    - 3D rock thickness with strata and vertical fissures
    - Real impact craters and surface fractures
    - Clean alpha transparency
    """
    mask, (W, H), (gx, gy, gw, gh) = sculpt_rock_glyph_mask(letter, font_path, size=size, seed=seed)
    
    # 3D Extrusion settings (aerial perspective: stone monolith stands on ground)
    ext_depth = 42       # thickness of the rock slab
    ext_angle = math.radians(65)  # perspective angle (slightly up and to the right)
    dx = int(ext_depth * math.cos(ext_angle))
    dy = -int(ext_depth * math.sin(ext_angle))
    
    sh_depth = 55        # ground cast shadow length
    sh_dx = int(sh_depth * 1.1)
    sh_dy = int(sh_depth * 1.5)
    
    pad_box = 80
    can_w = W + abs(dx) + abs(sh_dx) + pad_box * 2
    can_h = H + abs(dy) + abs(sh_dy) + pad_box * 2
    
    base_x = pad_box
    base_y = pad_box + abs(dy)
    
    result = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    
    # 1. Soft Ground Cast Shadow
    shadow = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    num_sh = 36
    for s in range(num_sh, 0, -1):
        t = s / float(num_sh)
        ox = base_x + int(s * (sh_dx / float(num_sh)))
        oy = base_y + int(s * (sh_dy / float(num_sh)))
        alpha = int(190 * ((1.0 - t) ** 1.3))
        if alpha > 0:
            shadow.paste((6, 8, 12, alpha), (ox, oy), mask)
            
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    result = Image.alpha_composite(result, shadow)
    
    # 2. 3D Rock Monolith Extrusion Walls (Layered Basalt Bedrock)
    walls = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    num_steps = 32
    
    for s in range(num_steps, 0, -1):
        t = s / float(num_steps)
        ox = base_x + int(t * dx)
        oy = base_y + int(t * dy)
        
        # Geological rock stratification: alternating darker and lighter mineral veins
        strata = 0.88 + 0.22 * math.sin(t * 16.0 + (seed % 9))
        
        # Neutral lunar stone gradient: darker at base/footing, catching light near top edge
        # Shaded from bottom footing to sunlit top
        r = int((52 + (1.0 - t) * 78) * strata)
        g = int((56 + (1.0 - t) * 82) * strata)
        b = int((64 + (1.0 - t) * 92) * strata)
        
        step_layer = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
        step_layer.paste((r, g, b, 255), (ox, oy), mask)
        walls = Image.alpha_composite(walls, step_layer)
        
    # Vertical rock chiseled tool lines and fractures on side walls
    wall_noise = Image.new('L', (can_w, can_h), 128)
    wn_pix = wall_noise.load()
    random.seed(seed * 43)
    for x in range(0, can_w, 3):
        # Vertical stone ridges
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
    
    # 3. Front Face: Natural Lunar Rock Texture (Monochrome/Silver-Grey Anorthosite)
    macro_img = Image.open(macro_tex_path).convert('L') # Convert to monochrome neutral lunar rock!
    # Crop matching region
    mw, mh = macro_img.size
    cx0 = (seed * 113) % (mw - W - 10)
    cy0 = (seed * 179) % (mh - H - 10)
    face_crop = macro_img.crop((cx0, cy0, cx0 + W, cy0 + H))
    
    # Enhance contrast and brightness for realistic highland anorthosite rock
    face_crop = ImageEnhance.Contrast(face_crop).enhance(1.7)
    face_crop = ImageEnhance.Brightness(face_crop).enhance(1.35)
    
    # Colorize to authentic cool lunar gray (not bronze!)
    face_rgb = ImageOps.colorize(face_crop, black="#2a2e38", white="#f0f4fa", mid="#8a94a6")
    
    # Micro-craters on the face
    f_draw = ImageDraw.Draw(face_rgb)
    random.seed(seed * 71)
    num_craters = random.randint(14, 26)
    for _ in range(num_craters):
        cr_x = random.randint(15, W - 15)
        cr_y = random.randint(15, H - 15)
        # Check if inside mask
        if mask.getpixel((cr_x, cr_y)) > 150:
            cr_r = random.randint(3, 12)
            # Crater shadow
            f_draw.ellipse([cr_x - cr_r, cr_y - cr_r, cr_x + cr_r, cr_y + cr_r], fill=(35, 40, 50))
            # Crater floor
            f_draw.ellipse([cr_x - cr_r*0.7, cr_y - cr_r*0.7, cr_x + cr_r*0.7, cr_y + cr_r*0.7], fill=(65, 72, 85))
            # Sunward rim highlight (top-left crescent)
            f_draw.arc([cr_x - cr_r - 1, cr_y - cr_r - 1, cr_x + cr_r + 1, cr_y + cr_r + 1], 
                       start=135, end=315, fill=(245, 250, 255), width=2)
            
    # Fine rock fracture lines (crevices)
    num_cracks = random.randint(2, 5)
    for _ in range(num_cracks):
        sx = random.randint(20, W - 20)
        sy = random.randint(20, H - 20)
        if mask.getpixel((sx, sy)) > 150:
            clen = random.randint(25, 70)
            ang = random.uniform(0, math.pi * 2)
            cx, cy = sx, sy
            for _ in range(random.randint(3, 6)):
                nx = cx + math.cos(ang) * (clen / 5.0) + random.uniform(-4, 4)
                ny = cy + math.sin(ang) * (clen / 5.0) + random.uniform(-4, 4)
                # Shadow groove
                f_draw.line([(cx, cy), (nx, ny)], fill=(18, 22, 28), width=2)
                # Specular edge
                f_draw.line([(cx - 1, cy - 1), (nx - 1, ny - 1)], fill=(235, 242, 255), width=1)
                cx, cy = nx, ny
                ang += random.uniform(-0.35, 0.35)
                
    # Composite face onto result
    face_layer = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    face_layer.paste(face_rgb, (base_x, base_y), mask)
    result = Image.alpha_composite(result, face_layer)
    
    # 4. Chiseled Bevel Facets (Sunlight rim on top-left, deep rock bevel on bottom-right)
    # Bright sunlit rock rim
    sun_rim = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    sun_rim.paste((255, 255, 255, 220), (base_x - 2, base_y - 2), mask)
    
    # Dark bevel groove
    sh_rim = Image.new('RGBA', (can_w, can_h), (0, 0, 0, 0))
    sh_rim.paste((24, 28, 36, 190), (base_x + 2, base_y + 2), mask)
    
    result = Image.alpha_composite(result, sh_rim)
    result = Image.alpha_composite(result, sun_rim)
    # Re-apply crisp face interior
    result.paste(face_rgb, (base_x, base_y), mask)
    
    # 5. Footing Regolith Scree (Small loose rock fragments around the base)
    draw_res = ImageDraw.Draw(result)
    footing_y = base_y + H - 25
    for _ in range(random.randint(8, 16)):
        rx = random.randint(base_x - 10, base_x + W + 10)
        ry = footing_y + random.randint(-10, 25)
        rr = random.randint(2, 7)
        # Small pebble polygon
        pts = []
        for i in range(5):
            a = (i / 5.0) * math.pi * 2
            pts.append((rx + rr * math.cos(a) * random.uniform(0.7, 1.3),
                        ry + rr * math.sin(a) * random.uniform(0.7, 1.3)))
        # Shadow
        draw_res.ellipse([rx - rr, ry + rr*0.5, rx + rr*1.4, ry + rr*1.2], fill=(8, 10, 14, 140))
        # Stone
        draw_res.polygon(pts, fill=(155, 165, 178, 255))
        # Highlight
        draw_res.line([pts[0], pts[1]], fill=(245, 250, 255, 200), width=1)
        
    return result

def build_alphabet_showcase():
    """Builds a comprehensive specimen sheet of the sculpted rock alphabet."""
    font_path = 'fonts/Exo2-Black.ttf'
    tex_path = 'textures/lunar_macro_surface.jpg'
    
    # Showcase letters representing distinct Cyrillic & Latin shapes + symbols
    sample_letters = ['А', 'Б', 'В', 'Д', 'Е', 'Ж', 'И', 'К', 'Л', 'М', 'О', 'Р', 'С', 'Т', 'Я', '&']
    
    rendered_letters = {}
    print("Sculpting individual stone letters...")
    for idx, char in enumerate(sample_letters):
        print(f"  Rendering letter: {char} ({idx+1}/{len(sample_letters)})...")
        img = render_authentic_stone_letter(char, font_path, tex_path, size=380, seed=100 + idx * 47)
        rendered_letters[char] = img
        
    # Compose into an elegant dark-space specimen catalog (4 columns x 5 rows)
    cols = 4
    rows = (len(sample_letters) + cols - 1) // cols
    cell_w = 420
    cell_h = 420
    
    catalog_w = cols * cell_w + 120
    catalog_h = rows * cell_h + 220
    
    catalog = Image.new('RGBA', (catalog_w, catalog_h), (12, 14, 20, 255))
    c_draw = ImageDraw.Draw(catalog)
    
    # Header
    f_head = ImageFont.truetype('fonts/Exo2-ExtraBold.ttf', 38)
    f_sub = ImageFont.truetype('fonts/Jura-Medium.ttf', 22)
    
    c_draw.text((60, 45), "LUNAR STONE ALPHABET // MONOLITHIC CHISELED GLYPHS", font=f_head, fill=(245, 248, 255))
    c_draw.text((60, 95), "3D Carved Lunar Rock Monoliths · Natural Basalt Strata · Impact Craters · Fractured Contours", font=f_sub, fill=(229, 185, 95))
    c_draw.line([(60, 135), (catalog_w - 60, 135)], fill=(60, 70, 85), width=2)
    
    for idx, char in enumerate(sample_letters):
        col = idx % cols
        row = idx // cols
        cx = 60 + col * cell_w
        cy = 160 + row * cell_h
        
        # Grid frame
        c_draw.rectangle([cx, cy, cx + cell_w - 20, cy + cell_h - 20], outline=(35, 40, 52), width=1)
        c_draw.text((cx + 15, cy + 12), f":: GLYPH [{char}] ::", font=f_sub, fill=(160, 175, 195))
        
        # Fit letter into cell
        let_img = rendered_letters[char]
        # Scale to fit cell with padding
        max_fit = cell_w - 60
        scale = min(max_fit / float(let_img.width), (cell_h - 70) / float(let_img.height))
        scaled_w = int(let_img.width * scale)
        scaled_h = int(let_img.height * scale)
        scaled_let = let_img.resize((scaled_w, scaled_h), Image.Resampling.LANCZOS)
        
        pos_x = cx + (cell_w - 20 - scaled_w) // 2
        pos_y = cy + 40 + (cell_h - 60 - scaled_h) // 2
        catalog.alpha_composite(scaled_let, (pos_x, pos_y))
        
    catalog.save('lunar_stone_alphabet_specimen.png')
    print("lunar_stone_alphabet_specimen.png successfully created!")
    
    # Also compose the full monumental word: «АЛЕКСЕЙ & МАРИЯ»
    print("Composing assembled word: «АЛЕКСЕЙ & МАРИЯ»...")
    word_chars = ['А', 'Л', 'Е', 'К', 'С', 'Е', 'Й', ' ', '&', ' ', 'М', 'А', 'Р', 'И', 'Я']
    word_imgs = []
    for c in word_chars:
        if c == ' ':
            word_imgs.append(None)
        else:
            w_img = render_authentic_stone_letter(c, font_path, tex_path, size=440, seed=random.randint(10, 9999))
            word_imgs.append(w_img)
            
    # Calculate layout with natural letter overlap and spacing
    word_canvas_w = 2800
    word_canvas_h = 750
    word_canvas = Image.new('RGBA', (word_canvas_w, word_canvas_h), (0, 0, 0, 0))
    
    cur_x = 100
    for i, w_img in enumerate(word_imgs):
        if w_img is None:
            cur_x += 110 # space
            continue
        # Slight organic vertical stagger for rock megaliths
        y_jitter = random.randint(-8, 8)
        word_canvas.alpha_composite(w_img, (cur_x, 80 + y_jitter))
        # Spacing with tight rock overlap
        cur_x += w_img.width - 110
        
    # Trim transparent borders
    word_canvas.save('test_assembled_stone_alexey.png')
    print("test_assembled_stone_alexey.png successfully created!")

if __name__ == '__main__':
    build_alphabet_showcase()
