import math

# Taubin heart implicit function:
# F(x, y, z) = (x^2 + 2.25 z^2 + y^2 - 1)^3 - x^2 y^3 - 0.1125 z^2 y^3 = 0
def F(x, y, z):
    a = x*x + 2.25*z*z + y*y - 1.0
    return a*a*a - x*x * (y**3) - 0.1125 * z*z * (y**3)

# Test ray intersection from center (0, y0, 0)
y0 = 0.15
# Test many directions
test_dirs = []
for lat in range(-89, 90, 5):
    for lon in range(0, 360, 5):
        phi = math.radians(lat)
        theta = math.radians(lon)
        dx = math.cos(phi) * math.sin(theta)
        dy = math.sin(phi)
        dz = math.cos(phi) * math.cos(theta)
        test_dirs.append((dx, dy, dz))

all_found = True
max_r = 0
min_r = 999
for dx, dy, dz in test_dirs:
    # We want F(dx*r, y0 + dy*r, dz*r) = 0
    # At r = 0:
    val0 = F(0, y0, 0)
    # Search along r in [0.1, 2.5]
    r_lo, r_hi = 0.0, 2.5
    val_hi = F(dx*r_hi, y0 + dy*r_hi, dz*r_hi)
    if val0 > 0 or val_hi < 0:
        all_found = False
        print(f"Failed at dir {dx:.2f}, {dy:.2f}, {dz:.2f}: val0={val0:.2f}, val_hi={val_hi:.2f}")
        break
    # Binary search
    for _ in range(20):
        mid = 0.5 * (r_lo + r_hi)
        vm = F(dx*mid, y0 + dy*mid, dz*mid)
        if vm < 0:
            r_lo = mid
        else:
            r_hi = mid
    r = 0.5 * (r_lo + r_hi)
    min_r = min(min_r, r)
    max_r = max(max_r, r)

print(f"All rays found: {all_found}, min_r = {min_r:.3f}, max_r = {max_r:.3f}")
