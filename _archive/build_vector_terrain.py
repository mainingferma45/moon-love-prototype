import math
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

print("Processing authentic vector-enhanced NASA lunar terrain...")

# Load NASA textures
moon_color = Image.open('textures/moon_1024.jpg').convert('L')
moon_bump = Image.open('textures/moon_bump.jpg').convert('L')
moon_normal = Image.open('textures/moon_normal_2k.jpg').convert('RGB')

# Resize bump to 2048x1024 for high-resolution vector extraction
W, H = 2048, 1024
bump_2k = moon_bump.resize((W, H), Image.Resampling.LANCZOS)
color_2k = moon_color.resize((W, H), Image.Resampling.LANCZOS)

# 1. Vectorized Crater Rim Extraction (Sobel / Laplacian Edge Enhancement)
# High-pass filter to extract all crater rims and micro-relief
edges = bump_2k.filter(ImageFilter.FIND_EDGES)
edges = ImageEnhance.Contrast(edges).enhance(2.2)

# 2. Vector Stylized Albedo:
# Enhance contrast of Maria (dark basalt) vs Highlands (bright anorthosite)
# Blend with crisp crater rims for vector-etched photographic appearance
enhancer = ImageEnhance.Contrast(color_2k)
high_contrast_albedo = enhancer.enhance(1.45)

# Unsharp mask for crisp geological definition at close-up
crisp_albedo = high_contrast_albedo.filter(ImageFilter.UnsharpMask(radius=2, percent=180, threshold=3))

# Composite with vector edges
vector_albedo = Image.new('L', (W, H))
c_data = crisp_albedo.load()
e_data = edges.load()
v_data = vector_albedo.load()

for y in range(H):
    for x in range(W):
        base = c_data[x, y]
        edge = e_data[x, y]
        # Highlight crater rims with crisp vector brightness
        val = min(255, int(base + edge * 0.45))
        v_data[x, y] = val

vector_albedo_rgb = Image.merge('RGB', (vector_albedo, vector_albedo, vector_albedo))
vector_albedo_rgb.save('textures/vector_lunar_albedo.jpg', quality=95)
print("vector_lunar_albedo.jpg saved!")

# 3. Enhanced 3D Normal Map with Vector Crater Rims & Topographic Contours
# Compute multi-scale normal map from high-res bump
b_data = bump_2k.load()
vector_normal = Image.new('RGB', (W, H), (128, 128, 255))
vn_data = vector_normal.load()

scale_xy = 3.2
for y in range(H):
    y_prev = max(0, y - 1)
    y_next = min(H - 1, y + 1)
    for x in range(W):
        x_prev = (x - 1) % W
        x_next = (x + 1) % W
        
        # Terrain gradients
        dz_dx = (b_data[x_next, y] - b_data[x_prev, y]) * scale_xy
        dz_dy = (b_data[x, y_next] - b_data[x, y_prev]) * scale_xy
        
        # Add high-frequency edge accentuation for vector-crisp rims
        edge_dx = (e_data[x_next, y] - e_data[x_prev, y]) * 0.8
        edge_dy = (e_data[x, y_next] - e_data[x, y_prev]) * 0.8
        
        nx = -(dz_dx + edge_dx)
        ny = -(dz_dy + edge_dy)
        nz = 255.0
        length = math.sqrt(nx*nx + ny*ny + nz*nz)
        
        r = int((nx / length * 0.5 + 0.5) * 255)
        g = int((ny / length * 0.5 + 0.5) * 255)
        b = int((nz / length * 0.5 + 0.5) * 255)
        vn_data[x, y] = (r, g, b)

vector_normal.save('textures/vector_lunar_normal.jpg', quality=95)
print("vector_lunar_normal.jpg saved!")

# 4. Generate Topographic Contour Glow Map for the Shadow Side
# On the dark side of the Moon, crater rims and contours catch faint luminous topographical lines
topo_glow = edges.filter(ImageFilter.GaussianBlur(radius=0.5))
topo_glow = ImageEnhance.Contrast(topo_glow).enhance(2.5)
topo_glow.save('textures/vector_lunar_topo_glow.jpg', quality=95)
print("vector_lunar_topo_glow.jpg saved!")
