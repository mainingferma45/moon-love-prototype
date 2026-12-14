import os
import json
import subprocess

def render_monument(text, output_png_path, max_width=1760, max_height=260):
    with open('vector_stone_font/manifest.json', 'r', encoding='utf-8') as f:
        manifest = json.load(f)
        
    glyphs = manifest['glyphs']
    upper_text = text.upper()
    
    # Calculate total aspect ratio
    total_aspect = 0.0
    for ch in upper_text:
        if ch == ' ':
            total_aspect += 0.42
        elif ch in glyphs:
            total_aspect += glyphs[ch]['aspect']
        else:
            total_aspect += 0.80
            
    # Calculate optimal target_height to fit inside max_width
    effective_aspect = total_aspect - (len(upper_text) - 1) * 0.05
    calc_height = int(max_width / max(1.0, effective_aspect))
    target_height = min(max_height, max(120, calc_height))
    spacing = -int(target_height * 0.05)
    
    temp_html = output_png_path.replace('.png', '_temp.html')
    
    html = []
    html.append('<!DOCTYPE html>')
    html.append('<html><head><meta charset="UTF-8">')
    html.append('<style>')
    html.append('  * { margin: 0; padding: 0; box-sizing: border-box; }')
    html.append('  html, body { width: 2048px; height: 500px; background: transparent; overflow: hidden; }')
    html.append('  .container { width: 2048px; height: 500px; display: flex; align-items: center; justify-content: center; }')
    html.append('  .monument-row { display: flex; align-items: flex-end; justify-content: center; }')
    html.append(f'  .glyph-img {{ height: {target_height}px; width: auto; display: block; }}')
    html.append('</style>')
    html.append('</head><body>')
    html.append('  <div class="container">')
    html.append('    <div class="monument-row">')
    
    for i, ch in enumerate(upper_text):
        if ch == ' ':
            sp_w = int(target_height * 0.42)
            html.append(f'      <div style="width: {sp_w}px;"></div>')
            continue
            
        if ch in glyphs:
            info = glyphs[ch]
            margin_left = f"margin-left: {spacing}px;" if i > 0 else ""
            html.append(f'      <img class="glyph-img" style="{margin_left}" src="vector_stone_font/{info["file"]}" alt="{ch}" />')
            
    html.append('    </div>')
    html.append('  </div>')
    html.append('</body></html>')
    
    with open(temp_html, 'w', encoding='utf-8') as f:
        f.write("\n".join(html))
        
    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    abs_html = os.path.abspath(temp_html).replace('\\', '/')
    abs_png = os.path.abspath(output_png_path)
    
    cmd = [
        chrome_path,
        '--headless=new',
        f'--screenshot={abs_png}',
        '--window-size=2048,500',
        '--default-background-color=00000000',
        f'file:///{abs_html}'
    ]
    subprocess.run(cmd, check=True)
    if os.path.exists(temp_html):
        os.remove(temp_html)
    print(f"Rendered: '{text}' (H={target_height}px) -> {output_png_path}")

if __name__ == '__main__':
    items = [
        ('Алексей & Мария', 'assembled_alexey_maria.png'),
        ('Данил + Катя', 'assembled_danil_katya.png'),
        ('Сергей & Анна', 'assembled_sergey_anna.png'),
        ('Максим & Елена', 'assembled_maxim_elena.png'),
        ('Артемида 2026', 'assembled_artemis_2026.png')
    ]
    for text, png_name in items:
        render_monument(text, png_name)
