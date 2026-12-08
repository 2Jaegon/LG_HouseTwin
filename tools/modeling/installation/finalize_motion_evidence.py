"""Keep failed extraction/unknown factory kinematics distinct from runtime QA."""
from pathlib import Path
import hashlib,json,argparse
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/motion-self-collision-20261208';V=D/'geometry-v2';OLD=R/'docs/modeling/installation-20261204'
read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def main(final=False):
 reg=read(OLD/'registry.json');report=read(V/'verification.json');assert report['model_count']==47
 modules=['viewer.mjs','rig-adapter.mjs','self-collision.mjs','motion-verification.mjs','verify_motion_evidence.mjs','review_motion_evidence.mjs']
 blocked=[x['sku'] for x in report['models'] if x['configured_full_extension']=='blocked_by_rendered_contact'];assert len(blocked)==report['blocked_full_extension_models']
 if final:
  live=read(V/'r160-live-review.json');assert live['revision']=='160' and len(live['review'])==47
  assert sum(x['motion_verification']['configured_full_extension']=='blocked_by_rendered_contact' for x in live['review'])==len(blocked)
  assert all(x['motion_verification']['verification_complete'] is False for x in live['review'])
 for c in reg['models']:
  m=R/c['model_path'];p=m/'metadata/motion-verification.json';v=read(p);assert v['asset_sha256']==c['asset_sha256']
  f=m/'metadata/delivery-manifest.json';q=read(f);q['motion_verification']={'path':'metadata/motion-verification.json','sha256':sha(p),'configured_full_extension':v['configured_full_extension'],'physical_kinematics':'needs_verification','verification_complete':False};write(f,q)
 q=read(D/'handoff.json');q.update(status='runtime_checked_full_extraction_NOT_verified',verification_complete=False,configured_full_extension_blocked_models=blocked,physical_kinematics_verified_models=0,actual_r160_runtime_checked_models=47 if final else None,verification_report='docs/modeling/motion-self-collision-20261208/geometry-v2/verification.json',geometry_correction_WIP=['Exact-model hinge path/inner door section and measured full drawer travel are absent; do not invent an axis or shrink drawers to force a pass.'],runtime_module_sha256={f:sha(R/'tools/modeling/installation'/f) for f in modules});q['actual_r160_models_passed_scope']='Runtime control/placement only; not full extraction or physical fidelity.';write(D/'handoff.json',q)
 v=dict(revision='motion-evidence-20261208-v2',verification_run_complete=final,verification_complete=False,runtime_checked_models=47 if final else None,configured_full_extension_blocked_models=blocked,physical_kinematics_verified_models=0,official_G646_upper_angle_deg=110,official_G646_family_drawing='G646_03.png',official_freezer_maximum_deg=None,official_full_drawer_travel_mm=None,original_angle_and_drawer_limits_preserved=True,original_source_and_GLB_geometry_preserved=True,production_deployed=False,
  next_required_evidence=['G646MEE021.AKOR freezer door opening plan or real top-view video over the entire motion, with fixed body datum and maximum protrusion','G646MEE021.AKOR freezer drawer outer width/depth, inner door cross-section and measured rail full travel','Equivalent exact-SKU evidence for the other blocked models; do not copy G646 hinge assumptions into freestanding or other families'])
 write(V/'handoff.json',v)
 progress=read(R/'docs/modeling/progress.json');progress['motion_geometry_verification']=v;progress['motion_self_collision']['status']='runtime_checked_full_extraction_NOT_verified';write(R/'docs/modeling/progress.json',progress)
 note='# 문·서랍 재현 검증 — 2026-12-08 v2\n\n제어/접촉 방지는 검수했고, 정상 최대 인출과 실물 힌지 재현은 **검증 완료가 아니다**. 47종 중 '+str(len(blocked))+'종은 설정된 최대 인출 요청을 현재 형상에서 수행하지 못한다. 나머지 모델의 해당 요청 도달도 실물 정확도 인증이 아니다.\n\n공식 G646 도해의 66mm·135mm·442mm는 해당 도면의 기준값이다. 모델 본체 전체 폭 914mm와 도면 본체 폭 911mm의 기준 차이 및 실제 힌지 경로는 확인 필요다. 이 숫자에 맞춰 축을 역산하거나 냉동문 최대각을 확정하지 않았다.\n\n필요 자료: G646MEE021.AKOR 냉동문 개폐 평면도 또는 고정 상면 실물 영상(중간 각도 포함), 본체 기준 최대 돌출량, 문 내부 단면·서랍 외곽 폭/깊이·레일 전 인출량 실측. 다른 미통과 SKU도 각 모델의 근거가 필요하다. 자료가 없으므로 형상을 줄이거나 새 축을 만들지 않았고, 기존 110도 냉동문 임시 제한을 유지했다. 운영 배포 없음.\n'
 (V/'NEXT.md').write_text(note,'utf8');(D/'NEXT.md').write_text(note,'utf8')
 p=R/'docs/modeling/NEXT.md';s=p.read_text('utf-8-sig');tag='<!-- motion-geometry-verification-v2 -->';end='<!-- previous-motion-geometry-next -->'
 if tag in s:s=s.split(end,1)[-1].lstrip()
 p.write_text(tag+'\n'+note+'\n'+end+'\n'+s,'utf8');print('EVIDENCE_HANDOFF',47,'blocked',len(blocked),'final_runtime_review',final,'factory_kinematics_verified',False)
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--final',action='store_true');main(parser.parse_args().final)
