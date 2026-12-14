import math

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

def lat_lon_to_point(lat, lon, scale=3.8):
    phi = math.radians(90 - lat)
    theta = math.radians(lon + 180)
    sx = -math.sin(phi) * math.cos(theta)
    sy = math.cos(phi)
    sz = math.sin(phi) * math.sin(theta)
    hx, hy, hz = get_surface_point(sx, sy, sz)
    return hx * scale, (hy - Y0) * scale, hz * scale

def point_to_lat_lon(px, py, pz, scale=3.8):
    hx = px / scale
    hy = py / scale + Y0
    hz = pz / scale
    
    rx = hx
    ry = hy - Y0
    rz = hz
    rl = math.sqrt(rx*rx + ry*ry + rz*rz)
    dx, dy, dz = rx/rl, ry/rl, rz/rl
    
    lat = math.degrees(math.asin(max(-1.0, min(1.0, dy))))
    lon = math.degrees(math.atan2(dz, -dx)) - 180.0
    if lon < -180: lon += 360.0
    if lon > 180: lon -= 360.0
    return lat, lon

# Test roundtrip
test_cases = [
    (0.0, 0.0),
    (45.0, 30.0),
    (-25.0, 110.0),
    (70.0, -80.0),
    (-60.0, -150.0),
    (14.2, -22.5),
    (-24.5, 34.0)
]

for lat, lon in test_cases:
    px, py, pz = lat_lon_to_point(lat, lon)
    r_lat, r_lon = point_to_lat_lon(px, py, pz)
    err = math.sqrt((lat - r_lat)**2 + (lon - r_lon)**2)
    print(f"Original: ({lat:6.1f}, {lon:6.1f}) -> 3D: ({px:5.2f}, {py:5.2f}, {pz:5.2f}) -> Recovered: ({r_lat:6.1f}, {r_lon:6.1f}) | Error: {err:.4f}°")
