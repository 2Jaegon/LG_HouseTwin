"""Isolated real Service persistence/concurrency tests, never modifies user projects."""
from research import *
import concurrent.futures,tempfile,math
sys.path.insert(0,str(WORK/'housetwin-redesign/tools'))
from dishwasher_service import DishwasherService,hownee_installation_context
from core.service import Invalid

def main():
    folder=Path(tempfile.mkdtemp(prefix='dishwasher-state-',dir=ROOT/'tmp'));s=DishwasherService(storage=folder)
    points=[[-2,-2],[2,-2],[2,2],[-2,2]]
    room={'units':'m','source':'synthetic_qa','walls':[{'wall_id':f'w{i}','start':p,'end':points[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':4,'height_m':2.5}} for i,p in enumerate(points)],'objects':[],'openings':[]}
    opening={'width_mm':605,'height_mm':835,'depth_mm':600,'front_center_xz':[0,-.9],'yaw_rad':math.pi/2,'source':'synthetic_qa'}
    pid='isolated-dishwasher-state';s.import_local_room(pid,room,'합성 / synthetic persistence QA','synthetic_qa',opening)
    a=s.place_at(pid,'DUE4BGL1E',[-.5,0],math.pi/2,False)['placement']['placement_id'];b=s.place_at(pid,'DUE4BGL1E',[.5,0],math.pi/2,False)['placement']['placement_id']
    cases=[]
    for i in range(12):
        pose=[.25+i*.01,.2]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            one=pool.submit(s.set_dishwasher,pid,a,{'door_deg':90,'racks':{'lower':1,'upper':.5},'mode':'manual'})
            two=pool.submit(s.move_placement,pid,a,center_xz=pose,yaw_rad=37*math.pi/180,snap=False)
            one.result();two.result()
        p=s.get_project(pid);pa=s._find_placement(p,a);pb=s._find_placement(p,b)
        assert pa['center_xz']==pose and pa['dishwasher_state']['door_deg']==90
        assert pb.get('dishwasher_state',{}).get('door_deg',0)==0
        cases.append({'concurrent_iteration':i+1,'pose':pose,'door_deg':90,'second_door_deg':0,'passed':True})
    s.set_dishwasher(pid,a,{'door_deg':40,'racks':{'lower':1},'mode':'manual'});assert s.dishwasher_data(pid,a)['state']['racks']['lower']==0
    s.set_dishwasher(pid,a,site={'fixation':{'left':False}});assert s.dishwasher_result(pid,a)['verdict']=='no_fit';assert s.dishwasher_result(pid,b)['verdict']=='unknown'
    r=DishwasherService(storage=folder);assert r.dishwasher_data(pid,a)['state']['door_deg']==40
    common=r.dishwasher_result(pid,a);assert hownee_installation_context(r,pid,a)==common;assert r.results(pid)['dishwasher_results'][a]==common;assert r.alignment(pid,a)['authoritative_result']==common
    assert len(r.catalog.products)==21 and len(r.catalog.families())==14
    c=r.place_at(pid,'DUB61TBE',[0,-1],0,False)['placement']['placement_id']
    try:r.set_dishwasher(pid,c,{'door_deg':10,'mode':'auto','racks':{}})
    except Invalid:pass
    else:raise AssertionError('DUB61TBE auto dry must be rejected')
    report={'passed':True,'isolated_storage':str(folder),'concurrent_pairs':len(cases),'state_restored_after_service_reopen':True,'rack_interlock':True,'independent_site_results':True,'same_result_for_placement_cabinet_hownee_adapter':True,'live_hownee_chat_tested':False,'unsupported_auto_dry_rejected':True,'cases':cases}
    dump(ROOT/'docs/dishwashers/service-tests.json',report);print(json.dumps({k:v for k,v in report.items() if k!='cases'},ensure_ascii=False))

if __name__=='__main__':main()
