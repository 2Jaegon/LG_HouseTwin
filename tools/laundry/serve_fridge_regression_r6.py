"""Read-only existing fridge viewer; dependency/GLB aliases avoid changing other folders."""
from pathlib import Path
import argparse,json,hashlib,shutil
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
ROOT=Path(__file__).resolve().parents[2]
ap=argparse.ArgumentParser();ap.add_argument('--port',type=int,default=4198);ap.add_argument('--three-root',type=Path,required=True);ap.add_argument('--hydrated-glb',type=Path,required=True);a=ap.parse_args();assert json.loads((a.three_root/'package.json').read_text())['version']=='0.160.0';rel='models/lg/refrigerators/G646GBB341.AKOR/web/G646GBB341-interactive.glb';pointer=(ROOT/rel).read_text(encoding='utf-8');oid=next(x.split(':')[1] for x in pointer.splitlines() if x.startswith('oid sha256:'));assert hashlib.sha256(a.hydrated_glb.read_bytes()).hexdigest()==oid;cache=ROOT/'tmp/fridge-readonly-regression/G646GBB341-interactive.glb';cache.parent.mkdir(exist_ok=True);shutil.copy2(a.hydrated_glb,cache)
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT),**kwargs)
 def translate_path(self,path):
  clean=path.split('?',1)[0];prefix='/tools/modeling/viewer/node_modules/three/'
  if clean.startswith(prefix):
   p=(a.three_root/clean[len(prefix):]).resolve();assert p.is_relative_to(a.three_root.resolve());return str(p)
  if clean=='/'+rel:return str(cache)
  return super().translate_path(path)
 def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
print('READ_ONLY_FRIDGE_VIEWER',a.port,oid,flush=True);ThreadingHTTPServer(('127.0.0.1',a.port),Handler).serve_forever()
