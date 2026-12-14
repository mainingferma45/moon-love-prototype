import os
import numpy as np
from PIL import Image, ImageFilter, ImageOps, ImageEnhance

W, H = 2048, 1152

def create_feather_mask(w, h, margin_x=220, margin_y=140):
    mask = np.ones((h, w), dtype=np.float32)
    for y in range(h):
        for x in range(w):
            dx = min(x, w - 1 - x)
            dy = min(y, h - 1 - y)
            fx = min(1.0, dx / margin_x)
            fy = min(1.0, dy / margin_y)
            val = 0.5 * (1.0 - np.cos(np.pi * min(fx, fy)))
            mask[y, x] = val
    mask_img = Image.fromarray((mask * 255).astype(np.uint8), mode='L')
    return mask_img.filter(ImageFilter.GaussianBlur(14))

def composite_stone_monument(stone_path, base_terrain, target_w=1480, y_shift=20):
    stone_img = Image.open(stone_path).convert('RGB')
    sw, sh = stone_img.size

    # Scale stone image to target width
    scale = target_w / float(sw)
    nw = int(sw * scale)
    nh = int(sh * scale)
    if nh > (H - 120):
        scale = (H - 120) / float(sh)
        nw = int(sw * scale)
        nh = int(sh * scale)

    stone_scaled = stone_img.resize((nw, nh), Image.LANCZOS)
    stone_arr = np.array(stone_scaled, dtype=np.float32)
    gray = stone_arr.mean(axis=2)

    # 1. Shadow factor: values near white (>245) have factor 1.0; dark values (<50) have factor near 0
    shadow_factor = np.clip((gray - 10) / 235.0, 0.0, 1.0)[:, :, np.newaxis]

    # 2. Stone face mask (illuminated rock)
    # Background is white (gray > 244)
    # Deep shadow is gray < 55
    # Rock faces are >= 55 and <= 244
    is_rock = (gray >= 48) & (gray <= 242)
    rock_alpha = is_rock.astype(np.float32)
    # Antialias edges smoothly
    rock_alpha_img = Image.fromarray((rock_alpha * 255).astype(np.uint8), mode='L')
    rock_alpha_img = rock_alpha_img.filter(ImageFilter.GaussianBlur(1.0))
    rock_alpha_smooth = np.array(rock_alpha_img, dtype=np.float32)[:, :, np.newaxis] / 255.0

    # 3. Ground patch
    ground_arr = np.array(base_terrain, dtype=np.float32)
    ox = (W - nw) // 2
    oy = max(30, min(H - nh - 30, (H - nh) // 2 + y_shift))

    patch_ground = ground_arr[oy:oy+nh, ox:ox+nw]

    # First apply shadow darkening to the lunar ground
    shadowed_ground = patch_ground * shadow_factor

    # Overlay pure rock texture onto shadowed ground
    comp_patch = shadowed_ground * (1.0 - rock_alpha_smooth) + stone_arr * rock_alpha_smooth

    ground_arr[oy:oy+nh, ox:ox+nw] = comp_patch

    result_rgb = Image.fromarray(np.clip(ground_arr, 0, 255).astype(np.uint8))
    return result_rgb

def main():
    print('Generating photorealistic lunar stone monuments identical to reference...')
    ref_path = r'c:\Projects\MyProject\moon_love_prototype\пример\Каменное признание на Луне.png'
    ref = Image.open(ref_path).convert('RGB')
    feather_mask = create_feather_mask(W, H, margin_x=220, margin_y=140)

    # 1. Plot 1: SEC-LV-0000001 (Я ТЕБЯ ЛЮБЛЮ)
    # Uses the reference benchmark photograph directly with smooth feathered edges
    p1 = ref.resize((W, H), Image.LANCZOS)
    p1_rgba = p1.copy()
    p1_rgba.putalpha(feather_mask)
    p1_rgba.save(r'c:\Projects\MyProject\moon_love_prototype\assembled_ya_tebya_lyublyu.png')
    print('Plot 1: assembled_ya_tebya_lyublyu.png saved')

    brain_dir = r'C:\Users\User\.gemini\antigravity\brain\cecff54e-3dc3-4607-9966-2151636ce633'
    clean_ground_path = os.path.join(brain_dir, 'clean_lunar_ground.png')
    clean_ground = Image.open(clean_ground_path).convert('RGB')

    # 2. Plot 2: SEC-AM-0588563 (АЛЕКСЕЙ & МАРИЯ)
    am_path = os.path.join(brain_dir, 'lunar_stone_monolith_names_1793077846852.jpg')
    p2 = composite_stone_monument(am_path, clean_ground.copy(), target_w=1520, y_shift=15)
    p2_rgba = p2.copy()
    p2_rgba.putalpha(feather_mask)
    p2_rgba.save(r'c:\Projects\MyProject\moon_love_prototype\assembled_alexey_maria.png')
    print('Plot 2: assembled_alexey_maria.png saved')

    # 3. Plot 3: SEC-CU-0653406 (ДАНИЛ & КАТЯ)
    dk_path = os.path.join(brain_dir, 'lunar_stone_danil_katya_1793078198189.jpg')
    p3 = composite_stone_monument(dk_path, clean_ground.copy(), target_w=1280, y_shift=10)
    p3_rgba = p3.copy()
    p3_rgba.putalpha(feather_mask)
    p3_rgba.save(r'c:\Projects\MyProject\moon_love_prototype\assembled_danil_katya.png')
    print('Plot 3: assembled_danil_katya.png saved')

    # 4. Plot 4: SEC-VE-0387635 (СЕРГЕЙ & АННА)
    sa_path = os.path.join(brain_dir, 'sergei_anna_lunar_stone_1793078211773.jpg')
    p4 = composite_stone_monument(sa_path, clean_ground.copy(), target_w=1280, y_shift=10)
    p4_rgba = p4.copy()
    p4_rgba.putalpha(feather_mask)
    p4_rgba.save(r'c:\Projects\MyProject\moon_love_prototype\assembled_sergey_anna.png')
    print('Plot 4: assembled_sergey_anna.png saved')

    # 5. Plot 5: SEC-AU-0346406 (МАКСИМ & ЕЛЕНА)
    me_path = os.path.join(brain_dir, 'lunar_monolith_letters_maksim_elena_v3_1793078346280.jpg')
    p5 = composite_stone_monument(me_path, clean_ground.copy(), target_w=1280, y_shift=10)
    p5_rgba = p5.copy()
    p5_rgba.putalpha(feather_mask)
    p5_rgba.save(r'c:\Projects\MyProject\moon_love_prototype\assembled_maxim_elena.png')
    print('Plot 5: assembled_maxim_elena.png saved')

    print('All 5 master monuments generated successfully!')

if __name__ == '__main__':
    main()
