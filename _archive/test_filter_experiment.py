import base64
import generate_vector_stone_font as gvs
from shapely.geometry import Polygon

# Load texture base64
with open('textures/lunar_macro_surface.jpg', 'rb') as f:
    tex_b64 = base64.b64encode(f.read()).decode('utf-8')

clean_polys = gvs.extract_glyph_clean_polygons('fonts/Exo2-Black.ttf', 'U')
cp = clean_polys[0]
ext = [(p[0] + 100, p[1] + 120) for p in cp['exterior']]
poly = Polygon(ext).simplify(9.0)
pts = list(poly.exterior.coords)[:-1]

# Sculpt rock cuts
import random, math
random.seed(505)
sculpted = []
n = len(pts)
for i in range(n):
    p0 = pts[(i-1+n)%n]
    p1 = pts[i]
    p2 = pts[(i+1)%n]
    dx = p2[0] - p0[0]; dy = p2[1] - p0[1]
    l = math.hypot(dx, dy)
    nx = dy/l; ny = -dx/l
    disp = random.uniform(-6, 6)
    if i % 5 == 0: disp -= random.uniform(8, 16) # sheared corner
    sculpted.append((round(p1[0] + nx*disp, 2), round(p1[1] + ny*disp, 2)))

path_d = gvs.ring_to_svg_path(sculpted)

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 950" width="900" height="950">
  <defs>
    <pattern id="lunar-tex" patternUnits="userSpaceOnUse" width="800" height="800">
      <image href="data:image/jpeg;base64,{tex_b64}" width="800" height="800" preserveAspectRatio="none" />
    </pattern>

    <!-- TRUE 3D CHISELED STONE EMBOSSING & RELIEF FILTER -->
    <filter id="chiseled-lunar-3d" x="-20%" y="-20%" width="140%" height="140%">
      <!-- 1. Macro Bevel Height Map from alpha contour -->
      <feGaussianBlur in="SourceAlpha" stdDeviation="7" result="bevelHeight" />

      <!-- 2. Micro Rock Surface Height Map from Texture Luminance -->
      <!-- We load the texture via feImage or use SourceGraphic -->
      <feColorMatrix in="SourceGraphic" type="luminanceToAlpha" result="rockLuminance" />
      <feGaussianBlur in="rockLuminance" stdDeviation="0.8" result="rockSmooth" />

      <!-- 3. Combine Macro Bevel + Micro Rock Relief into unified Height Field -->
      <feComposite in="bevelHeight" in2="rockSmooth" operator="arithmetic" k1="0" k2="0.75" k3="0.55" k4="0" result="combinedHeight" />

      <!-- 4. Directional Solar Diffuse Lighting (Sun from Top-Left, 225 deg) -->
      <feDiffuseLighting in="combinedHeight" surfaceScale="14" diffuseConstant="1.6" lighting-color="#ffffff" result="sunDiffuse">
        <feDistantLight azimuth="225" elevation="46" />
      </feDiffuseLighting>

      <!-- 5. Specular Glint on chiseled ridges & crater rims -->
      <feSpecularLighting in="combinedHeight" surfaceScale="10" specularConstant="0.85" specularExponent="22" lighting-color="#ffffff" result="sunSpecular">
        <feDistantLight azimuth="225" elevation="52" />
      </feSpecularLighting>

      <!-- 6. Composite lighting with the photographic lunar rock texture -->
      <feComposite in="SourceGraphic" in2="sunDiffuse" operator="arithmetic" k1="1.30" k2="0.18" k3="0" k4="0" result="litStone" />
      <feComposite in="litStone" in2="sunSpecular" operator="arithmetic" k1="0" k2="1.0" k3="0.80" k4="0" result="finalStone" />
      
      <!-- Clip strictly to letter alpha -->
      <feComposite in="finalStone" in2="SourceAlpha" operator="in" />
    </filter>

    <filter id="shadow-blur">
      <feGaussianBlur stdDeviation="12" />
    </filter>
  </defs>

  <rect width="100%" height="100%" fill="#0a0d14" />

  <!-- Shadow -->
  <path d="{path_d}" fill="#000000" fill-opacity="0.7" filter="url(#shadow-blur)" transform="translate(60, 80)" />

  <!-- 3D Monolithic Chiseled Stone Face with Relief -->
  <path d="{path_d}" fill="url(#lunar-tex)" filter="url(#chiseled-lunar-3d)" />
</svg>'''

with open('test_chiseled_filter.svg', 'w', encoding='utf-8') as f:
    f.write(svg)

print("Saved test_chiseled_filter.svg")
