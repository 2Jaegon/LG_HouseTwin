from pathlib import Path
import sys,json,math,tempfile,copy
R=Path(__file__).resolve().parents[2];D=R/'docs/ovens-installation';sys.path.insert(0,str(R.parent/'housetwin-redesign/tools'))
import local_bootstrap
sys.path.insert(0,str(R/'tools/ovens'))
from service import OvenService,CONTRACTS
from core.service import Invalid
from installation import evaluate
from space import select_site,reservation
import planner

def main():
 temp=Path(tempfile.mkdtemp(prefix='oven-space-',dir=R/'tmp'));s=OvenService(temp);serial=0;records=[]
 def room(objects=(),width=6):
  nonlocal serial
  serial+=1;pid='space-'+str(serial);corners=[[-width/2,-3],[width/2,-3],[width/2,3],[-width/2,3]];walls=[{'wall_id':'w'+str(i),'start':a,'end':corners[(i+1)%4],'thickness_m':.08,'scanned':{'length_m':math.dist(a,corners[(i+1)%4]),'height_m':2.6}}for i,a in enumerate(corners)]
  s.import_local_room(pid,{'units':'m','source':'synthetic_fixture','walls':walls,'objects':list(objects),'openings':[]},'설치 여유 합성 검수','synthetic_fixture');return pid
 def add(pid,sku='MLJ39HW',center=(0,0),yaw=math.pi/2,site=None):
  x=s.place_at(pid,sku,list(center),yaw,False)['placement'];return s.set_oven(pid,x['placement_id'],{'door_deg':0,'mode':'closed','elevation_mm':850},site or select_site(CONTRACTS[sku],None)),x['placement_id']
 def check(data,key):return next(c for c in data['result']['checks'] if c['id']==key)
 def ob(id,pos,size,yaw=0):return {'object_id':id,'category':'cabinet','position':pos,'bbox_m':dict(zip(['w','h','d'],size)),'yaw_rad':yaw}
 # Every SKU/profile has its own source and remains physically unverified.
 for sku,m in CONTRACTS.items():
  for gp in m['installation']['space_profiles']:
   data,id=add(room(),sku,site=select_site(m,gp['id']));assert data['result']['placement_space']['status']=='fit',(sku,gp['id'],data['result']['placement_space']);assert data['result']['verdict']=='unknown';assert check(data,'door.physical_sweep')['status']=='unknown'
  records.append({'sku':sku,'profiles':len(m['installation']['space_profiles']),'all_profile_default_reservations_clear':True,'real_installation_still_unknown':True})
 # Empty body envelope can still fail required rear air space.
 m=CONTRACTS['MLJ39HW'];w,h,d=[m['outer_mm'][k]['value']/1000 for k in ['w','h','d']]
 for mm,want in [(99,'no_fit'),(100,'fit')]:
  data,id=add(room(),center=(0,-2.96+d/2+mm/1000));assert check(data,'scene.closed_geometry')['status']=='fit';assert data['result']['placement_space']['status']==want
 # Left/right and overhead tests: only the clearance, not the product, is hit.
 for sign in [-1,1]:
  for mm,want in [(99,'no_fit'),(100,'fit')]:
   object=ob('side',[sign*(w/2+mm/1000+.05),.85+h/2,0],[.1,h,.3]);data,id=add(room([object]));assert check(data,'scene.closed_geometry')['status']=='fit';assert data['result']['placement_space']['status']==want,(sign,mm)
 for mm,want in [(199,'no_fit'),(200,'fit')]:
  object=ob('overhead',[0,.85+h+mm/1000+.05,0],[.3,.1,.3]);data,id=add(room([object]));assert check(data,'scene.closed_geometry')['status']=='fit';assert data['result']['placement_space']['status']==want
 # The same rear distance works for a rotated product and an aligned obstacle.
 a=math.radians(37)
 for mm,want in [(99,'no_fit'),(100,'fit')]:
  z=-d/2-mm/1000-.05;object=ob('rotated-rear',[z*math.cos(a),.85+h/2,z*math.sin(a)],[.3,h,.1],math.pi/2-a);data,id=add(room([object]),yaw=a);assert data['result']['placement_space']['status']==want
 # A new oven facing away must still respect an existing oven's rear clearance.
 pid=room();_,first=add(pid);data,id=add(pid,center=(0,-d-.05),yaw=-math.pi/2);assert check(data,'scene.closed_geometry')['status']=='fit';assert data['result']['placement_space']['status']=='no_fit';assert any(c['kind']=='existing_oven_reservation' for c in data['result']['placement_space']['conflicts'])
 # Upper/lower/SKS channels are not one universal rear margin.
 for sku,profile in [('MZO38EBT','guide:upper:oven'),('MZL94HBT','guide:lower:oven'),('MZ385EBTAD','guide:upper:+warmer'),('MZ3217BGS','guide:sks:oven_only')]:
  site=select_site(CONTRACTS[sku],profile);r=reservation(CONTRACTS[sku],site)
  for delta,want in [(-.001,'no_fit'),(0,'fit')]:
   center=(0,-2.96-r['box_mm'][0][2]/1000+delta);data,id=add(room(),sku,center,site=site);assert data['result']['placement_space']['status']==want,(sku,delta)
  assert r['manufacturer_per_side_mm']=={'left':None,'right':None}
 # A verified official lower cutout is a separate route, not a fake0 mm limit.
 site=select_site(CONTRACTS['MZL94HBT'],'guide:lower:oven');rec=lambda v:{'value':v,'source':'synthetic_fixture','datum':'lower cabinet guide feature'}
 site.update({'cabinet.rear_gap':rec(0),'cabinet.rear_cutout_width':rec(540),'cabinet.rear_cutout_depth':rec(20),'cabinet.rear_cutout_clear':rec(True)})
 r=reservation(CONTRACTS['MZL94HBT'],site);data,id=add(room(),'MZL94HBT',(0,-2.96-r['box_mm'][0][2]/1000),site=site);assert check(data,'cabinet.rear_gap')['status']=='conditional';assert data['result']['placement_space']['status']=='conditional';assert r['profile']['rear_channel_mm']==10
 # Moved measurements are retained but cannot certify the new position.
 pid=room();site=select_site(m,None);site['clearance.top']={'value':200,'source':'synthetic_fixture','datum':'product top to shelf'};data,id=add(pid,site=site);assert check(data,'clearance.top')['status']=='fit';s.move_placement(pid,id,[.1,0],math.pi/2,False);data=s.oven_data(pid,id);assert data['result']['site_measurements_stale'] and check(data,'clearance.top')['status']=='unknown';assert data['site']['clearance.top']['value']==200;data=s.set_oven(pid,id,None,data['site']);assert not data['result']['site_measurements_stale'] and check(data,'clearance.top')['status']=='fit'
 # A stale candidate is rejected when only its air space becomes obstructed.
 pid=room();item=planner.recommendations(s,pid,'MLJ39HW','wall','w0',850)['items'][0];a=item['yaw_rad'];cx,cz=item['center_xz'];gap=w+.099;other=[cx+math.sin(a)*gap,cz-math.cos(a)*gap];_,id=add(pid,center=other);count=len(s.get_project(pid)['scene_state']['placements'])
 try:planner.apply(s,pid,item['proposal_id'])
 except Invalid:pass
 else:raise AssertionError('stale air-space overlap accepted')
 assert len(s.get_project(pid)['scene_state']['placements'])==count
 pid=room(width=w+.279);assert not planner.recommendations(s,pid,'MLJ39HW','wall','w0',850)['items']
 # A scanned cabinet box is not the same as its measured, located cavity.
 cabinet=ob('host',[0,1,0],[.6,2,.6]);sku='MZO38EBT';site=select_site(CONTRACTS[sku],'guide:upper:oven');sample=lambda v:{'samples':[{'value':v,'source':'synthetic_fixture','datum':'located cabinet aperture'}],'coverage_complete':True}
 site.update({'cabinet.host_object_id':'host','cabinet.opening_at_placement':{'value':True,'source':'synthetic_fixture','datum':'selected product front and support plane'},'opening.width':sample(562),'opening.height':sample(452),'opening.depth':sample(550)})
 pid=room([cabinet]);data,id=add(pid,sku,(0,.0865),site=site);assert check(data,'scene.host_aperture')['status']=='fit';assert check(data,'scene.closed_geometry')['status']=='fit';assert data['result']['placement_space']['status']=='fit';assert data['result']['verdict']=='unknown'
 s.move_placement(pid,id,[0,.0765],math.pi/2,False);data=s.oven_data(pid,id);assert data['result']['placement_space']['status']=='unknown';data=s.set_oven(pid,id,None,data['site']);assert check(data,'scene.host_aperture')['status']=='no_fit'
 s.move_object(pid,'host',[.05,0],0);data=s.oven_data(pid,id);assert check(data,'scene.host_aperture')['status']=='unknown'
 report={'passed':True,'records':records,'profile_cases':sum(r['profiles'] for r in records),'boundary_cases':18,'empty_body_but_clearance_blocked_tested':True,'left_right_rear_top_tested':True,'rotation_and_height_tested':True,'official_cutout_alternative_tested':True,'moved_measurements_preserved_and_invalidated':True,'stale_airspace_only_apply_rejected':True,'narrow_wall_no_candidate':True,'located_cabinet_opening_and_face_flange_tested':True,'changed_host_cabinet_invalidates_opening':True,'storage':str(temp)}
 (D/'space-tests.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print('OVEN_SPACE_TESTS_PASSED',len(records),'PROFILES',report['profile_cases'])
if __name__=='__main__':main()
