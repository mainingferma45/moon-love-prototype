"""
Clean Lunar Relief Generator
Generates clean, smooth, photorealistic normal and displacement maps:
1. Eliminates 1-pixel salt-and-pepper noise and polar ripple artifacts
2. Applies spherical metric compensation (cos(lat)) so craters stay round and undistorted
3. Produces velvety regolith with crisp crater rims and caldera peaks
"""
import math
from PIL import Image, ImageFilter

print("1. Loading raw displacement map...")
disp_raw = Image.open('textures/moon_displacement_2k.jpg').convert('L')
w, h = disp_raw.size

# Gentle Gaussian filtering to eliminate high-frequency salt-and-pepper noise
disp_smooth = disp_raw.filter(ImageFilter.GaussianBlur(radius=1.8))
disp_smooth.save('textures/moon_displacement_clean.jpg', 'JPEG', quality=95)
print("Saved clean displacement map.")

print("2. Generating polar-compensated Sobel normal map...")
# Load pixel data
data = disp_smooth.tobytes()

out = bytearray(w * h * 3)
scale = 1.6 # Calibrated relief strength

for y in range(h):
    lat = 90.0 - (y / (h - 1)) * 180.0
    lat_rad = math.radians(lat)
    cos_lat = max(0.12, abs(math.cos(lat_rad))) # Clamp near poles to prevent division by zero

    y_prev = max(0, y - 1)
    y_next = min(h - 1, y + 1)

    row_prev = y_prev * w
    row_curr = y * w
    row_next = y_next * w

    for x in range(w):
        x_prev = (x - 1) % w
        x_next = (x + 1) % w

        # Sobel horizontal gradient compensated for longitude compression
        dx = (data[row_curr + x_next] - data[row_curr + x_prev]) / (2.0 * cos_lat)
        # Sobel vertical gradient
        dy = (data[row_next + x] - data[row_prev + x]) / 2.0

        # Normal vector components in tangent space:
        # X points Right (+U), Y points Up (-V in texture space, so invert dy), Z points Out (+Normal)
        nx = -dx * (scale / 255.0)
        ny = dy * (scale / 255.0) # Three.js standard OpenGL normal (+Y is up)
        nz = 1.0

        inv_len = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
        nx *= inv_len
        ny *= inv_len
        nz *= inv_len

        # Map from [-1, 1] to [0, 255]
        r = int((nx * 0.5 + 0.5) * 255.0)
        g = int((ny * 0.5 + 0.5) * 255.0)
        b = int((nz * 0.5 + 0.5) * 255.0)

        idx = (row_curr + x) * 3
        out[idx] = max(0, min(255, r))
        out[idx + 1] = max(0, min(255, g))
        out[idx + 2] = max(0, min(255, b))

normal_img = Image.frombytes('RGB', (w, h), bytes(out))
normal_img.save('textures/moon_normal_clean.jpg', 'JPEG', quality=95)
print("Saved clean polar-compensated normal map: textures/moon_normal_clean.jpg")
