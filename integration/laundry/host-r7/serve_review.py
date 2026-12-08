"""Run the reviewed app copy with explicit isolated storage; no original project is opened or copied."""
from pathlib import Path
import argparse,os,sys,json,math

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--app-root',type=Path,required=True);parser.add_argument('--storage',type=Path,required=True);parser.add_argument('--port',type=int,required=True)
 args=parser.parse_args();repo=args.app_root.resolve();store=args.storage.resolve()
 if store==repo/'storage' or 'LG_HouseTwin/storage' in store.as_posix():raise ValueError('Use explicit isolated review storage')
 os.chdir(repo);sys.path[:0]=[str(repo/'services'/name) for name in ['core','recommender','blender-worker','api','mcp-server','sim']]
 for key in ['OPENAI_API_KEY','ANTHROPIC_API_KEY','GEMINI_API_KEY']:os.environ[key]=''
 os.environ.update(STORAGE_DIR=str(store),API_PORT=str(args.port),PUBLIC_BASE_URL=f'http://127.0.0.1:{args.port}',BLENDER_BIN='',SHARE_GATE='0')
 from core import config
 from core.service import Service
 from core.models import Room
 from api.main import app,get_service
 assert config.ROOT==repo
 svc=Service();marker=store/'review-projects.json';store.mkdir(parents=True,exist_ok=True)
 if not marker.exists():
  cases={}
  original=svc._rebuild
  svc._rebuild=lambda pid,*a,**kw:{'project_id':pid,'scene_state':svc.get_project(pid)['scene_state']}
  for label,skus in [('official',['FX25GAR','RD20ENER']),('cross-unconfirmed',['FG24EN','RD20ENER']),('one-body',['W2421EEAMR'])]:
   pid=svc.create_project_from_usdz((repo/'data/samples/synthetic_room.usdz').read_bytes(),'laundry-r7-review.usdz',name='세탁 R7 독립 검수 '+label)['project_id']
   pts=[[0,0],[8,0],[8,7],[0,7]]
   room=Room.model_validate({'floor':pts,'walls':[{'wall_id':f'w{i}','start':a,'end':b,'scanned':{'length_m':math.dist(a,b),'height_m':2.8}} for i,(a,b) in enumerate(zip(pts,pts[1:]+pts[:1]))]})
   svc._save_room(pid,room);ids=[]
   for i,sku in enumerate(skus):ids.append(svc.place_at(pid,sku,[2+i*2,2],math.pi/2,snap=False)['placement']['placement_id'])
   cases[label]={'project_id':pid,'ids':ids,'url':svc.get_project(pid)['customer_url']}
  svc._rebuild=original
  for case in cases.values():original(case['project_id'])
  marker.write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 app.dependency_overrides[get_service]=lambda:svc
 import uvicorn
 uvicorn.run(app,host='127.0.0.1',port=args.port)
if __name__=='__main__':main()
