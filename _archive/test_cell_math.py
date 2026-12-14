import math

def F(x, y, z):
    a = x*x + 2.25*z*z + y*y - 1.0
    return a*a*a - x*x * (y**3) - 0.1125 * z*z * (y**3)

Y0 = 0.15
HEART_SCALE = 3.8

def get_taubin_surface_point(dx, dy, dz):
    r_lo, r_hi = 0.0, 2.5
    for _ in range(20):
        mid = 0.5 * (r_lo + r_hi)
        if F(dx*mid, Y0 + dy*mid, dz*mid) < 0:
            r_lo = mid
        else:
            r_hi = mid
    r = 0.5 * (r_lo + r_hi)
    return dx*r, Y0 + dy*r, dz*r

def get_heart_surface_point(lat_deg, lon_deg, scale=HEART_SCALE):
    lat_rad = math.radians(lat_deg)
    lon_rad = math.radians(lon_deg)
    cos_lat = math.cos(lat_rad)
    sx = cos_lat * math.sin(lon_rad)
    sy = math.sin(lat_rad)
    sz = cos_lat * math.cos(lon_rad)
    hx, hy, hz = get_taubin_surface_point(sx, sy, sz)
    return hx * scale, (hy - Y0) * scale, hz * scale

# 1,000,000 plots: 1000 rows (lat) x 1000 cols (lon)
TOTAL_ROWS = 1000
TOTAL_COLS = 1000
LAT_MIN, LAT_MAX = -78.0, 78.0
LON_MIN, LON_MAX = -180.0, 180.0

d_lat = (LAT_MAX - LAT_MIN) / TOTAL_ROWS # 0.156 deg
d_lon = (LON_MAX - LON_MIN) / TOTAL_COLS # 0.360 deg

def get_plot_cell(row, col):
    lat0 = LAT_MIN + row * d_lat
    lat1 = lat0 + d_lat
    lon0 = LON_MIN + col * d_lon
    lon1 = lon0 + d_lon
    
    c_lat = 0.5 * (lat0 + lat1)
    c_lon = 0.5 * (lon0 + lon1)
    
    # 4 corners
    p_bl = get_heart_surface_point(lat0, lon0)
    p_br = get_heart_surface_point(lat0, lon1)
    p_tl = get_heart_surface_point(lat1, lon0)
    p_tr = get_heart_surface_point(lat1, lon1)
    p_center = get_heart_surface_point(c_lat, c_lon)
    
    # Measure dimensions in 3D units
    w_bot = math.dist(p_bl, p_br)
    w_top = math.dist(p_tl, p_tr)
    w = 0.5 * (w_bot + w_top)
    h_left = math.dist(p_bl, p_tl)
    h_right = math.dist(p_br, p_tr)
    h = 0.5 * (h_left + h_right)
    
    plot_num = row * TOTAL_COLS + col + 1
    plot_id = f"SEC-#{plot_num:07d}"
    
    return {
        "plot_id": plot_id,
        "row": row, "col": col,
        "center_lat": c_lat, "center_lon": c_lon,
        "width_3d": w, "height_3d": h,
        "corners": [p_bl, p_br, p_tr, p_tl],
        "center": p_center
    }

# Test sample cells across the moon
for r, c in [(500, 500), (800, 200), (200, 800), (500, 0)]:
    cell = get_plot_cell(r, c)
    print(f"Cell {cell['plot_id']} at lat {cell['center_lat']:.2f}, lon {cell['center_lon']:.2f} -> 3D Size: {cell['width_3d']:.4f} x {cell['height_3d']:.4f}")
