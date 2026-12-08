"""Bind the runtime motion guard without editing accepted mesh/CAD dimensions."""
from pathlib import Path
import json,hashlib,argparse
R=Path(__file__).resolve().parents[3];OLD=R/'docs/modeling/installation-20261204';D=R/'docs/modeling/motion-self-collision-20261208'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def main(final=False):
 registry=read(OLD/'registry.json');audit=read(D/'audit.json');assert audit['model_count']==47 and audit['guarded_affected_models']==0
 by={x['sku']:x for x in audit['models']};modules=['rig-adapter.mjs','self-collision.mjs','viewer.mjs','verify_self_collision.mjs','audit_self_collision.mjs'];hashes={f:sha(R/'tools/modeling/installation'/f) for f in modules}
 if final:
  live=read(OLD/'r160-live-review.json');assert live['revision']=='160' and len(live['review'])==47 and all(x.get('drawer_contact_guard')=='drawer-contact-20261208-v1' for x in live['review'])
  assert {x['sku'] for x in live['review']}=={x['sku'] for x in registry['models']}
 for row in registry['models']:
  m=R/row['model_path'];a=by[row['sku']];assert a['asset_sha256']==row['asset_sha256']
  safety=dict(sku=row['sku'],revision='drawer-contact-20261208-v1',asset_sha256=row['asset_sha256'],required_runtime='tools/modeling/installation/rig-adapter.mjs',guard_module='tools/modeling/installation/self-collision.mjs',unguarded_clip_playback_is_not_the_supported_drawer_interaction=True,default_open_doors_accepted_fractions=a['accepted_fractions'],dynamic_guard_required_at_other_angles=True,software_visual_margin_mm=.5,margin_is_not_manufacturer_clearance=True,official_drawer_travel_mm=None,raw_full_extension_surface_crossings=len(a['raw_full_extension_crossings']),guarded_surface_crossings=0,physical_installation='needs_verification',geometry_and_original_native_controllers_preserved=True,model_physical_kinematics='unverified; the runtime stop does not correct an undocumented real mechanism')
  p=m/'metadata/motion-safety.json';write(p,safety);write(m/'qa/motion-self-collision.json',a)
  mf=m/'metadata/delivery-manifest.json';v=read(mf);v['motion_safety']=dict(path='metadata/motion-safety.json',sha256=sha(p),required_runtime=safety['required_runtime'],source_scope='software self-contact guard; not manufacturer full extraction limit',QA='qa/motion-self-collision.json');write(mf,v)
 status='runtime_guard_complete_real_kinematics_unverified' if final else 'WIP runtime guard and Node audit complete; live r160 and ZIP pending'
 handoff=dict(date='2026-12-08',model_count=47,confirmed_product='G646MEE021.AKOR (650L metal)',official_product='https://www.lge.co.kr/product/refrigerators/g646mee021',raw_surface_crossing_models=audit['raw_affected_models'],guarded_surface_crossing_models=0,module_sha256=hashes,asset_geometry_preserved=True,original_native_controllers_preserved=True,GLB_clips_unmodified=True,actual_r160_models_passed=47 if final else None,actual_r160_review='docs/modeling/installation-20261204/r160-live-review.json' if final else None,scope='Linear drawer movement versus currently fixed rendered door surfaces. Door angle change first retracts all drawers. No claim about actual physical hinge motion, actual full drawer travel, door/body or all door/door combinations.',status=status,physical_installation='needs_verification',appearance_accuracy_rescored=False,production_deployed=False)
 write(D/'handoff.json',handoff)
 p=R/'docs/modeling/progress.json';v=read(p);v['motion_self_collision']=dict(status=status,model_count=47,raw_affected_models=audit['raw_affected_models'],guarded_affected_models=0,report='docs/modeling/motion-self-collision-20261208/handoff.json',physical_installation='needs_verification',production_deployed=False);write(p,v)
 note='# 문·서랍 자체 간섭 보완 — 2026-12-08\n\n'+status+'\n\nG646MEE021의 실제 모형에서 문-서랍 표면 교차를 재현했고47종 중20종에서 같은 유형을 검출했다. 공통 제어 경유 시 서랍의 선형 인출 전체 구간을 렌더된 삼각형으로 검사해 최초 접촉 전 제한한다. 문 각도를 바꾸기 전에 서랍부터 닫는다.\n\n이것은 제조사 실제 최대 인출량이나 실물 기구학을 확정한 수정이 아니다. 기본 도어/서랍 형상·추정 힌지에서 충분히 열리지 못하는 부분은 여전히 실물 도면·실측 검증 대상이다. 소프트웨어 제한을 원본 형상이 정확해졌다는 의미로 보고하지 않는다. 원본 GLB/BLEND/F3D와 원래 제어기는 보존했고 새 공통 제어를 우회한 원본 클립의 동시 최대 재생은 지원되는 상호작용이 아니다.\n\n다음 근거: 정확 SKU의 냉동문 실물 전체 경로/힌지 기준면, 문 프레임 내부 컷아웃과 서랍 외곽 폭·깊이·전 인출량 실측. 자료가 오면 해당 기구학/형상 원본을 고친 뒤 동일 자체 간섭 검사를 반복한다. 운영 HouseTwin 화면에는 웹 개발자가 새 공통 제어를 적용해야 한다. 운영 배포는 하지 않았다.\n'
 (D/'NEXT.md').write_text(note,'utf8')
 p=R/'docs/modeling/NEXT.md';old=p.read_text('utf-8-sig');marker='<!-- motion-self-collision-20261208 -->';end='<!-- previous-motion-next -->'
 if marker in old:old=old.split(end,1)[-1].lstrip()
 p.write_text(marker+'\n'+note+'\n'+end+'\n'+old,'utf8')
 print('MOTION_HANDOFF',len(by),'raw',audit['raw_affected_models'],'guarded',0,'final',final)
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--final',action='store_true');main(parser.parse_args().final)
