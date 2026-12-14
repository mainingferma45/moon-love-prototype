import math
from PIL import Image

moon_tex = Image.open('textures/moon_1024.jpg').convert('RGB')
tex_w, tex_h = moon_tex.size

def F(x, y, z):
    a = x*x + 2.25*z*z + y*y - 1.0
    return a*a*a - x*x * (y**3) - 0.1125 * z*z * (y**3)

Y0 = 0.15

def get_surface_z(x, y):
    a = x*x + y*y - 1.0
    y3 = y*y*y
    rhs = x*x * y3
    cu = 0.1125 * y3
    if a*a*a - rhs > 0:
        return None
    lo, hi = 0.0, 1.8
    vhi = 2.25 * hi + a
    if vhi*vhi*vhi - cu*hi - rhs < 0:
        return None
    for _ in range(14):
        m = 0.5 * (lo + hi)
        vm = 2.25 * m + a
        if vm*vm*vm - cu*m - rhs < 0:
            lo = m
        else:
            hi = m
    return math.sqrt(hi)

def get_normal(x, y, z):
    val = x*x + 2.25*z*z + y*y - 1.0
    val2 = val*val
    y3 = y*y*y
    nx = 6.0 * val2 * x - 2.0 * x * y3
    ny = 6.0 * val2 * y - 3.0 * x*x * y*y - 0.3375 * z*z * y*y
    nz = 13.5 * val2 * z - 0.225 * z * y3
    nl = math.sqrt(nx*nx + ny*ny + nz*nz)
    return (nx/nl, ny/nl, nz/nl) if nl > 0 else (0, 0, 1)

W, H = 400, 400
scale = 130.0

img_spherical = Image.new('RGB', (W, H), (10, 12, 16))
img_triplanar = Image.new('RGB', (W, H), (10, 12, 16))

# Sun
lx, ly, lz = 0.6, 0.45, 0.65
ll = math.sqrt(lx*lx + ly*ly + lz*lz)
lx /= ll; ly /= ll; lz /= ll

for py in range(H):
    y = -(py - H * 0.48) / scale
    for px in range(W):
        x = (px - W * 0.5) / scale
        z = get_surface_z(x, y)
        if z is not None:
            nx, ny, nz = get_normal(x, y, z)
            diff = max(0.0, nx*lx + ny*ly + nz*lz)
            light = 0.15 + 1.2 * diff
            
            # 1. Spherical mapping from center (0, Y0, 0)
            rx, ry, rz = x, y - Y0, z
            rl = math.sqrt(rx*rx + ry*ry + rz*rz)
            dx, dy, dz = rx/rl, ry/rl, rz/rl
            u_sph = (math.atan2(dz, -dx) / (2.0 * math.pi) + 0.5) % 1.0
            v_sph = (math.asin(max(-1.0, min(1.0, dy))) / math.pi + 0.5)
            
            c_sph = moon_tex.getpixel((int(u_sph * (tex_w-1)), int((1.0 - v_sph) * (tex_h-1))))
            img_spherical.putpixel((px, py), (
                min(255, int(c_sph[0] * light)),
                min(255, int(c_sph[1] * light)),
                min(255, int(c_sph[2] * light))
            ))
            
            # 2. Triplanar mapping
            tscale = 0.35
            wx = abs(nx)**4
            wy = abs(ny)**4
            wz = abs(nz)**4
            wsum = wx + wy + wz + 1e-6
            wx /= wsum; wy /= wsum; wz /= wsum
            
            u_x = (z * tscale) % 1.0; v_x = (y * tscale) % 1.0
            u_y = (x * tscale) % 1.0; v_y = (z * tscale) % 1.0
            u_z = (x * tscale + 0.5) % 1.0; v_z = (y * tscale + 0.5) % 1.0
            
            cx = moon_tex.getpixel((int(u_x * (tex_w-1)), int((1.0 - v_x) * (tex_h-1))))
            cy = moon_tex.getpixel((int(u_y * (tex_w-1)), int((1.0 - v_y) * (tex_h-1))))
            cz = moon_tex.getpixel((int(u_z * (tex_w-1)), int((1.0 - v_z) * (tex_h-1))))
            
            cr = cx[0]*wx + cy[0]*wy + cz[0]*wz
            cg = cx[1]*wx + cy[1]*wy + cz[1]*wz
            cb = cx[2]*wx + cy[2]*wy + cz[2]*wz
            
            img_triplanar.putpixel((px, py), (
                min(255, int(cr * light)),
                min(255, int(cg * light)),
                min(255, int(cb * light))
            ))

combined = Image.new('RGB', (800, 400))
combined.paste(img_spherical, (0, 0))
combined.paste(img_triplanar, (400, 0))
combined.save('mapping_comparison.png')
print("mapping_comparison.png saved!")
