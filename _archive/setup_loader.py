import urllib.request
import ssl

ssl._create_default_https_context = ssl._create_unverified_context
url = 'https://cdn.jsdelivr.net/gh/mrdoob/three.js@r160/examples/jsm/utils/BufferGeometryUtils.js'
dest = 'c:/Projects/MyProject/moon_love_prototype/libs/BufferGeometryUtils.js'

req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
try:
    with urllib.request.urlopen(req, timeout=10) as resp:
        content = resp.read().decode('utf-8')
        content = content.replace("from 'three';", "from './three.module.js';")
        with open(dest, 'w', encoding='utf-8') as f:
            f.write(content)
        print('Saved BufferGeometryUtils.js, size:', len(content))
except Exception as e:
    print('Error:', e)

# Update GLTFLoader.js
with open('c:/Projects/MyProject/moon_love_prototype/libs/GLTFLoader.js', 'r', encoding='utf-8') as f:
    loader_code = f.read()

loader_code = loader_code.replace(
    "import { toTrianglesDrawMode } from '../utils/BufferGeometryUtils.js';",
    "import { toTrianglesDrawMode } from './BufferGeometryUtils.js';"
)
with open('c:/Projects/MyProject/moon_love_prototype/libs/GLTFLoader.js', 'w', encoding='utf-8') as f:
    f.write(loader_code)
print('Updated GLTFLoader.js successfully!')
