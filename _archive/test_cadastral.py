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

def get_taubin_normal(x, y, z):
    val = x*x + 2.25*z*z + y*y - 1.0
    val2 = val*val
    y3 = y*y*y
    nx = 6.0 * val2 * x - 2.0 * x * y3
    ny = 6.0 * val2 * y - 3.0 * x*x * y*y - 0.3375 * z*z * y*y
    nz = 13.5 * val2 * z - 0.225 * z * y3
    l = math.sqrt(nx*nx + ny*ny + nz*nz)
    return (nx/l, ny/l, nz/l) if l > 0 else (0, 1, 0)

def get_heart_surface_point(lat_deg, lon_deg):
    lat_rad = math.radians(lat_deg)
    lon_rad = math.radians(lon_deg)
    cos_lat = math.cos(lat_rad)
    sx = cos_lat * math.sin(lon_rad)
    sy = math.sin(lat_rad)
    sz = cos_lat * math.cos(lon_rad)
    hx, hy, hz = get_taubin_surface_point(sx, sy, sz)
    return hx * HEART_SCALE, (hy - Y0) * HEART_SCALE, hz * HEART_SCALE

def get_heart_surface_normal(lat_deg, lon_deg):
    lat_rad = math.radians(lat_deg)
    lon_rad = math.radians(lon_deg)
    cos_lat = math.cos(lat_rad)
    sx = cos_lat * math.sin(lon_rad)
    sy = math.sin(lat_rad)
    sz = cos_lat * math.cos(lon_rad)
    hx, hy, hz = get_taubin_surface_point(sx, sy, sz)
    return get_taubin_normal(hx, hy, hz)

# Given lat, lon, compute cell and its 4 corners
def compute_sector_corners(lat, lon):
    d_lat = 160.0 / 1000.0
    d_lon = 360.0 / 1000.0
    
    row = max(0, min(999, int(math.floor((lat - (-80.0)) / d_lat))))
    col = max(0, min(999, int(math.floor((lon - (-180.0)) / d_lon))))
    
    lat0 = -80.0 + row * d_lat
    lat1 = -80.0 + (row + 1) * d_lat
    lon0 = -180.0 + col * d_lon
    lon1 = -180.0 + (col + 1) * d_lon
    
    p_bl = get_heart_surface_point(lat0, lon0)
    p_br = get_heart_surface_point(lat0, lon1)
    p_tr = get_heart_surface_point(lat1, lon1)
    p_tl = get_heart_surface_point(lat1, lon0)
    
    n_bl = get_heart_surface_normal(lat0, lon0)
    n_br = get_heart_surface_normal(lat0, lon1)
    n_tr = get_heart_surface_normal(lat1, lon1)
    n_tl = get_heart_surface_normal(lat1, lon0)
    
    plot_num = row * 1000 + col + 1
    plot_id = f"SEC-#{plot_num:07d}"
    
    return {
        "plot_id": plot_id,
        "row": row, "col": col,
        "corners": [p_bl, p_br, p_tr, p_tl],
        "normals": [n_bl, n_br, n_tr, n_tl],
        "center_lat": 0.5 * (lat0 + lat1),
        "center_lon": 0.5 * (lon0 + lon1)
    }

cell = compute_sector_corners(14.2, -22.5)
print(f"Cell: {cell['plot_id']} [row: {cell['row']}, col: {cell['col']}]")
print(f"P_BL: {cell['corners'][0]}")
print(f"P_TR: {cell['corners'][2]}")
