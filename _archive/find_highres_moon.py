import urllib.request
import json
import re

urls = [
    "https://svs.gsfc.nasa.gov/4720/",
    "https://www.solarsystemscope.com/textures/"
]

headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

for url in urls:
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read().decode('utf-8', errors='ignore')
            print(f"=== Links from {url} ===")
            matches = re.findall(r'href=[\'"]([^\'"]+?\.(?:jpg|png|tif|jpeg))[\'"]', content, re.IGNORECASE)
            for m in matches:
                if any(k in m.lower() for k in ['moon', 'lroc', 'color', '4k', '2k', '8k']):
                    print("Match:", m)
    except Exception as e:
        print(f"Error for {url}: {e}")
