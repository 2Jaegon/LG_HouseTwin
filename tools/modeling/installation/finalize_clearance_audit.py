from pathlib import Path
import json,argparse,hashlib
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/clearance-audit-20261208';OLD=R/'docs/modeling/installation-20261204';read=lambda p:json.loads(p.read_text('utf-8-sig'))
def write(p,v):
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def main(final=False):
 a=read(D/'audit.json');reg=read(OLD/'registry.json');tests=read(D/'regressions.json');motion=R/'docs/modeling/motion-self-collision-20261208/geometry-v4/handoff.json';motion=motion if motion.exists() else R/'docs/modeling/motion-self-collision-20261208/geometry-v3/handoff.json';motion_count=len(read(motion)['configured_full_extension_blocked_models']) if motion.exists() else 20;assert a['model_count']==47 and not a['missing_or_invalid_evidence'] and tests['passed']
 if final:
  q=read(OLD/'r160-live-review.json');assert q['engine_version']=='thermal-layout-20261208-v2' and len(q['review'])==47
  for c in reg['models']:
   row=next(x for x in q['review'] if x['sku']==c['sku']);assert row['contract_sha256']==c['contract_sha256'] and row['physical_installation']=='needs_verification'
 v=dict(revision='clearance-audit-20261208',model_count=47,profiles=75,registered_default_gap_counts=a['registered_default_gap_counts'],default_all_four_numeric_models=a['default_all_four_numeric_models'],remaining_top_unknown_skus=a['remaining_default_top_unknown_skus'],official_source_file_page_hash_checks_passed=True,general_manual_supplement_models=33,general_manual_supplement_source_pages=16,general_manual_and_dedicated_fit_profiles_separate=True,exact_pair_profiles_registered=0,front_full_sweeps='needs_verification',ventilation_routes='needs_verification',physical_installation_verified_models=0,fully_integrated_selected_models=0,node_boundary_and_unknown_checks=tests['checks'],actual_r160_runtime_checked_models=47 if final else None,audit_complete=True,all_installation_clearances_verified=False,production_deployed=False,csv='docs/modeling/clearance-audit-20261208/model-clearances.csv')
 write(D/'handoff.json',v)
 text='''# 47종 설치 이격 감사 — 2026-12-08

후면·좌우·상부의 **규칙 등록 범위**를 점검했다. 모든 실제 설치 조건의 확인이 끝난 것은 아니다. GLB 파일 자체에 빈 공간이 자동으로 포함되는 방식이 아니며, 모델별 `metadata/installation-layout.json`과 공통 배치 엔진을 함께 적용해야 한다.

| 기본 선택 프로필의 숫자 등록 | 보완 전 | 보완 후 |
|---|---:|---:|
| 후면 | 47/47 | 47/47 |
| 좌측 | 39/47 | 47/47 |
| 우측 | 39/47 | 47/47 |
| 상부 | 24/47 | 37/47 |

75개 설치 프로필의 숫자·출처 파일·페이지·해시를 대조했다. 누락/불일치 출처는 0건이다. 22개 지원 연결 PDF의 수치 문맥을 검색한 뒤, 일반 냉각 문제 해결 항목의 천장·좌우 100mm 지침이 있는 16개 페이지를 렌더해 확인하고 33종의 일반 설명서 프로필에 보완했다. 원문·검토표는 `supplement-review.json` 및 `references`다. 일반 100mm 지침과 밀착 배치 전용 가이드의 4mm·9mm 등은 **별도 적용 조건**이다. 더 작은 값을 자동 선택하거나 두 문맥을 합산하지 않는다. 일반 프로필과 전용 도면이 충돌하면 적용 연식·키트·기준면을 확인한다.

상부 숫자가 미확인인 10종은 다음과 같다. 없는 값을 0 또는 공통값으로 채우지 않는다.

```
'''+ '\n'.join(a['remaining_default_top_unknown_skus'])+'''
```

김치냉장고 뚜껑을 연 상태의 높이와 닫힌 제품 위쪽 방열 이격은 별도다. 앞쪽 문·서랍·김치통 인출·뚜껑 전체 경로, 환기구/연속 흡배기 통로, 정확 모델 조합의 사이 간격·연결 키트, 유지보수 인출 공간 및 현장 공차는 계속 확인 필요다. 공식 문서에 정적 개방 도해가 있어도 실제 전체 경로를 검증한 것으로 다루지 않는다.

현재 47종은 일반 25종 / 가구 밀착형 22종 / 가구도어 결합형 완전 빌트인으로 확인된 모델 0종이다. 완전 빌트인 전용 환기구·가구 패널 규칙을 다른 모델에 대입하지 않았다. 등록 프로필은 단독 배치용이다. SDK에 `installation_scenario: 'paired'` 등 지원되지 않는 상황을 보내면, 단독 수치로 자동 배치하지 않고 확인 필요를 반환한다. 페어 가이드의 일반적인 8mm 문구만으로 모든 조합을 통과시키지 않는다.

`model-clearances.csv`는 복사·비교용 기본 프로필 표다. 전체 조건·출처는 `audit.json`과 모델별 계약을 따른다. 수치가 있는 37종도 개폐·통풍·현장이 모두 승인됐다는 뜻이 아니다. 코드 경계값/미확인 검사는 `regressions.json`, 실제 r160 결과는 `../installation-20261204/r160-live-review.json`과 이번 수동 프로필 검수 기록을 따른다.

G646MEE021 예: 일반 설명서 프로필은 후면 25mm와 일반 냉각 지침의 좌우·상부 100mm를 구분해 등록했다. 전용 G646 단독 가이드는 후면 2mm·좌우 4mm·상부 9mm 및 키트·핸들·기준면 조건을 유지한다. 두 프로필을 섞지 않는다. 공개 운영 웹에는 배포하지 않았다.

실물 경로가 미확인인 20종의 최대 인출 문제는 `../motion-self-collision-20261208/geometry-v2/DEVELOPER-HANDOFF.md`에 별도로 남아 있다. 설치 이격 보완이 그 형상·힌지 문제를 해결한 것은 아니다.
'''
 text=text.replace('미확인인 20종','미확인인 '+str(motion_count)+'종').replace('geometry-v2/DEVELOPER-HANDOFF.md','geometry-v3/DEVELOPER-HANDOFF.md' if motion.exists() else 'geometry-v2/DEVELOPER-HANDOFF.md');text=text.replace('geometry-v3/DEVELOPER-HANDOFF.md', 'geometry-v4/DEVELOPER-HANDOFF.md' if 'geometry-v4' in str(motion) else 'geometry-v3/DEVELOPER-HANDOFF.md');text=text.replace('실물 경로가 미확인인 '+str(motion_count)+'종의 최대 인출 문제는', '설정된 시각화 인출 미통과 '+str(motion_count)+'종의 화면 검사와 47종의 미확인 실물 경로는');(D/'README-KO.md').write_text(text,'utf8')
 p=R/'docs/modeling/progress.json';progress=read(p);progress['installation_clearance_audit']=v;write(p,progress)
 note='# 설치 이격 감사 및 남은 확인 — 2026-12-08\n\n후면47/좌47/우47/상부37종의 기본 프로필 수치를 출처와 함께 등록했다. 상부 미확인10종 및 개폐·뚜껑·환기·정확 조합·서비스 인출·현장은 확인 필요다. 감사/CSV는 docs/modeling/clearance-audit-20261208. 일반 냉각 지침과 전용 밀착 설치가이드는 별도 프로필이다. 최대 인출20종 미통과는 geometry-v2에 남아 있으며 실물 재현 완료로 표시하지 않는다. 운영 배포 없음.\n'
 note=note.replace('최대 인출20종','최대 인출'+str(motion_count)+'종').replace('geometry-v2','geometry-v3' if motion.exists() else 'geometry-v2');note=note.replace('geometry-v3','geometry-v4' if 'geometry-v4' in str(motion) else 'geometry-v3');(D/'NEXT.md').write_text(note,'utf8');p=R/'docs/modeling/NEXT.md';old=p.read_text('utf-8-sig');tag='<!-- clearance-audit-20261208 -->';end='<!-- previous-clearance-next -->'
 if tag in old:old=old.split(end,1)[-1].lstrip()
 p.write_text(tag+'\n'+note+'\n'+end+'\n'+old,'utf8');print('CLEARANCE_AUDIT_FINAL',final,v['registered_default_gap_counts'],'all_installation_approved',False)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--final',action='store_true');main(p.parse_args().final)
