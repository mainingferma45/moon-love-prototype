import math
from PIL import Image

# Load NASA textures
moon_tex = Image.open('textures/moon_1024.jpg').convert('RGB')
tex_w, tex_h = moon_tex.size

# Gabriel Taubin Heart Function
def F(x, y, z):
    a = x*x + 2.25*z*z + y*y - 1.0
    return a*a*a - x*x * (y**3) - 0.1125 * z*z * (y**3)

Y0 = 0.15

def get_surface_point(dx, dy, dz):
    r_lo, r_hi = 0.0, 2.5
    for _ in range(18):
        mid = 0.5 * (r_lo + r_hi)
        if F(dx*mid, Y0 + dy*mid, dz*mid) < 0:
            r_lo = mid
        else:
            r_hi = mid
    r = 0.5 * (r_lo + r_hi)
    return (dx*r, Y0 + dy*r, dz*r)

# Render a realistic ray-marched image of the Heart-Moon using NASA texture
W, H = 600, 600
img = Image.new('RGB', (W, H), (10, 11, 15))

# Sunlight direction
lx, ly, lz = 0.6, 0.45, 0.65
ll = math.sqrt(lx*lx + ly*ly + lz*lz)
lx /= ll; ly /= ll; lz /= ll

# Earthshine direction (subtle bluish fill light)
ex, ey, ez = -0.5, -0.3, -0.8
el = math.sqrt(ex*ex + ey*ey + ez*ez)
ex /= el; ey /= el; ez /= el

# Triplanar / Box mapping function for NASA moon texture
def sample_moon_triplanar(px, py, pz, nx, ny, nz):
    # Triplanar projection
    scale = 0.45
    
    # Weights based on normal
    wx = abs(nx)**3
    wy = abs(ny)**3
    wz = abs(nz)**3
    w_sum = wx + wy + wz + 1e-6
    wx /= w_sum
    wy /= w_sum
    wz /= w_sum
    
    # Sample 3 planes
    # Plane X (project onto YZ)
    u_x = (pz * scale) % 1.0
    v_x = (py * scale) % 1.0
    c_x = moon_tex.getpixel((int(u_x * (tex_w-1)), int((1.0 - v_x) * (tex_h-1))))
    
    # Plane Y (project onto XZ)
    u_y = (px * scale) % 1.0
    v_y = (pz * scale) % 1.0
    c_y = moon_tex.getpixel((int(u_y * (tex_w-1)), int((1.0 - v_y) * (tex_h-1))))
    
    # Plane Z (project onto XY)
    u_z = (px * scale + 0.5) % 1.0
    v_z = (py * scale + 0.5) % 1.0
    c_z = moon_tex.getpixel((int(u_z * (tex_w-1)), int((1.0 - v_z) * (tex_h-1))))
    
    r = int(c_x[0]*wx + c_y[0]*wy + c_z[0]*wz)
    g = int(c_x[1]*wx + c_y[1]*wy + c_z[1]*wz)
    b = int(c_x[2]*wx + c_y[2]*wy + c_z[2]*wz)
    return r, g, b

# Grid of front surface
scale = 190.0
for py in range(H):
    y = -(py - H * 0.48) / scale
    for px in range(W):
        x = (px - W * 0.5) / scale
        
        # Check if inside heart cross section
        a = x*x + y*y - 1.0
        y3 = y*y*y
        rhs = x*x * y3
        cu = 0.1125 * y3
        if a*a*a - rhs <= 0:
            # Find z >= 0
            lo, hi = 0.0, 1.8
            vhi = 2.25 * hi + a
            if vhi*vhi*vhi - cu*hi - rhs >= 0:
                for _ in range(14):
                    m = 0.5 * (lo + hi)
                    vm = 2.25 * m + a
                    if vm*vm*vm - cu*m - rhs < 0:
                        lo = m
                    else:
                        hi = m
                z = math.sqrt(hi)
                
                # Compute surface normal
                # F(x, y, z) = 0. Gradient nabla F:
                # F = (x^2 + 2.25 z^2 + y^2 - 1)^3 - x^2 y^3 - 0.1125 z^2 y^3
                # dF/dx = 3*(...)^2 * 2x - 2x y^3
                # dF/dy = 3*(...)^2 * 2y - 3 x^2 y^2 - 0.1125 * 3 z^2 y^2
                # dF/dz = 3*(...)^2 * 4.5z - 0.225 z y^3
                val = x*x + 2.25*z*z + y*y - 1.0
                val2 = val*val
                nx = 6.0 * val2 * x - 2.0 * x * y3
                ny = 6.0 * val2 * y - 3.0 * x*x * y*y - 0.3375 * z*z * y*y
                nz = 13.5 * val2 * z - 0.225 * z * y3
                nl = math.sqrt(nx*nx + ny*ny + nz*nz)
                if nl > 0:
                    nx /= nl; ny /= nl; nz /= nl
                    
                    # Lunar color via Triplanar mapping
                    cr, cg, cb = sample_moon_triplanar(x, y, z, nx, ny, nz)
                    
                    # Lighting: Direct Sunlight + Earthshine + Ambient
                    ndotl = max(0.0, nx*lx + ny*ly + nz*lz)
                    # Moonlight has sharp terminator:
                    diffuse = ndotl
                    
                    # Earthshine (subtle blue-gray tint on shadow side)
                    ndote = max(0.0, nx*ex + ny*ey + nz*ez)
                    earthshine = ndote * 0.18
                    
                    ambient = 0.08
                    
                    light_factor = ambient + diffuse * 1.35
                    
                    final_r = min(255, int(cr * light_factor + earthshine * 60))
                    final_g = min(255, int(cg * light_factor + earthshine * 75))
                    final_b = min(255, int(cb * light_factor + earthshine * 110))
                    
                    img.putpixel((px, py), (final_r, final_g, final_b))

img.save('moon_heart_triplanar_preview.png')
print("moon_heart_triplanar_preview.png saved!")
