import math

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

def get_normal(x, y, z):
    val = x*x + 2.25*z*z + y*y - 1.0
    val2 = val*val
    y3 = y*y*y
    nx = 6.0 * val2 * x - 2.0 * x * y3
    ny = 6.0 * val2 * y - 3.0 * x*x * y*y - 0.3375 * z*z * y*y
    nz = 13.5 * val2 * z - 0.225 * z * y3
    nl = math.sqrt(nx*nx + ny*ny + nz*nz)
    return (nx/nl, ny/nl, nz/nl) if nl > 0 else (0, 0, 1)

def build_heart_geometry(subdiv=32, scale=3.8):
    # Generates arrays for Three.js BufferGeometry
    faces = [
        (( 1, 0, 0), (0, 1, 0), (0, 0, 1)), # +X
        ((-1, 0, 0), (0, 1, 0), (0, 0,-1)), # -X
        (( 0, 1, 0), (0, 0, 1), (1, 0, 0)), # +Y
        (( 0,-1, 0), (0, 0,-1), (1, 0, 0)), # -Y
        (( 0, 0, 1), (1, 0, 0), (0, 1, 0)), # +Z
        (( 0, 0,-1), (-1,0, 0), (0, 1, 0)), # -Z
    ]
    
    positions = []
    normals = []
    uvs = []
    indices = []
    
    vert_count = 0
    for normal, up, right in faces:
        for j in range(subdiv):
            v0_f = j / subdiv * 2.0 - 1.0
            v1_f = (j + 1) / subdiv * 2.0 - 1.0
            for i in range(subdiv):
                u0_f = i / subdiv * 2.0 - 1.0
                u1_f = (i + 1) / subdiv * 2.0 - 1.0
                
                # 4 corners of the quad
                quad_corners = [
                    (u0_f, v0_f),
                    (u1_f, v0_f),
                    (u0_f, v1_f),
                    (u1_f, v1_f)
                ]
                
                quad_pts = []
                quad_uvs = []
                quad_norms = []
                
                for u_c, v_c in quad_corners:
                    cx = normal[0] + right[0] * u_c + up[0] * v_c
                    cy = normal[1] + right[1] * u_c + up[1] * v_c
                    cz = normal[2] + right[2] * u_c + up[2] * v_c
                    inv_len = 1.0 / math.sqrt(cx*cx + cy*cy + cz*cz)
                    sx = cx * inv_len
                    sy = cy * inv_len
                    sz = cz * inv_len
                    
                    hx, hy, hz = get_surface_point(sx, sy, sz)
                    nx, ny, nz = get_normal(hx, hy, hz)
                    
                    # Spherical UV
                    u = math.atan2(sz, -sx) / (2.0 * math.pi) + 0.5
                    v = math.asin(max(-1.0, min(1.0, sy))) / math.pi + 0.5
                    
                    quad_pts.append((hx * scale, (hy - Y0) * scale, hz * scale))
                    quad_norms.append((nx, ny, nz))
                    quad_uvs.append([u, v])
                    
                # Fix UV seam wrapping for the quad:
                # If any corner has u < 0.25 while another has u > 0.75, unwrap it:
                u_vals = [uv[0] for uv in quad_uvs]
                if max(u_vals) - min(u_vals) > 0.5:
                    for uv in quad_uvs:
                        if uv[0] < 0.5:
                            uv[0] += 1.0
                            
                # Add 2 triangles for quad: (0, 1, 2) and (1, 3, 2)
                # To ensure vertex sharing within quad or separate for perfect UV seam:
                # Quad corners: 0=BL, 1=BR, 2=TL, 3=TR
                for idx in [0, 1, 2, 1, 3, 2]:
                    pt = quad_pts[idx]
                    nm = quad_norms[idx]
                    uv = quad_uvs[idx]
                    positions.extend(pt)
                    normals.extend(nm)
                    uvs.extend(uv)
                    indices.append(vert_count)
                    vert_count += 1
                    
    print(f"Generated BufferGeometry data: {vert_count} vertices, {len(indices)//3} triangles")
    return positions, normals, uvs, indices

pos, norm, uvs, ind = build_heart_geometry(subdiv=32)
print("UV min:", min(uvs[0::2]), "max:", max(uvs[0::2]))
print("V min:", min(uvs[1::2]), "max:", max(uvs[1::2]))
