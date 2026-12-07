from pathlib import Path
import os,sys
R=Path(__file__).resolve().parents[2];BASE=Path(os.environ.get('HOUSETWIN_BASE',R.parent/'housetwin-redesign'))
sys.path.insert(0,str(BASE/'tools'));import local_bootstrap
STORAGE=R/'tmp/water-editor-data';os.environ['STORAGE_DIR']=str(STORAGE)
from water_service import WaterService
from api.main import app,get_service
from fastapi import Depends
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.routing import Mount
from pydantic import BaseModel,ConfigDict
from functools import lru_cache
@lru_cache
def service():
 s=WaterService(storage=STORAGE);corners=[[-3,-3],[3,-3],[3,3],[-3,3]]
 s.import_local_room('local-water-qa',dict(units='m',source='synthetic_water_fixture',walls=[dict(wall_id='w'+str(i),start=a,end=corners[(i+1)%4],thickness_m=.08,scanned=dict(length_m=6,height_m=2.6)) for i,a in enumerate(corners)],objects=[],openings=[]),'정수기 검수 · 합성 도면','synthetic_fixture');return s
app.routes[:]=[r for r in app.routes if not isinstance(r,Mount)];app.dependency_overrides[get_service]=service;S=Depends(service)
class Update(BaseModel):
 model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
 state:dict|None=None
 site:dict|None=None
@app.get('/config.js')
def config():return Response('window.LGB_API="";window.LGB_LOCAL=true;',media_type='text/javascript')
@app.get('/api/projects/{pid}/placements/{plid}/water')
def get_water(pid:str,plid:str,s:WaterService=S):return s.water_data(pid,plid)
@app.put('/api/projects/{pid}/placements/{plid}/water')
def put_water(pid:str,plid:str,body:Update,s:WaterService=S):return s.set_water(pid,plid,body.state,body.site)
OVER=Path(os.environ.get('HOUSETWIN_WATER_OVERLAY',R/'integration/water/overlay/dist'))
class Overlay(StaticFiles):
 async def get_response(self,path,scope):
  p=(OVER/path).resolve()
  if p.is_relative_to(OVER.resolve()) and p.is_file():return await StaticFiles(directory=OVER).get_response(path,scope)
  return await super().get_response(path,scope)
app.mount('/',Overlay(directory=BASE/'dist',html=True),name='water-development-editor')
if __name__=='__main__':
 import uvicorn
 service();uvicorn.run(app,host='127.0.0.1',port=int(os.environ.get('HOUSETWIN_WATER_PORT','4195')))
