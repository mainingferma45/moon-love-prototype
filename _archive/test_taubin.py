import math
from PIL import Image, ImageDraw

def render_elevation():
    W, H = 300, 300
    img = Image.new('RGB', (W, H), (15, 18, 24))
    draw = ImageDraw.Draw(img)
    
    # Store z values in a grid
    grid = [[0.0]*W for _ in range(H)]
    
    for py in range(H):
        y = -(py - H*0.48) / (H * 0.32)
        y3 = y*y*y
        cu = 0.1125 * y3
        for px in range(W):
            x = (px - W*0.5) / (W * 0.32)
            a = x*x + y*y - 1.0
            rhs = x*x * y3
            
            # P(0) = a^3 - rhs
            if a*a*a - rhs <= 0:
                lo, hi = 0.0, 1.8
                # Check if hi is positive
                vhi = 2.25 * hi + a
                if vhi*vhi*vhi - cu*hi - rhs >= 0:
                    for _ in range(12):
                        mid = 0.5 * (lo + hi)
                        vm = 2.25 * mid + a
                        if vm*vm*vm - cu*mid - rhs < 0:
                            lo = mid
                        else:
                            hi = mid
                    grid[py][px] = math.sqrt(hi)
                    
    # Now shade using finite differences from precalculated grid
    lx, ly, lz = 0.5, 0.6, 0.62
    ll = math.sqrt(lx*lx + ly*ly + lz*lz)
    lx /= ll; ly /= ll; lz /= ll
    
    scale = (W * 0.32)
    for py in range(1, H-1):
        for px in range(1, W-1):
            z = grid[py][px]
            if z > 0:
                zx = (grid[py][px+1] - grid[py][px-1]) * 0.5 * scale
                zy = -(grid[py+1][px] - grid[py-1][px]) * 0.5 * scale
                nx, ny, nz = -zx, -zy, 1.0
                nl = math.sqrt(nx*nx + ny*ny + nz*nz)
                if nl > 0:
                    nx /= nl; ny /= nl; nz /= nl
                    diff = max(0.0, nx*lx + ny*ly + nz*lz)
                    spec = max(0.0, 2*(nx*lx + ny*ly + nz*lz)*nz - lz) ** 16
                    b = int(min(255, (0.2 + 0.75 * diff + 0.25 * spec) * 255))
                    draw.point((px, py), (b, int(b*0.82), int(b*0.88)))
                    
    img.save('taubin_3d_shaded.png')
    print("taubin_3d_shaded.png saved successfully!")

render_elevation()
