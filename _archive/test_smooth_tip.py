import math
from PIL import Image

moon_tex = Image.open('textures/moon_1024.jpg').convert('RGB')
tex_w, tex_h = moon_tex.size

def F(x, y, z):
    a = x*x + 2.25*z*z + y*y - 1.0
    return a*a*a - x*x * (y**3) - 0.1125 * z*z * (y**3)

Y0 = 0.15

def get_surface_point(dx, dy, dz):
    r_lo, r_hi = 0.0, 2.5
    for _ in range(20):
        mid = 0.5 * (r_lo + r_hi)
        if F(dx*mid, Y0 + dy*mid, dz*mid) < 0:
            r_lo = mid
        else:
            r_hi = mid
    r = 0.5 * (r_lo + r_hi)
    return (dx*r, Y0 + dy*r, dz*r)

def get_smooth_normal(x, y, z):
    val = x*x + 2.25*z*z + y*y - 1.0
    val2 = val*val
    y3 = y*y*y
    nx = 6.0 * val2 * x - 2.0 * x * y3
    ny = 6.0 * val2 * y - 3.0 * x*x * y*y - 0.3375 * z*z * y*y
    nz = 13.5 * val2 * z - 0.225 * z * y3
    
    # Near the bottom tip (y < -0.6), blend smoothly with radial direction from center
    # so normal points downward gracefully without any harsh pinch
    grad_len = math.sqrt(nx*nx + ny*ny + nz*nz)
    if grad_len > 0.0001:
        nx /= grad_len; ny /= grad_len; nz /= grad_len
    else:
        nx, ny, nz = 0, 1, 0
        
    rx, ry, rz = x, y - Y0, z
    rlen = math.sqrt(rx*rx + ry*ry + rz*rz)
    rdx, rdy, rdz = rx/rlen, ry/rlen, rz/rlen
    
    # Blend factor
    if y < -0.5:
        blend = min(1.0, (-0.5 - y) / 0.45) * 0.45
        nx = nx * (1.0 - blend) + rdx * blend
        ny = ny * (1.0 - blend) + rdy * blend
        nz = nz * (1.0 - blend) + rdz * blend
        fl = math.sqrt(nx*nx + ny*ny + nz*nz)
        nx /= fl; ny /= fl; nz /= fl
        
    return nx, ny, nz

W, H = 500, 500
scale = 160.0
img = Image.new('RGB', (W, H), (12, 14, 18))

# Sun
lx, ly, lz = 0.65, 0.45, 0.62
ll = math.sqrt(lx*lx + ly*ly + lz*lz)
lx /= ll; ly /= ll; lz /= ll

for py in range(H):
    y = -(py - H * 0.48) / scale
    for px in range(W):
        x = (px - W * 0.5) / scale
        
        a = x*x + y*y - 1.0
        y3 = y*y*y
        rhs = x*x * y3
        cu = 0.1125 * y3
        if a*a*a - rhs <= 0:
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
                
                nx, ny, nz = get_smooth_normal(x, y, z)
                
                rx, ry, rz = x, y - Y0, z
                rl = math.sqrt(rx*rx + ry*ry + rz*rz)
                dx, dy, dz = rx/rl, ry/rl, rz/rl
                
                u = (math.atan2(dx, dz) / (2.0 * math.pi) + 0.5) % 1.0
                v = math.asin(max(-1.0, min(1.0, dy))) / math.pi + 0.5
                
                c = moon_tex.getpixel((int(u * (tex_w-1)), int((1.0 - v) * (tex_h-1))))
                
                diff = max(0.0, nx*lx + ny*ly + nz*lz)
                light = 0.15 + 1.25 * diff
                
                img.putpixel((px, py), (
                    min(255, int(c[0] * light)),
                    min(255, int(c[1] * light)),
                    min(255, int(c[2] * light))
                ))

img.save('smooth_tip_preview.png')
print("smooth_tip_preview.png saved!")
