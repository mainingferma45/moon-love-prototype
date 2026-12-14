import urllib.request
import urllib.parse
import re
import ssl

ssl._create_default_https_context = ssl._create_unverified_context

def search_ddg(query):
    url = 'https://html.duckduckgo.com/html/?q=' + urllib.parse.quote(query)
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            html = r.read().decode('utf-8', errors='ignore')
            # Extract links
            matches = re.findall(r'href="([^"]+)"', html)
            for m in matches:
                if 'github.com' in m and ('heart' in m.lower()):
                    # Clean duckduckgo redirect link if needed
                    if 'uddg=' in m:
                        actual = urllib.parse.unquote(m.split('uddg=')[1].split('&')[0])
                        print('Found:', actual)
                    else:
                        print('Direct:', m)
    except Exception as e:
        print('Error:', e)

search_ddg('site:github.com "heart.glb"')
search_ddg('site:github.com "heart.obj"')
