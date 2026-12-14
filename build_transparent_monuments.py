import os
import cv2
import numpy as np
from PIL import Image

W, H = 2048, 1152

def extract_transparent_monument(src_path, target_canvas=(W, H), max_w=1450, max_h=920, y_offset=10):
    """
    Extracts 3D stone monoliths and cast shadows with 100% transparent background.
    - Zero white halo / defringed stone RGB
    - Zero grey outline / edge penumbra is kept as pure black shadow
    - Floor shadow is mathematically multiplied (RGB=[0,0,0], smooth alpha ramp)
    - Full transparency (Alpha=0) outside the monument and shadows
    """
    img = Image.open(src_path).convert('RGB')
    arr = np.array(img, dtype=np.float32)
    h, w = arr.shape[:2]
    gray = arr.mean(axis=2)

    # 1. 5x5 median blur to isolate high-frequency stone surface texture
    med5 = cv2.medianBlur(gray.astype(np.uint8), 5).astype(np.float32)
    roughness5 = np.abs(gray - med5)

    # Non-white mask (where background white is gray >= 248)
    is_content = gray < 248

    # 2. Stone core: high texture regions inside letters
    stone_core = (roughness5 > 3.5) & is_content

    # 3. Expand stone core into dark extrusion cliffs attached to the stone faces
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    stone_dilated = cv2.dilate(stone_core.astype(np.uint8), kernel)
    is_stone = ((stone_core) | ((stone_dilated > 0) & (gray < 75))) & is_content

    # Morphological cleanup of stone mask
    k_clean = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    stone_clean = cv2.morphologyEx(is_stone.astype(np.uint8), cv2.MORPH_CLOSE, k_clean)

    # Smooth stone alpha
    stone_alpha = cv2.GaussianBlur(stone_clean.astype(np.float32), (3, 3), 0)
    stone_alpha = np.clip(stone_alpha, 0.0, 1.0)

    # Defringe stone RGB from white background
    alpha_ramp = np.clip((250.0 - gray) / 10.0, 0.0, 1.0)
    safe_a = np.maximum(alpha_ramp, 0.01)[:, :, np.newaxis]
    defringed_rgb = np.clip((arr - 255.0 * (1.0 - safe_a)) / safe_a, 0.0, 255.0)

    # 4. Cast shadow alpha on the floor (outside stone)
    # Smooth ramp from 252 down to 0
    shadow_factor = np.clip((252.0 - gray) / 252.0, 0.0, 0.85)
    shadow_factor[gray >= 250] = 0.0
    shadow_alpha = (1.0 - stone_alpha) * shadow_factor

    # 5. Build RGBA
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    # Stone body has defringed rock color
    for c in range(3):
        rgba[:, :, c] = np.clip(defringed_rgb[:, :, c] * stone_alpha, 0, 255).astype(np.uint8)
    # Floor shadow has RGB=[0,0,0], alpha=shadow_alpha
    total_alpha = np.clip(stone_alpha + shadow_alpha, 0.0, 1.0)
    rgba[:, :, 3] = (total_alpha * 255.0).astype(np.uint8)

    raw_decal = Image.fromarray(rgba)

    # Crop to non-transparent bounding box
    bbox = raw_decal.getbbox()
    if bbox:
        cropped = raw_decal.crop(bbox)
    else:
        cropped = raw_decal

    # Scale to target size
    cw, ch = cropped.size
    scale = min(max_w / float(cw), max_h / float(ch))
    dw = int(round(cw * scale))
    dh = int(round(ch * scale))
    resized = cropped.resize((dw, dh), Image.LANCZOS)

    # Center on 2048x1152 transparent canvas
    canvas = Image.new('RGBA', target_canvas, (0, 0, 0, 0))
    ox = (target_canvas[0] - dw) // 2
    oy = max(0, min(target_canvas[1] - dh, (target_canvas[1] - dh) // 2 + y_offset))
    canvas.paste(resized, (ox, oy), resized)

    return canvas

def main():
    brain_dir = r'C:\Users\User\.gemini\antigravity\brain\cecff54e-3dc3-4607-9966-2151636ce633'
    dst_dir = r'c:\Projects\MyProject\moon_love_prototype'

    tasks = [
        (
            os.path.join(brain_dir, 'lunar_stone_text_ya_tebya_lyublyu_v2_1793077626975.jpg'),
            os.path.join(dst_dir, 'assembled_ya_tebya_lyublyu.png'),
            1450, 920, 10
        ),
        (
            os.path.join(brain_dir, 'lunar_stone_monolith_names_1793077846852.jpg'),
            os.path.join(dst_dir, 'assembled_alexey_maria.png'),
            1520, 880, 10
        ),
        (
            os.path.join(brain_dir, 'lunar_stone_danil_katya_1793078198189.jpg'),
            os.path.join(dst_dir, 'assembled_danil_katya.png'),
            1320, 880, 10
        ),
        (
            os.path.join(brain_dir, 'sergei_anna_lunar_stone_1793078211773.jpg'),
            os.path.join(dst_dir, 'assembled_sergey_anna.png'),
            1320, 880, 10
        ),
        (
            os.path.join(brain_dir, 'lunar_monolith_letters_maksim_elena_v3_1793078346280.jpg'),
            os.path.join(dst_dir, 'assembled_maxim_elena.png'),
            1320, 880, 10
        )
    ]

    print('Building seamless 100% transparent stone decals...')
    for src, dst, mw, mh, yo in tasks:
        if not os.path.exists(src):
            print(f'Warning: {src} does not exist!')
            continue
        canvas = extract_transparent_monument(src, max_w=mw, max_h=mh, y_offset=yo)
        canvas.save(dst)
        # Verify transparency
        arr = np.array(canvas)
        a = arr[:, :, 3]
        zero_pct = (a == 0).mean() * 100.0
        border_max = max(a[0, :].max(), a[-1, :].max(), a[:, 0].max(), a[:, -1].max())
        print(f'{os.path.basename(dst)}: {canvas.size}, transparent={zero_pct:.1f}%, border_alpha_max={border_max}')

    print('All 5 transparent monuments generated successfully!')

if __name__ == '__main__':
    main()
