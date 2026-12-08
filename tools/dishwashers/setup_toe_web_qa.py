from research import *
sys.path.insert(0,str(WORK/'housetwin-redesign/tools'))
from dishwasher_service import DishwasherService
s=DishwasherService();s.seed_projects();room=s.get_room('local-kitchen-check').model_dump(mode='json')
s.import_local_room('local-dishwasher-toe-qa',room,'걸레받이 일반형·낮은형 검수 · 합성 주방','synthetic_dishwasher_toe_qa_20261204',s.get_project('local-kitchen-check').get('cabinet_opening'))
print('Dedicated local-dishwasher-toe-qa ready; original projects unchanged')

s.import_local_room('local-dishwasher-site-qa',room,'식기세척기 현장 조건 검수 · 합성 주방','synthetic_dishwasher_site_qa_20261204',s.get_project('local-kitchen-check').get('cabinet_opening'))
print('Dedicated local-dishwasher-site-qa ready')

s.import_local_room('local-dishwasher-qa',room,'식기세척기 21종 개폐 회귀 · 합성 주방','synthetic_dishwasher_motion_qa_20261204',s.get_project('local-kitchen-check').get('cabinet_opening'))
print('Dedicated local-dishwasher-qa ready')
