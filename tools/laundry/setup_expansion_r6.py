"""Separate actual development editor, synthetic room and dedicated R6 scene."""
from pathlib import Path
import json,sys,math,os
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tmp/housetwin-dev/tools'))
from laundry_service import LaundryService

def main():
    s=LaundryService();s.seed_projects()
    corners=[[-3,-2.5],[3,-2.5],[3,2.5],[-3,2.5]]
    walls=[{'wall_id':f'r6-wall-{i}','start':a,'end':corners[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':math.dist(a,corners[(i+1)%4]),'height_m':2.8}} for i,a in enumerate(corners)]
    # Respect the existing editor's three-product cap; use a separate pair scene per SKU.
    partner=os.environ.get('LAUNDRY_QA_PARTNER','FX25GAR')
    for sku in json.loads(os.environ.get('LAUNDRY_QA_SKUS','["RD20KNTR","RD21ESER","RD20WSQR","RD20VNR"]')):
        pid='local-laundry-r6-'+sku.lower()
        s.import_local_room(pid,{'units':'m','source':'synthetic_r6_laundry_qa','walls':walls,'objects':[],'openings':[]},'R6 '+sku+' · 합성 검수 공간','synthetic_fixture')
        if not s.get_project(pid)['scene_state']['placements']:
            s.place_at(pid,partner,[-.8,0],math.pi/2,False)
            s.place_at(pid,sku,[.8,0],math.pi/2,False)
        print(json.dumps({'project':pid,'skus':[p['sku'] for p in s.get_project(pid)['scene_state']['placements']]}))

if __name__=='__main__':main()
