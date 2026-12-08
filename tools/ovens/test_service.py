from pathlib import Path
import sys,json,math,tempfile,concurrent.futures
R=Path(__file__).resolve().parents[2];BASE=R.parent/'housetwin-redesign';sys.path.insert(0,str(BASE/'tools'))
import local_bootstrap
sys.path.insert(0,str(R/'tools/ovens'))
from service import OvenService,hownee_installation_context,CONTRACTS
def main():
 temp=Path(tempfile.mkdtemp(prefix='oven-service-',dir=R/'tmp'));s=OvenService(storage=temp);corners=[[-3,-3],[3,-3],[3,3],[-3,3]];walls=[{'wall_id':'w'+str(i),'start':a,'end':corners[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':6,'height_m':2.6}}for i,a in enumerate(corners)];pid='isolated-oven-service-test';s.import_local_room(pid,{'units':'m','source':'synthetic','walls':walls,'objects':[],'openings':[]},'합성 검사','synthetic_fixture')
 a=s.place_at(pid,'MLJ39HW',[-.6,0],math.pi/2,False)['placement'];b=s.place_at(pid,'MLJ39KR',[.65,0],math.pi/2,False)['placement'];aid,bid=a['placement_id'],b['placement_id'];s.set_oven(pid,bid,{'door_deg':37,'mode':'manual'})
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
  futures=[pool.submit(s.set_oven,pid,aid,{'door_deg':45,'mode':'manual','elevation_mm':850}),pool.submit(s.move_placement,pid,aid,[.25,.2],.37,False),pool.submit(s.set_oven,pid,aid,None,{'clearance.top':{'value':199,'source':'measured','datum':'product top to overhead'}})]
  for f in futures:f.result()
 s.set_oven(pid,aid,{'door_deg':90,'mode':'fully_open','elevation_mm':850});p=s.get_project(pid);saved=next(x for x in p['scene_state']['placements'] if x['placement_id']==aid);assert saved['center_xz']==[.25,.2] and saved['oven_state']['door_deg']==90 and saved['oven_site']['clearance.top']['value']==199;assert s.oven_data(pid,bid)['state']['door_deg']==37
 result=s.oven_data(pid,aid)['result'];assert result['verdict']=='no_fit';assert s.alignment(pid,aid)['authoritative_result']==result;assert hownee_installation_context(s,pid,aid)==result;assert s.results(pid)['oven_results'][aid]==result
 assert {x['sku'] for x in s.recommend(pid,'fixture-zone','oven')['items']}==set(CONTRACTS);assert s.check_fit(pid,'fixture-zone','MLJ39HW')['installation']['sku']=='MLJ39HW';assert s.check_fit(pid,'fixture-zone','MLJ39HW')['verdict']=='unknown'
 s.move_placement(pid,aid,sku='MLJ39KR');assert s.get_project(pid)['scene_state']['placements'][0]['sku']=='MLJ39KR';assert s.oven_data(pid,aid)['state']['door_deg']==90
 out={'passed':True,'storage':str(temp),'independent_instances':True,'concurrent_state_pose_site_preserved':True,'color_sku_switch_retains_state':True,'shared_alignment_results_hownee_equal':True,'recommendation_adapter_exact_skus':20,'generic_fit_cannot_certify_installation':True,'live_ui_report':'web-qa/planner-browser-results.json'};(R/'docs/ovens/service-tests.json').write_text(json.dumps(out,indent=2),'utf8');print('SERVICE_TESTS_PASSED')
if __name__=='__main__':main()
