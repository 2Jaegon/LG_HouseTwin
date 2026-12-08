from pathlib import Path
import sys
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R.parent/'housetwin-redesign/tools'))
import local_bootstrap
sys.path.insert(0,str(R/'tools/ovens'))
from service import OvenService
s=OvenService(R/'tmp/oven-installation-editor-data');corners=[[-3,-3],[3,-3],[3,3],[-3,3]];walls=[{'wall_id':'w'+str(i),'start':a,'end':corners[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':6,'height_m':2.6}}for i,a in enumerate(corners)]
s.import_local_room('local-oven-cabinet-qa',{'units':'m','source':'synthetic_fixture','walls':walls,'objects':[{'object_id':'host','category':'cabinet','position':[0,1,0],'bbox_m':{'w':.6,'h':2,'d':.6},'yaw_rad':0}],'openings':[]},'장 개구 검수 · 합성 도면','synthetic_fixture')
print('INSTALLATION_CABINET_FIXTURE_READY')
