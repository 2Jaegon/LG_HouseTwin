"""Synthetic one-body editor fixture, separate from original projects."""
from pathlib import Path
import json,sys,math,os
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tmp/housetwin-dev/tools'))
from laundry_service import LaundryService
def main():
 s=LaundryService();corners=[[-3,-2.5],[3,-2.5],[3,2.5],[-3,2.5]];walls=[{'wall_id':f'tower-r6-wall-{i}','start':a,'end':corners[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':math.dist(a,corners[(i+1)%4]),'height_m':3.0}} for i,a in enumerate(corners)]
 for sku in json.loads(os.environ.get('LAUNDRY_QA_SKUS','["W2421EEAMR"]')):
  pid='local-laundry-r6-'+sku.lower();s.import_local_room(pid,{'units':'m','source':'synthetic_one_body_qa','walls':walls,'objects':[],'openings':[]},'R6 '+sku+' · 원바디 합성 검수 공간','synthetic_fixture');existing={p['sku'] for p in s.get_project(pid)['scene_state']['placements']}
  for code,pos in [(sku,[0,0]),('FX25GAR',[0,-1.8]),('RD20ENER',[0,1.8])]:
   if code not in existing:s.place_at(pid,code,pos,0,False)
  print(json.dumps({'project':pid,'skus':[p['sku'] for p in s.get_project(pid)['scene_state']['placements']]}))
if __name__=='__main__':main()
