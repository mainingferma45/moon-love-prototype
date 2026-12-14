import os
import sys
import json
import time
import math
import base64
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
import generate_vector_stone_font_v2 as gvs2

def build_stone_alphabet_dataset(
    output_dir='vector_stone_font',
    font_path='fonts/Exo2-Black.ttf',
    tex_path='textures/lunar_macro_surface.jpg'
):
    os.makedirs(output_dir, exist_ok=True)
    
    # Pre-cache base64 texture to avoid re-reading file for every glyph
    print(f"Loading texture '{tex_path}'...")
    with open(tex_path, 'rb') as f:
        tex_b64 = base64.b64encode(f.read()).decode('utf-8')
        
    # Pre-load font
    font = TTFont(font_path)
    glyph_set = font.getGlyphSet()
    cmap = font.getBestCmap()
    
    # Character list:
    # 1. Russian Alphabet (33)
    cyrillic = [
        'А', 'Б', 'В', 'Г', 'Д', 'Е', 'Ё', 'Ж', 'З', 'И', 'Й',
        'К', 'Л', 'М', 'Н', 'О', 'П', 'Р', 'С', 'Т', 'У', 'Ф',
        'Х', 'Ц', 'Ч', 'Ш', 'Щ', 'Ъ', 'Ы', 'Ь', 'Э', 'Ю', 'Я'
    ]
    # 2. Latin Alphabet (26)
    latin = [
        'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K',
        'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V',
        'W', 'X', 'Y', 'Z'
    ]
    # 3. Digits (10)
    digits = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9']
    
    # 4. Punctuation & symbols (7)
    symbols = ['!', '?', '+', '-', '&', '.', ',']
    
    all_chars = []
    for c in cyrillic + latin + digits + symbols:
        if c not in all_chars:
            all_chars.append(c)
            
    print(f"Total characters to process: {len(all_chars)}")
    
    manifest = {
        "font_family": "Lunar Stone 3D",
        "base_font": "Exo 2 Black",
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "glyphs": {}
    }
    
    start_time = time.time()
    success_count = 0
    
    for i, ch in enumerate(all_chars):
        code = ord(ch)
        hex_code = f"U_{code:04X}"
        # Determine human-friendly filename prefix
        if 'А' <= ch <= 'Я' or ch == 'Ё':
            prefix = "RU"
        elif 'A' <= ch <= 'Z':
            prefix = "EN"
        elif '0' <= ch <= '9':
            prefix = "NUM"
        else:
            prefix = "SYM"
            
        svg_filename = f"{prefix}_{hex_code}.svg"
        svg_filepath = os.path.join(output_dir, svg_filename)
        
        try:
            # Deterministic unique seed for each character for varied organic rock fractures
            char_seed = (code * 1999 + 1337) % 100000
            
            # Generate enhanced monolithic 3D stone SVG with pseudo-relief and textured slabs
            svg_code, vw, vh = gvs2.create_monolithic_vector_stone(
                ch,
                font_path=font_path,
                tex_path=tex_path,
                seed=char_seed
            )
            
            with open(svg_filepath, 'w', encoding='utf-8') as f:
                f.write(svg_code)
                
            manifest["glyphs"][ch] = {
                "char": ch,
                "codepoint": code,
                "hex": hex_code,
                "file": svg_filename,
                "width": vw,
                "height": vh,
                "aspect": round(vw / float(vh), 3)
            }
            success_count += 1
            if (i + 1) % 10 == 0 or (i + 1) == len(all_chars):
                print(f"  Processed {i+1}/{len(all_chars)}: '{ch}' -> {svg_filename} ({vw}x{vh})")
        except Exception as e:
            print(f"  ERROR processing '{ch}' ({hex_code}): {e}")
            
    # Save manifest.json
    manifest_path = os.path.join(output_dir, "manifest.json")
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        
    elapsed = time.time() - start_time
    print(f"\nCompleted! Generated {success_count}/{len(all_chars)} vector stone glyphs in {elapsed:.1f}s.")
    print(f"Manifest saved to: {manifest_path}")

if __name__ == '__main__':
    build_stone_alphabet_dataset()
