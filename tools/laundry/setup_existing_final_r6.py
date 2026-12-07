"""Read-only baseline for existing projects; separate fixture for unchanged other appliances."""
from pathlib import Path
import sys,json,math,hashlib
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tmp/housetwin-dev/tools'))
from laundry_service import LaundryService
def main():
 s=LaundryService();index=json.loads((ROOT/'tmp/housetwin-dev/dist/models/products/index.json').read_text(encoding='utf-8'))['models'];m=ROOT/'models/lg/laundry';reg=json.loads((m/'shared/asset-registry-r6.json').read_text(encoding='utf-8'));owned=set(reg['legacy_skus']+reg['release_approved']);chosen=[]
 for cats in [('fridge','refrigerator'),('dishwasher',)]:
  found=next((p for p in s.catalog.products if p.category in cats and p.sku in index),None)
  if found:chosen.append(found)
 assert any(p.category=='dishwasher' for p in chosen)
 corners=[[-3,-2.5],[3,-2.5],[3,2.5],[-3,2.5]];walls=[{'wall_id':f'other-qa-wall-{i}','start':a,'end':corners[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':math.dist(a,corners[(i+1)%4]),'height_m':2.8}} for i,a in enumerate(corners)];pid='local-laundry-other-appliances-qa';s.import_local_room(pid,{'units':'m','source':'synthetic_regression_only','walls':walls,'objects':[],'openings':[]},'기존 가전 읽기 검수용 별도 장면','synthetic_fixture')
 if not s.get_project(pid)['scene_state']['placements']:
  for p,z in zip(chosen,[-1,1]):s.place_at(pid,p.sku,[0,z],0,False)
 folder=ROOT/'docs/laundry/expansion-60/final/editor-existing';folder.mkdir(exist_ok=True);other={k:v for k,v in index.items() if k not in owned};(folder/'fixture.json').write_text(json.dumps({'project_id':pid,'appliances':[{'sku':p.sku,'category':p.category} for p in chosen],'unrelated_catalog_keys':len(other),'unrelated_index_sha256':hashlib.sha256(json.dumps(other,sort_keys=True).encode()).hexdigest(),'synthetic_only':True,'original_projects_not_modified':True},ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print('OTHER_APPLIANCES_ISOLATED_FIXTURE_READY',[(p.sku,p.category) for p in chosen])
if __name__=='__main__':main()
