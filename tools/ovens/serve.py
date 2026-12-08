"""HouseTwin development editor with an oven overlay. Loopback only, isolated database."""
from pathlib import Path
import os,sys,json,math
R=Path(__file__).resolve().parents[2];BASE=Path(os.environ.get('HOUSETWIN_BASE',str(R.parent/'housetwin-redesign')))
sys.path.insert(0,str(BASE/'tools'))
import local_bootstrap
STORAGE=Path(os.environ.get('HOUSETWIN_OVEN_STORAGE',str(R/'tmp/editor-data'))).resolve()
assert STORAGE.is_relative_to((R/'tmp').resolve())
PROJECT=os.environ.get('HOUSETWIN_OVEN_PROJECT','local-oven-qa')
OVERLAY=(R/os.environ.get('HOUSETWIN_OVEN_INTEGRATION','integration/ovens')/'overlay/dist').resolve()
assert OVERLAY.is_relative_to((R/'integration').resolve())
os.environ['STORAGE_DIR']=str(STORAGE)
sys.path.insert(0,str(R/'tools/ovens'))
from service import OvenService
import planner
from api.main import app,get_service
from fastapi import Depends
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.routing import Mount
from pydantic import BaseModel,ConfigDict
from functools import lru_cache
@lru_cache
def oven_service():
 s=OvenService(storage=STORAGE);corners=[[-3,-3],[3,-3],[3,3],[-3,3]]
 walls=[{'wall_id':'w'+str(i),'start':a,'end':corners[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':6,'height_m':2.6}} for i,a in enumerate(corners)]
 s.import_local_room(PROJECT,{'units':'m','source':'synthetic_oven_fixture','walls':walls,'objects':[],'openings':[]},'광파오븐 검수 · 합성 도면','synthetic_fixture');return s
app.routes[:]=[r for r in app.routes if not isinstance(r,Mount)];app.dependency_overrides[get_service]=oven_service;S=Depends(oven_service)
@app.get('/config.js')
def config():return Response('window.LGB_API="";window.LGB_LOCAL=true;',media_type='text/javascript',headers={'Cache-Control':'no-store'})
@app.get('/api/local-info')
def info():return {'local_only':True,'oven_overlay':True,'storage':str(STORAGE),'project':PROJECT,'overlay':str(OVERLAY)}
class Update(BaseModel):
 model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
 state:dict|None=None
 site:dict|None=None
@app.get('/api/projects/{pid}/placements/{plid}/oven')
def get_oven(pid:str,plid:str,s:OvenService=S):return s.oven_data(pid,plid)
@app.put('/api/projects/{pid}/placements/{plid}/oven')
def put_oven(pid:str,plid:str,body:Update,s:OvenService=S):return s.set_oven(pid,plid,body.state,body.site)
@app.get('/api/projects/{pid}/placements/{plid}/alignment')
def alignment(pid:str,plid:str,s:OvenService=S):return s.alignment(pid,plid)
@app.get('/api/projects/{pid}/placements/{plid}/dishwasher')
def dishwasher(pid:str,plid:str,s:OvenService=S):return s.dishwasher_data(pid,plid)
class Recommend(BaseModel):
 model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
 sku:str
 scope:str
 wall_id:str|None=None
 elevation_mm:float=850
 profile_id:str|None=None
class ApplyProposal(BaseModel):
 model_config=ConfigDict(extra='forbid')
 proposal_id:str
class AskHownee(BaseModel):
 model_config=ConfigDict(extra='forbid')
 placement_id:str
 question:str
@app.get('/api/projects/{pid}/oven-planner')
def planner_options(pid:str,s:OvenService=S):return planner.options(s,pid)
@app.post('/api/projects/{pid}/oven-planner/recommendations')
def recommend_oven(pid:str,body:Recommend,s:OvenService=S):return planner.recommendations(s,pid,**body.model_dump())
@app.post('/api/projects/{pid}/oven-planner/apply')
def apply_oven(pid:str,body:ApplyProposal,s:OvenService=S):return planner.apply(s,pid,body.proposal_id)
@app.post('/api/projects/{pid}/hownee')
def ask_hownee(pid:str,body:AskHownee,s:OvenService=S):return planner.hownee(s,pid,body.placement_id,body.question)
class Overlay(StaticFiles):
 async def get_response(self,path,scope):
  p=(OVERLAY/path).resolve();root=OVERLAY
  if p.is_relative_to(root) and p.is_file():return await StaticFiles(directory=root).get_response(path,scope)
  return await super().get_response(path,scope)
app.mount('/',Overlay(directory=BASE/'dist',html=True),name='oven-development-editor')
if __name__=='__main__':
 import uvicorn
 oven_service();uvicorn.run(app,host='127.0.0.1',port=int(os.environ.get('HOUSETWIN_OVEN_PORT','4192')))
