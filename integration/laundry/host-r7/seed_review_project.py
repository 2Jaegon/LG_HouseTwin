"""Create a NEW synthetic laundry QA project through Service. Never read or edit any existing project."""
from pathlib import Path
import argparse,json,math,os,sys

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--app-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--all-models',action='store_true')
 a=p.parse_args();repo=a.app_root.resolve();out=a.output.resolve()
 if out.exists():raise ValueError('Use a fresh private QA marker path; existing projects are never reseeded')
 sys.path[:0]=[str(repo/'services'/name) for name in ['core','recommender','blender-worker','api','mcp-server','sim']]
 os.chdir(repo)
 from core import config
 from core.service import Service
 from core.models import Room
 assert config.ROOT==repo
 s=Service()
 requested=['FX25GAR','FX25EAR','FG24EN','RD20ENER','RG20GN','W2421EEAMR']
 if a.all_models:requested=list(json.loads((repo/'data/catalog/laundry_r6.json').read_text(encoding='utf8'))['models'])
 original=s._rebuild
 s._rebuild=lambda pid,*args,**kwargs:{'project_id':pid,'scene_state':s.get_project(pid)['scene_state']}
 pid=s.create_project_from_usdz((repo/'data/samples/synthetic_room.usdz').read_bytes(),'laundry-r7-qa-synthetic.usdz',name='세탁 R7 독립 검수 · 실제 현장 아님')['project_id']
 width,height=(30,24) if a.all_models else (12,9);pts=[[0,0],[width,0],[width,height],[0,height]]
 room=Room.model_validate({'floor':pts,'walls':[{'wall_id':f'qa_wall_{i}','start':b,'end':e,'scanned':{'length_m':math.dist(b,e),'height_m':2.8}} for i,(b,e) in enumerate(zip(pts,pts[1:]+pts[:1]))]})
 s._save_room(pid,room)
 # Information-only RG20GN is explicitly an existing owned test appliance, never a purchase offer.
 s.put_home_profile(pid,{'owned':[{'category':'dryer','sku':'RG20GN'}]})
 items=[]
 for i,sku in enumerate(requested):
  cols=9 if a.all_models else 3;at=[2+(i%cols)*2.5,2+(i//cols)*2.5]
  result=s.place_at(pid,sku,at,math.pi/2,snap=False)
  items.append({'sku':sku,'placement_id':result['placement']['placement_id']})
 s._rebuild=original;original(pid)
 created=s.get_project(pid)
 marker={'project_id':pid,'customer_url':created['customer_url'],'items':items,'new_synthetic_project':True,'existing_projects_read_or_modified':False,'field_installation_approval':False}
 out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(marker,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 print('CREATED_NEW_SYNTHETIC_LAUNDRY_QA_PROJECT',pid,'models',len(items),'private_marker',out)
if __name__=='__main__':main()
