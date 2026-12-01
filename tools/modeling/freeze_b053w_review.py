"""Freeze own W photos/criteria and verify common-geometry lineage before edits."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B053W14.AKOR';s=r/'models/lg/refrigerators/B053S14.AKOR'
def read(p):return json.loads(p.read_text('utf8'))
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
assert not (m/'qa/checklist.json').exists()
q=read(s/'qa/checklist.json')
for i in q['items']:
 i.update(fulfillment=None,evidence='Own modified W exported file not yet reviewed');i['source_photos']=[p.replace('B051S15','B051W15') for p in i['source_photos']]
 i['criterion']=i['criterion'].replace('Pure metallic silver face','Super-white enamel face').replace('Dark grey case/trim separated from silver','White case/trim with differentiated gloss from front')
for key in ['rubric_criteria_weights_photos_unchanged_from','method']:q.pop(key,None)
q.update(sku='B053W14.AKOR',frozen_before_revision='2026-12-01',scores={'closed':None,'open':None},hard_gates={k:False for k in q['hard_gates']},status='WIP exact W photo review and shared lineage frozen');dump(m/'qa/checklist.json',q)
q=read(m/'metadata/lineage.json');q.update(variant_derivation_pending_photo_review=False,variant_derivation_authorized_by_evidence=True,geometry_parent_sku='B053S14.AKOR',scope='Explicit verified common-geometry color variant, not newly rebuilt geometry or manufacturer CAD',equivalence_basis=['Exact W/S specs:443x501x450,43L,direct cooling,pocket handle,one plastic shelf','Own W gallery00-08 reviewed against S: same shell/hinge/pocket,open cooling/thermostat/shelf and two door storage regions; white exterior','Exact W support refreshed and links identical3 document IDs and shared type1 manual','Handoff explicitly assigns same4 color-batch03 original files; all four SHA256 values equal']);dump(m/'metadata/lineage.json',q)
q=read(m/'references/sources.json');q['reference_content_review_complete']=True
for x in q['gallery']:x['review_status']='visually_reviewed_2026-12-01'
dump(m/'references/sources.json',q)
dump(m/'qa/revision-scope.json',dict(shared_baseline_original_parts=12,shared_original_CAD_history=53,geometry_parent='B053S14.AKOR@ac52ed9',inherited_refined_solids=99,inherited_editable_texts=6,scope='Own white finish/CAD appearance, independent source/actual GLB/r160/reference review',software_cap_deg=160,photo_pose_deg=150,official_max_angle_deg=None))
(m/'references/REVIEW-KO.md').write_text('''# B053W14.AKOR 공식자료·공통 형상 적용

정확 W 제품/고객지원과 자체 갤러리00~08을 확인했다. 슈퍼화이트,43L,
443×501×450mm,직냉식,포켓 핸들,플라스틱 선반1개이다.
W/S 사진은 오른쪽 힌지·상단 손잡이·냉각/아이스 구역·오른쪽 온도 다이얼·
중앙 선반/물받이·상단 에그 포켓과 하단 병 바스켓 형상이 같다.
인수인계의4개 원본 해시도 동일하므로 ac52ed9에서 보완한 공통 형상을
명시적으로 이어받는다. 독립 신규 형상으로 표시하지 않는다.

고객지원이 연결한 MFL69140220 PDF Rev04/Rev06과 온라인 설명서는 S와 같다.
이전 단계에서 확인한9~13/15쪽과 온라인 선택 항목의 동일 바이트 자료를
W에도 적용했다. 유형1의 전체443/501/450,최신 D395/E405와 구판 E450의
차이를 유지한다. B051W15라는 공유 규격도 파일명의 표시 치수도 대조했다.
별도 냉동실 문/하부 인출 서랍/내부 LED/빌트인 복합 경첩을 추가하지 않는다.
공식 최대각은 확인되지 않았다.160도 제한·약150도 사진 자세와 숨은 축은
임시 재현값이며,제조사 최대각·공장 기구 데이터가 아니다.
화이트 RGB·광택·roughness는 공식 사진 추정이며 실측값이 아니다.
이전 S 점수를 복사해 승인하지 않고 W의 실제 GLB로 독립 검수한다.

https://www.lge.co.kr/product/refrigerators/b053w14
https://www.lge.co.kr/support/product-B053W14
https://gscs-manual.lge.com/CNZ/MFL69140220/ko-kr/main.html
''','utf8')
p=read(r/'docs/modeling/progress.json');p.update(updated='2026-12-01',active_model='B053W14.AKOR');p['models']['B053W14.AKOR']=dict(status='reference_review_verified_white_variant_WIP',complete=False,delivery_complete=False,active_work=True,closed_score=None,open_score=None,physical_accuracy_percent=None,dimensions_mm=[443,501,450],remaining=['Derive own editable white variant from verified common source','Independent W source/GLB/r160 and fixed32 review','Own package and consolidated7-model ZIP'],next_resume='Finish all visible WIP and packaging this request; actual browser bridge unavailable',lineage=(m/'metadata/lineage.json').relative_to(r).as_posix());dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('# Active B053W14.AKOR — exact W references and shared lineage frozen\n\nOwn9 images,4 original hashes and exact support links checked. Type1 common\ngeometry/interior/functions verified; derive refined99 solids/6 texts from\nB053S14 ac52ed9 and apply white appearance/PBR.32 W photo criteria frozen\nbefore edits.160 cap/150 photo pose remain temporary, not official maximum.\nFinish all WIP/source/GLB/reference checks,own and consolidated7-model packages\nthis request. Actual CUA bridge still service_info timeout; do not claim UI pass.\nNext untouched inventory candidate after W:B103S14.AKOR.\n','utf8');print('W32 criteria/verified common lineage frozen')
