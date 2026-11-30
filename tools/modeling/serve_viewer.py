"""Local r160 asset QA server with no conditional/cache reuse of old modules."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import argparse,json
repo=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8767);args=parser.parse_args()
version=json.loads((repo/'tools/modeling/viewer/node_modules/three/package.json').read_text())['version']
assert version=='0.160.0',f'Install the pinned viewer dependency first; found {version}'
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(repo),**kwargs)
 def send_head(self):
  if 'If-Modified-Since' in self.headers:del self.headers['If-Modified-Since']
  if 'If-None-Match' in self.headers:del self.headers['If-None-Match']
  return super().send_head()
 def end_headers(self):
  self.send_header('Cache-Control','no-store, no-cache, must-revalidate, max-age=0');super().end_headers()
print(f'Actual Three.js {version}; http://127.0.0.1:{args.port}/tools/modeling/viewer/',flush=True)
ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
