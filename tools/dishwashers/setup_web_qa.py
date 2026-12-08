from research import *
sys.path.insert(0,str(WORK/'housetwin-redesign/tools'))
from dishwasher_service import DishwasherService

s=DishwasherService();s.seed_projects()
room=s.get_room('local-kitchen-check').model_dump(mode='json')
sample=s.get_project('local-kitchen-check')
s.import_local_room('local-dishwasher-qa',room,'식기세척기 21종 동작 검수 · 합성 주방','synthetic_dishwasher_qa',sample.get('cabinet_opening'))
print('local-dishwasher-qa ready; original projects unchanged')
