"""Local-only QA server: edited rules/modules must not be served from stale cache."""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from functools import partial
import argparse
R=Path(__file__).resolve().parents[3]
class Handler(SimpleHTTPRequestHandler):
 def end_headers(self):
  self.send_header('Cache-Control','no-store, max-age=0')
  super().end_headers()
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8788);args=parser.parse_args()
 print(f'QA http://127.0.0.1:{args.port}/tools/modeling/installation/index.html',flush=True)
 ThreadingHTTPServer(('127.0.0.1',args.port),partial(Handler,directory=str(R))).serve_forever()
