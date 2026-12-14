"""
Standalone Lunar Cell Congratulation Compositor & Decal Generator.
Isolates a single 1/1,000,000 lunar cadastral cell (SEC-LV-0000001).
Can be executed by any AI or automated pipeline without external dependencies beyond OpenCV and PIL.
"""

import os
import sys
import numpy as np
from PIL import Image

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CELL_SURFACE_PATH = os.path.join(SCRIPT_DIR, "lunar_cell_surface.png")
CANVAS_WIDTH = 2048
CANVAS_HEIGHT = 1152

def process_raw_stone_image(raw_img_path, output_decal_path, output_composite_path):
    """
    Takes a raw image of stone monolithic lettering (e.g., generated on a plain background or lunar soil)
    and produces:
      1. A defringed, 100% transparent RGBA decal with pure black vacuum cast shadows (RGB=[0,0,0]).
      2. A full photorealistic composite on top of the authentic 1/1,000,000 lunar cell surface.
    """
    if not os.path.exists(raw_img_path):
        raise FileNotFoundError(f"Source image not found: {raw_img_path}")
    if not os.path.exists(CELL_SURFACE_PATH):
        raise FileNotFoundError(f"Cell ground texture not found: {CELL_SURFACE_PATH}")

    print(f"[1/4] Loading input: {os.path.basename(raw_img_path)}")
    raw_img = Image.open(raw_img_path)

    # If the input is already a full composite (e.g. generated directly on the lunar surface)
    if raw_img.size == (CANVAS_WIDTH, CANVAS_HEIGHT) and raw_img.mode in ("RGB", "RGBA"):
        print("Input matches exact canvas resolution (2048x1152).")

    # If input is RGBA (already transparent decal)
    if raw_img.mode == "RGBA":
        decal_rgba = raw_img.resize((CANVAS_WIDTH, CANVAS_HEIGHT), Image.LANCZOS)
    else:
        # Convert RGB with background into a transparent decal
        decal_rgba = extract_monument_to_rgba(raw_img)

    decal_rgba.save(output_decal_path, "PNG")
    print(f"[2/4] Saved transparent decal: {output_decal_path}")

    # Load authentic lunar cell surface
    cell_ground = Image.open(CELL_SURFACE_PATH).convert("RGBA")
    if cell_ground.size != (CANVAS_WIDTH, CANVAS_HEIGHT):
        cell_ground = cell_ground.resize((CANVAS_WIDTH, CANVAS_HEIGHT), Image.LANCZOS)

    # Composite decal onto authentic lunar surface using true alpha blending
    composite = Image.alpha_composite(cell_ground, decal_rgba)
    final_rgb = composite.convert("RGB")
    final_rgb.save(output_composite_path, "PNG", quality=98)
    print(f"[3/4] Saved final composite: {output_composite_path}")

    # Verification checks
    decal_arr = np.array(decal_rgba)
    alpha = decal_arr[:, :, 3]
    border_max = max(alpha[0, :].max(), alpha[-1, :].max(), alpha[:, 0].max(), alpha[:, -1].max())
    zero_pct = (alpha == 0).mean() * 100.0
    print(f"[4/4] Verification:")
    print(f"      - Decal zero-alpha area: {zero_pct:.2f}%")
    print(f"      - Decal outer border alpha (must be 0): {border_max}")
    if border_max == 0:
        print("      - PASS: Decal has 100% clean borders with zero seam artifacts.")
    else:
        print(f"      - WARNING: Border alpha is {border_max}, slight edge clipping may occur.")


def extract_monument_to_rgba(img_rgb, target_size=(CANVAS_WIDTH, CANVAS_HEIGHT)):
    """
    Robust defringing and extraction algorithm:
    - Isolates textured stone faces from white/light neutral ground.
    - Preserves deep black directional cast shadows with physical alpha falloff.
    - Zero white halos around rock edges.
    """
    import cv2
    arr = np.array(img_rgb.convert("RGB"), dtype=np.float32)
    h, w = arr.shape[:2]
    gray = arr.mean(axis=2)

    # High-pass texture filter via 5x5 median blur
    med = cv2.medianBlur(gray.astype(np.uint8), 5).astype(np.float32)
    roughness = np.abs(gray - med)

    # Core stone features: high micro-roughness or deeply shaded rock faces
    is_content = gray < 248
    stone_core = (roughness > 3.2) & is_content
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    stone_dilated = cv2.dilate(stone_core.astype(np.uint8), kernel)
    is_stone = ((stone_core) | ((stone_dilated > 0) & (gray < 80))) & is_content

    # Morphological closing
    k_clean = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    stone_clean = cv2.morphologyEx(is_stone.astype(np.uint8), cv2.MORPH_CLOSE, k_clean)
    stone_alpha = cv2.GaussianBlur(stone_clean.astype(np.float32), (3, 3), 0)
    stone_alpha = np.clip(stone_alpha, 0.0, 1.0)

    # Color defringing: remove white bleed from lit stone edges
    alpha_ramp = np.clip((250.0 - gray) / 12.0, 0.0, 1.0)
    safe_a = np.maximum(alpha_ramp, 0.01)[:, :, np.newaxis]
    defringed_rgb = np.clip((arr - 255.0 * (1.0 - safe_a)) / safe_a, 0.0, 255.0)

    # Cast shadow alpha on lunar regolith floor
    shadow_factor = np.clip((252.0 - gray) / 252.0, 0.0, 0.88)
    shadow_factor[gray >= 250] = 0.0
    shadow_alpha = (1.0 - stone_alpha) * shadow_factor

    # RGBA Assembly
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    for c in range(3):
        rgba[:, :, c] = np.clip(defringed_rgb[:, :, c] * stone_alpha, 0, 255).astype(np.uint8)
    total_alpha = np.clip(stone_alpha + shadow_alpha, 0.0, 1.0)
    rgba[:, :, 3] = (total_alpha * 255.0).astype(np.uint8)

    raw_decal = Image.fromarray(rgba)
    bbox = raw_decal.getbbox()
    cropped = raw_decal.crop(bbox) if bbox else raw_decal

    cw, ch = cropped.size
    max_w, max_h = 1550, 920
    scale = min(max_w / float(cw), max_h / float(ch))
    dw = int(round(cw * scale))
    dh = int(round(ch * scale))
    resized = cropped.resize((dw, dh), Image.LANCZOS)

    canvas = Image.new("RGBA", target_size, (0, 0, 0, 0))
    ox = (target_size[0] - dw) // 2
    oy = (target_size[1] - dh) // 2 + 10
    canvas.paste(resized, (ox, oy), resized)
    return canvas


if __name__ == "__main__":
    example_input = os.path.join(SCRIPT_DIR, "current_extracted_monument.png")
    out_decal = os.path.join(SCRIPT_DIR, "output_monument_decal.png")
    out_composite = os.path.join(SCRIPT_DIR, "output_cell_composite.png")

    if len(sys.argv) > 1:
        example_input = sys.argv[1]

    print(f"=== Running Standalone Lunar Cell Compositor ===")
    process_raw_stone_image(example_input, out_decal, out_composite)
