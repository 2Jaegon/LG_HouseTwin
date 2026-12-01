"""Freeze W-specific photos/rubric and explicit verified color-variant scope."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202W.AKOR';s=r/'models/lg/refrigerators/A202S.AKOR'
def read(p):return json.loads(p.read_text('utf8'))
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not (m/'qa/checklist.json').exists()
q=read(s/'qa/checklist.json')
for i in q['items']:
 i['fulfillment']=None;i['evidence']='A202W actual modified file not reviewed yet'
 i['source_photos']=[x.replace('a202s','a202w') for x in i['source_photos']]
 i['criterion']=i['criterion'].replace('pure-silver','super-white').replace('grey case','white case').replace('Metallic silver appearance','White enamel appearance').replace('Silver outside','White outside')
q.update(sku='A202W.AKOR',frozen_before_revision='2026-12-01',scores={'closed':None,'open':None},status='WIP references frozen before variant material edits')
q['hard_gates']={k:False for k in q['hard_gates']}
for k in ['rubric_criteria_weights_photos_unchanged_from','method']:q.pop(k,None)
dump(m/'qa/checklist.json',q)
sources=read(m/'references/sources.json');sources['reference_content_review_complete']=True
for x in sources['gallery']:x['review_status']='visually_reviewed_2026-12-01'
sources['official_color_label']='슈퍼화이트';dump(m/'references/sources.json',sources)
lineage=read(m/'metadata/lineage.json');lineage.update(variant_derivation_pending_photo_review=False,variant_derivation_authorized_by_evidence=True,geometry_parent_commit='f5011d65eeb540bd8a2d9c2a87989e42837827d2',geometry_parent_sku='A202S.AKOR',geometry_parent_assets=[{'path':p.relative_to(r).as_posix(),'sha256':sha(p)} for p in sorted((s/'source/v2').glob('*')) if p.suffix in ['.blend','.f3d','.step']],equivalence_basis=['Both exact product specs:600x1383x629,200L,pocket handle,direct cooling,6 transparent drawers+1 ice tier','Exact A202W gallery01/02/03/05 vs A202S: identical visible shell/header/grip/drawer/liner layout; W exterior white','Both exact support pages link identical MFL69140222 Rev06 PDF and HTML manual','Handoff explicitly assigns identical four b77 geometry files; all four hashes equal'],scope='Explicit common-geometry color variant, not an independently rebuilt geometry or manufacturer CAD')
dump(m/'metadata/lineage.json',lineage)
(m/'references/REVIEW-KO.md').write_text('''# A202W.AKOR 공식자료 검토

2026-12-01 제품 페이지와 정확 모델 고객지원 링크를 다시 확인했다.
공식 색상은 슈퍼화이트.600×1,383×629mm,200L,포켓 손잡이,직냉식이며
투명 냉동서랍6단과 상부 얼음보관1단이다. 갤러리00~07을 모두 대조했다.
문은 오른쪽 힌지1개, 문 안쪽은 바스켓 없는 흰색5단 요철이다.
매직스페이스/노크온/자동제빙/내부 LED를 임의로 추가하지 않는다.

고객지원이 연결한 MFL69140222 Rev06 PDF/온라인 설명서는 A202S와 동일하다.
공용 설명서의 변형 가능성 주의를 유지하며 사진과 함께 적용한다.
PDF9 구조,11 제어창/서랍,12 정비용 해제·시계방향 탈거,15 규격을 대조했다.
일상 서랍 인출과 정비 탈거를 구분한다. D30/E599/F1160/G1025는 길이이며
공식 최대각/레일 이동량을 뜻하지 않는다. 최대각 수치는 확인되지 않았다.
일반 독립형 냉동고이며 빌트인/복합 경첩 경로를 가져오지 않는다.
설명서15의 벽 간격10cm와 일반 문제해결5cm는 문맥을 구분한다.

인수인계의 S/W는 네 원본 파일이 동일하다. 공식 사진·규격·기능 비교로
공통 형상 파생 근거를 확인했으므로 f5011d6의 보완된 A202S 형상을 명시적으로
이어서 화이트 외장 재질을 적용한다. A202W 원본 사본과 파생 계보를 보존한다.
물리 PBR 수치는 공개되지 않아 색/광택/투명도는 사진 추정값이다.
문135도,사진 자세125도,서랍275/245/얼음220mm,인출 허용100도는 임시값이다.
새 실제 GLB를 독립 검수하며 이전 점수를 복사해 승인하지 않는다.

제품: https://www.lge.co.kr/product/refrigerators/a202w
고객지원: https://www.lge.co.kr/support/product-A202W
매뉴얼: https://gscs-manual.lge.com/CNZ/MFL69140222/ko-kr/main.html
''','utf8')
p=read(r/'docs/modeling/progress.json');p.update(updated='2026-12-01',active_model='A202W.AKOR')
for x in p['models'].values():x['active_work']=False
p['models']['A202W.AKOR']=dict(status='reference_review_variant_equivalence_WIP',complete=False,delivery_complete=False,active_work=True,closed_score=None,open_score=None,physical_accuracy_percent=None,dimensions_mm=[600,1383,629],remaining=['Apply white PBR and CAD appearance to verified common editable geometry','Export four actual GLBs; independent W source/motion/visual checks','Actual r160 UI review and developer package'],next_resume='Continue all WIP through final verification in this request',lineage=(m/'metadata/lineage.json').relative_to(r).as_posix())
dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('''# Active A202W.AKOR — references and common-geometry lineage frozen

Own b77 originals and8 official W images saved. Official W spec/photos confirm
same visible geometry/interior/functions as S; same4 baseline hashes and manual.
Continue from f5011d6 refined common editable sources, applying white PBR/CAD
appearance; do not rebuild or claim independent geometry. Original inputs retained.
32 W-specific photo criteria frozen before edits. No score inherited from S.
Door135/photo125 and drawer275/245/220mm with100-degree guard remain provisional.
Finish own exports/source/motion/render/UI verification and package in this request.
CUA browser bridge service_info failed, but Windows skill helper now lists Edge;
try actual r160 in Edge at final review. Previous pending UI records remain intact.
No deployment. Next untouched inventory candidate after W: B053S14.AKOR.
''','utf8')
print('A202W32 criteria and equivalence frozen')
