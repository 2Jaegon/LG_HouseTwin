"""Local-only synchronous development adapter; uses the existing editor and service.
No production routes, authentication changes or deployment. Avoids asyncio self-pipe
requirements on restricted Windows hosts. Requests retain Pydantic validation.
"""
import inspect,json,mimetypes,os,re
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit,parse_qs,unquote
import serve
from fastapi.encoders import jsonable_encoder
from fastapi.routing import APIRoute
from pydantic import TypeAdapter
from core.service import Invalid,NotFound

ALLOWED={'/api/catalog','/api/catalog/families','/api/health','/api/projects/{pid}',
 '/api/projects/{pid}/version','/api/projects/{pid}/room','/api/projects/{pid}/zones',
 '/api/projects/{pid}/placements','/api/projects/{pid}/placements/{plid}',
 '/api/projects/{pid}/pose-check','/api/projects/{pid}/results',
 '/api/projects/{pid}/placements/{plid}/water'}
ROUTES=[r for r in serve.app.routes if isinstance(r,APIRoute) and r.path in ALLOWED]
class Handler(BaseHTTPRequestHandler):
 def log_message(self,fmt,*args):
  if os.environ.get('HOUSETWIN_WATER_REQUEST_LOG'):
   from pathlib import Path
   with Path(os.environ['HOUSETWIN_WATER_REQUEST_LOG']).open('a',encoding='utf8') as log:
    log.write(json.dumps(dict(path=self.path,method=self.command,message=fmt%args),ensure_ascii=False)+'\n')
 def response(self,status,body,kind='application/json'):
  if not isinstance(body,bytes):body=json.dumps(jsonable_encoder(body),ensure_ascii=False,allow_nan=False).encode('utf8')
  self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
 def handle_request(self):
  try:
   url=urlsplit(self.path);path=unquote(url.path)
   if self.command=='GET' and path=='/config.js':return self.response(200,b'window.LGB_API="";window.LGB_LOCAL=true;','text/javascript')
   if path.startswith('/api/'):
    for route in ROUTES:
     match=route.path_regex.fullmatch(path)
     if not match or self.command not in route.methods:continue
     args=match.groupdict();query=parse_qs(url.query)
     if 'pid' in args and args['pid']!='local-water-qa':return self.response(403,{'detail':'Isolated water QA project only'})
     for field in route.dependant.query_params:
      if field.name in query:args[field.name]=TypeAdapter(field.field_info.annotation).validate_python(query[field.name][-1])
     length=int(self.headers.get('Content-Length','0'))
     if length>100000:return self.response(413,{'detail':'Request too large'})
     if route.dependant.body_params:
      field=route.dependant.body_params[0];args[field.name]=TypeAdapter(field.field_info.annotation).validate_python(json.loads(self.rfile.read(length)))
     deps=route.dependant.dependencies
     if any(d.name!='s' for d in deps):return self.response(403,{'detail':'Unsupported development route'})
     if deps:args['s']=serve.service()
     value=route.endpoint(**args)
     return self.response(route.status_code or 200,value)
    return self.response(404,{'detail':'Development route not enabled'})
   if self.command!='GET':return self.response(405,{})
   rel=path.lstrip('/') or 'index.html'
   for root in [serve.OVER,serve.BASE/'dist']:
    file=(root/rel).resolve()
    if file.is_relative_to(root.resolve()) and file.is_file():
     kind='text/javascript' if file.suffix=='.js' else mimetypes.guess_type(str(file))[0] or 'application/octet-stream'
     return self.response(200,file.read_bytes(),kind)
   return self.response(404,{'detail':'File not found'})
  except (Invalid,ValueError,TypeError) as e:self.response(422,{'detail':str(e)})
  except (NotFound,KeyError) as e:self.response(404,{'detail':str(e)})
  except Exception as e:
   import traceback;traceback.print_exc();self.response(500,{'detail':type(e).__name__})
 do_GET=do_POST=do_PUT=do_PATCH=do_DELETE=handle_request
if __name__=='__main__':
 serve.service();server=ThreadingHTTPServer(('127.0.0.1',int(os.environ.get('HOUSETWIN_WATER_PORT','4195'))),Handler)
 host,port=server.server_address
 print(json.dumps(dict(pid=os.getpid(),cwd=os.getcwd(),base=str(serve.BASE),overlay=str(serve.OVER),bound_address=host,bound_port=port,url=f'http://{host}:{port}/#/c/local-water-qa',http_verified=False)),flush=True)
 server.serve_forever()
