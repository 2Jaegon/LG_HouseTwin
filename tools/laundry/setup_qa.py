from pathlib import Path
import sys,json,math
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tmp/housetwin-dev/tools'))
from laundry_service import LaundryService
s=LaundryService();s.seed_projects()
corners=[[-3,-2.5],[3,-2.5],[3,2.5],[-3,2.5]]
walls=[{'wall_id':f'w{i}','start':a,'end':corners[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':math.dist(a,corners[(i+1)%4]),'height_m':2.8}} for i,a in enumerate(corners)]
s.import_local_room('local-laundry-qa',{'units':'m','source':'synthetic_laundry_qa','walls':walls,'objects':[],'openings':[]},'세탁·건조 검수 · 합성 공간','synthetic_fixture')
if not s.get_project('local-laundry-qa')['scene_state']['placements']:
    s.place_at('local-laundry-qa','FX25GAR',[-.8,0],math.pi/2,False);s.place_at('local-laundry-qa','RD20ENER',[.8,0],math.pi/2,False)
print(json.dumps({'pid':'local-laundry-qa','placements':s.get_project('local-laundry-qa')['scene_state']['placements']},ensure_ascii=False))
