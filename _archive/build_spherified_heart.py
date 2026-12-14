import math
from PIL import Image, ImageDraw

# Gabriel Taubin Heart Function
# F(x, y, z) = (x^2 + 2.25 z^2 + y^2 - 1)^3 - x^2 y^3 - 0.1125 z^2 y^3 = 0
def F(x, y, z):
    a = x*x + 2.25*z*z + y*y - 1.0
    return a*a*a - x*x * (y**3) - 0.1125 * z*z * (y**3)

# Center of ray casting
Y0 = 0.15

def get_surface_point(dx, dy, dz):
    # Search along ray (dx*r, Y0 + dy*r, dz*r)
    r_lo, r_hi = 0.0, 2.5
    for _ in range(18):
        mid = 0.5 * (r_lo + r_hi)
        if F(dx*mid, Y0 + dy*mid, dz*mid) < 0:
            r_lo = mid
        else:
            r_hi = mid
    r = 0.5 * (r_lo + r_hi)
    return (dx*r, Y0 + dy*r, dz*r)

def build_spherified_heart(subdiv=32):
    # Spherified cube has 6 faces: +X, -X, +Y, -Y, +Z, -Z
    faces = [
        (( 1, 0, 0), (0, 1, 0), (0, 0, 1)), # +X
        ((-1, 0, 0), (0, 1, 0), (0, 0,-1)), # -X
        (( 0, 1, 0), (0, 0, 1), (1, 0, 0)), # +Y
        (( 0,-1, 0), (0, 0,-1), (1, 0, 0)), # -Y
        (( 0, 0, 1), (1, 0, 0), (0, 1, 0)), # +Z
        (( 0, 0,-1), (-1,0, 0), (0, 1, 0)), # -Z
    ]
    
    vertices = []
    triangles = []
    
    for normal, up, right in faces:
        face_start_idx = len(vertices)
        for j in range(subdiv + 1):
            v = j / subdiv * 2.0 - 1.0
            for i in range(subdiv + 1):
                u = i / subdiv * 2.0 - 1.0
                
                # Point on cube
                cx = normal[0] + right[0] * u + up[0] * v
                cy = normal[1] + right[1] * u + up[1] * v
                cz = normal[2] + right[2] * u + up[2] * v
                
                # Normalize to unit sphere
                inv_len = 1.0 / math.sqrt(cx*cx + cy*cy + cz*cz)
                sx = cx * inv_len
                sy = cy * inv_len
                sz = cz * inv_len
                
                # Project onto Taubin Heart
                hx, hy, hz = get_surface_point(sx, sy, sz)
                vertices.append((hx, hy, hz))
                
        # Build indices
        w = subdiv + 1
        for j in range(subdiv):
            for i in range(subdiv):
                v0 = face_start_idx + j * w + i
                v1 = face_start_idx + j * w + (i + 1)
                v2 = face_start_idx + (j + 1) * w + i
                v3 = face_start_idx + (j + 1) * w + (i + 1)
                
                triangles.append((v0, v1, v2))
                triangles.append((v1, v3, v2))
                
    return vertices, triangles

# Render wireframe / shaded preview from front and side
vertices, triangles = build_spherified_heart(subdiv=28)
print(f"Mesh generated: {len(vertices)} vertices, {len(triangles)} triangles")

W, H = 800, 400
img = Image.new('RGB', (W, H), (12, 14, 18))
draw = ImageDraw.Draw(img)

# Front view (X vs Y) on left half, Side view (Z vs Y) on right half
# Scale factor
scale = 130.0

# 1. Front View (Left)
cx_f = 200
cy_f = 210
draw.text((20, 20), "TAUBIN SPHERIFIED HEART: FRONT VIEW", fill=(220, 220, 220))
for v0, v1, v2 in triangles:
    p0 = vertices[v0]
    p1 = vertices[v1]
    p2 = vertices[v2]
    # Simple backface culling for front view (normal Z > 0)
    # triangle normal
    ax, ay, az = p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2]
    bx, by, bz = p2[0]-p0[0], p2[1]-p0[1], p2[2]-p0[2]
    nx = ay*bz - az*by
    ny = az*bx - ax*bz
    nz = ax*by - ay*bx
    if nz > 0:
        # Shading
        nl = math.sqrt(nx*nx + ny*ny + nz*nz)
        diff = max(0.1, (nx*0.4 + ny*0.6 + nz*0.7) / nl)
        c = int(diff * 230)
        
        x0, y0 = cx_f + p0[0]*scale, cy_f - p0[1]*scale
        x1, y1 = cx_f + p1[0]*scale, cy_f - p1[1]*scale
        x2, y2 = cx_f + p2[0]*scale, cy_f - p2[1]*scale
        draw.polygon([(x0, y0), (x1, y1), (x2, y2)], fill=(c, int(c*0.8), int(c*0.85)), outline=(int(c*0.6), int(c*0.5), int(c*0.55)))

# 2. Side View (Right)
cx_s = 600
cy_s = 210
draw.text((420, 20), "TAUBIN SPHERIFIED HEART: SIDE VIEW (Z vs Y)", fill=(220, 220, 220))
for v0, v1, v2 in triangles:
    p0 = vertices[v0]
    p1 = vertices[v1]
    p2 = vertices[v2]
    # normal X > 0 for side view
    ax, ay, az = p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2]
    bx, by, bz = p2[0]-p0[0], p2[1]-p0[1], p2[2]-p0[2]
    nx = ay*bz - az*by
    ny = az*bx - ax*bz
    nz = ax*by - ay*bx
    if nx > 0:
        nl = math.sqrt(nx*nx + ny*ny + nz*nz)
        diff = max(0.1, (nx*0.7 + ny*0.6 + nz*0.4) / nl)
        c = int(diff * 230)
        
        x0, y0 = cx_s + p0[2]*scale, cy_s - p0[1]*scale
        x1, y1 = cx_s + p1[2]*scale, cy_s - p1[1]*scale
        x2, y2 = cx_s + p2[2]*scale, cy_s - p2[1]*scale
        draw.polygon([(x0, y0), (x1, y1), (x2, y2)], fill=(c, int(c*0.8), int(c*0.85)), outline=(int(c*0.6), int(c*0.5), int(c*0.55)))

img.save('taubin_mesh_preview.png')
print("taubin_mesh_preview.png saved!")
