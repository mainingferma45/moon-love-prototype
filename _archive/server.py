import http.server
import mimetypes
import os
import sys
import webbrowser

# Fix Windows registry MIME type issue for JS modules
mimetypes.init()
mimetypes.add_type('application/javascript', '.js')
mimetypes.add_type('text/css', '.css')
mimetypes.add_type('image/jpeg', '.jpg')
mimetypes.add_type('image/png', '.png')

# Safe UTF-8 console output on Windows
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

PORT = 8080
DIRECTORY = os.path.dirname(os.path.abspath(__file__))

class MultiThreadedHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def end_headers(self):
        # Enable CORS and caching headers
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        super().end_headers()

    def guess_type(self, path):
        # Force correct JS MIME type for ES modules
        if str(path).endswith('.js'):
            return 'application/javascript'
        if str(path).endswith('.css'):
            return 'text/css'
        if str(path).endswith('.jpg'):
            return 'image/jpeg'
        if str(path).endswith('.glb'):
            return 'model/gltf-binary'
        if str(path).endswith('.gltf'):
            return 'model/gltf+json'
        return super().guess_type(path)

def start_server():
    os.chdir(DIRECTORY)
    
    port = PORT
    for attempt in range(5):
        try:
            # ThreadingHTTPServer handles concurrent requests from browsers without blocking
            server_address = ('127.0.0.1', port)
            httpd = http.server.ThreadingHTTPServer(server_address, MultiThreadedHandler)
            url = f"http://127.0.0.1:{port}"
            print("=" * 60)
            print("  [OK] MOON OF LOVE - Multi-threaded Local Server Ready!")
            print(f"  [URL] Website address: {url}")
            print("  [INFO] Press Ctrl+C in this console to stop.")
            print("=" * 60)
            try:
                if '--no-browser' not in sys.argv:
                    webbrowser.open(url)
            except Exception:
                pass
            httpd.serve_forever()
            break
        except OSError:
            port += 1

if __name__ == '__main__':
    start_server()
