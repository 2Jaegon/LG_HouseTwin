from pathlib import Path
import sys,json,math,tempfile
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R.parent/'housetwin-redesign/tools'))
import local_bootstrap
sys.path.insert(0,str(R/'tools/ovens'))
from service import OvenService,CONTRACTS
from core.service import Invalid
import planner

def main():
 temp=Path(tempfile.mkdtemp(prefix='oven-planner-',dir=R/'tmp'));s=OvenService(storage=temp);pid='planner-fixture';corners=[[-3,-3],[3,-3],[3,3],[-3,3]];walls=[{'wall_id':'w'+str(i),'start':a,'end':corners[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':6,'height_m':2.6}}for i,a in enumerate(corners)]
 s.import_local_room(pid,{'units':'m','source':'synthetic','walls':walls,'objects':[],'openings':[]},'합성 추천 검수','synthetic_fixture');records=[]
 assert len(planner.options(s,pid)['products'])==20
 for sku in CONTRACTS:
  for scope in ['whole_kitchen','wall']:
   for x in s.get_project(pid)['scene_state']['placements']:s.delete_placement(pid,x['placement_id'])
   rec=planner.recommendations(s,pid,sku,scope,'w2',850);assert rec['items'],(sku,scope)
   assert all(x['sku']==sku and x['result']['verdict']=='unknown' for x in rec['items'])
   if scope=='wall':assert all(x['wall_id']=='w2'for x in rec['items'])
   item=rec['items'][0];applied=planner.apply(s,pid,item['proposal_id']);pl=applied['placement'];assert pl['sku']==sku and pl['center_xz']==item['center_xz'] and pl['oven_state']['elevation_mm']==850
   assert applied['result_fingerprint']==item['result_fingerprint']
   chat=planner.hownee(s,pid,pl['placement_id'],'문과 트레이의 설치 조건을 알려줘');result=s.oven_data(pid,pl['placement_id'])['result'];assert chat['result']==result==s.alignment(pid,pl['placement_id'])['authoritative_result']==s.results(pid)['oven_results'][pl['placement_id']]
   assert chat['result_fingerprint']==planner.fingerprint(result) and result['verdict']=='unknown'
   assert result['checks'][-1]['id']=='door.physical_sweep' and result['checks'][-1]['required']=={'pivot':None,'max_angle':None}
   reopened=OvenService(storage=temp);assert reopened.oven_data(pid,pl['placement_id'])['result']==result
   try:planner.apply(s,pid,item['proposal_id'])
   except Invalid:pass
   else:raise AssertionError('stale occupied candidate was accepted')
   records.append({'sku':sku,'scope':scope,'sku_pose_state_persisted':True,'same_result_inspector_alignment_results_hownee':True,'stale_apply_rejected':True,'official_motion_unknown':True})
 # No-fit propagates through every consumer, including rule-based consultation.
 x=s.get_project(pid)['scene_state']['placements'][0];s.move_placement(pid,x['placement_id'],[10,10],0,False);bad=s.oven_data(pid,x['placement_id'])['result'];assert bad['verdict']=='no_fit';assert planner.hownee(s,pid,x['placement_id'],'현재 설치 판정')['result']==bad
 report={'passed':True,'synthetic_fixture':True,'scope_records':records,'exact_skus':20,'whole_kitchen_cases':20,'single_wall_cases':20,'closed_geometry_no_fit_propagates':True,'live_ui_report':'web-qa/planner-browser-results.json'};(R/'docs/ovens/planner-tests.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print('PLANNER_TESTS_PASSED',len(records))
if __name__=='__main__':main()
