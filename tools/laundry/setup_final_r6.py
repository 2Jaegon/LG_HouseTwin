"""Only dedicated synthetic final QA projects; no user project data is replaced."""
from pathlib import Path
import sys,json,math
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tmp/housetwin-dev/tools'))
from laundry_service import LaundryService
def main():
 s=LaundryService();reg=json.loads((ROOT/'models/lg/laundry/shared/asset-registry-r6.json').read_text(encoding='utf-8'));skus=reg['legacy_skus']+reg['release_approved'];corners=[[-3,-2.5],[3,-2.5],[3,2.5],[-3,2.5]];walls=[{'wall_id':f'final-wall-{i}','start':a,'end':corners[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':math.dist(a,corners[(i+1)%4]),'height_m':2.8}} for i,a in enumerate(corners)]
 for sku in ([] if '--purchase-only' in sys.argv else skus):
  pid='local-laundry-final-'+sku.lower();s.import_local_room(pid,{'units':'m','source':'synthetic_final_laundry_qa','walls':walls,'objects':[],'openings':[]},'최종 '+sku+' · 합성 검수 공간','synthetic_fixture')
  if not s.get_project(pid)['scene_state']['placements']:s.place_at(pid,sku,[0,0],0,False)
  print('FINAL_SYNTHETIC_PROJECT_READY',sku)
 pid='local-laundry-final-purchase';s.import_local_room(pid,{'units':'m','source':'synthetic_final_purchase_qa','walls':walls,'objects':[],'openings':[]},'공식 세트 구매·설치 판정 검수','synthetic_fixture')
 if not s.get_project(pid)['scene_state']['placements']:
  s.place_at(pid,'FX25GAR',[0,-1],0,False);s.place_at(pid,'RD20ENER',[0,1],0,False)
 print('FINAL_SYNTHETIC_PURCHASE_PROJECT_READY')
if __name__=='__main__':main()
