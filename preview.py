"""Build and open the local preview. Stop with Ctrl+C."""
import argparse
import functools
import http.server
from pathlib import Path
import subprocess
import sys
import threading
import webbrowser

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--port', type=int, default=8000)
parser.add_argument('--no-browser', action='store_true')
args = parser.parse_args()
subprocess.run([sys.executable, str(ROOT / 'build.py')], cwd=ROOT, check=True)
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT / 'dist'))
with http.server.ThreadingHTTPServer(('127.0.0.1', args.port), handler) as server:
    address = f'http://127.0.0.1:{args.port}/'
    print(f'Local preview: {address}', flush=True)
    if not args.no_browser:
        threading.Timer(.5, lambda: webbrowser.open(address)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nPreview stopped.')
