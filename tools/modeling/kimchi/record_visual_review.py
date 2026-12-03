"""Record the reviewed fixed criteria. No image similarity/physical precision claim."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/kimchi-20261203'
read=lambda p:json.loads(p.read_text('utf8'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
rows=[]
for c in read(D/'selection.json')['models']:
 m=R/'models/lg/kimchi-refrigerators'/c['sku'];f=read(m/'qa/frozen-criteria.json');render=read(m/'qa/render-review.json');mo=read(m/'metadata/parts-motion.json');reg=read(m/'qa/regression.json')
 assert len(f['criteria'])==32 and render['source_sha256']==mo['asset_sha256']==reg['asset_sha256']
 assert all(sha(m/x['path'])==x['sha256'] for x in render['images'])
 chest=any(n.startswith('lid_') for n in mo['nodes']);code=c['model'];small=False
 partial={'closed_2_2':'포켓·그립은 분리된 입체로 유지했으나 깊은 언더컷·미세 단면은 단순화했다.','closed_4_1':'정확 SKU의 공식 색상 계열을 적용했다. 조명·표면 반사 차이가 남으며 사진 색상계/실물 색차 교정은 하지 않았다.','open_4_4':'공식 사진의 인쇄67곳을 별도 표면 재질로 반영했다. 원본 픽셀보다 작은 글자를 임의 복원하지 않아 초근접 가독성·인쇄 원화/광학 반사까지 실물 검증하지 않았다.'}
 if small:partial['open_1_4']='주 김치통 수량과 배치는 별도 표시했다. 공식 별도 소형 김치통 구성은 이 전달본에서 생략하여 부분 충족이다.'
 elif chest:partial['open_1_2']='뚜껑별 내측 패널·패킹·탈취부는 분리했으나 사진의 얕은 다단 성형 홈은 단순화했다.'
 elif code.startswith(('Z386','Z330')):partial['open_1_3']='실제 속이 빈 서랍과 냉기 커버를 구성했으나 미세 격자·스냅·리브 단면은 사진보다 단순하다.'
 else:partial['open_4_3']='서랍 레일과 선반/성형 단면은 별도 입체이나 실제 체결부/굴곡의 미세 형상은 단순화했다.'
 partial['open_4_1' if chest else 'open_4_2']='금속·수지 또는 유리·투명 수지를 분리했다. 공식 사진과 반사/투명도/조명 대비 차이가 남아 부분 충족이다.'
 criteria=[]
 for criterion in f['criteria']:
  x=dict(criterion);key=x['id'];x['score']=.5 if key in partial else 1
  if key in partial:x['review_note']=partial[key]
  elif key=='closed_3_1':x['review_note']='공식 사진의 정확 SKU 조작부/내부 인쇄 영역을 원본 PNG로 내장했다. 불필요한 일반 표시는 대체했다. CAD의 인쇄는 Blender 재질로 별도 관리하며 원화 해상도/물리 크기는 미확인이다.'
  elif key in ['closed_1_1','closed_1_2','closed_1_3']:x['review_note']='공식 명목 외형과 실제 GLB 파일 경계를 같은 전체 외형 기준으로 비교했다. qa/regression.json; 실물 공차 판정 아님.'
  elif key.startswith('open_3'):x['review_note']='GLB 직렬화 클립, 실제 r16020종 배치 검수와 노드/복제/초기화 파일 검사를 확인했다. 공식 상부각과 임시 뚜껑/인출/축을 분리했다. 사진 자체의 촬영각을 측정값으로 등록하지 않았다.'
  else:x['review_note']='해당 정확 SKU 공식 사진과 최종 GLB 정면·측면·사선/열림 렌더를 대조하여 이 항목의 보이는 주요 구성·배치·재질 구분을 확인했다. 숨은 세부 치수는 추정이며 제조사 정밀도 점수에 포함하지 않는다.'
  x['reviewed_render_files']=[i['path'] for i in render['images'] if i['pose']==x['state']];criteria.append(x)
 scores={state:sum(x['weight']*x['score'] for x in criteria if x['state']==state) for state in ['closed','open']}
 assert all(sum(x['weight'] for x in criteria if x['state']==state)==100 for state in scores)
 result=dict(sku=c['sku'],asset_sha256=mo['asset_sha256'],fixed_criteria_source='qa/frozen-criteria.json',frozen_criteria_sha256=sha(m/'qa/frozen-criteria.json'),denominator_each=100,scores=scores,criteria=criteria,comparison_sheet=dict(path='qa/comparison.png',sha256=sha(m/'qa/comparison.png')),method='공식 사진 대조와 고정 항목 구현 충족도에 대한 제작 검수 점수. 영상 픽셀 일치율·실물 정확도·설치 적합률 아님. 전체 항목/배점 고정, 부분은0.5, 미평가/미충족0이며 분모를 줄이지 않음.',physical_accuracy_percent=None,physical_installation='needs_verification',photo_camera_calibrated=False,official_food_and_styled_props_excluded=True)
 write(m/'qa/visual-review.json',result);rows.append(dict(sku=c['sku'],scores=scores,limitations=list(partial.values())))
write(D/'visual-review-summary.json',dict(models=rows,models_visually_compared=20,closed_min=min(x['scores']['closed'] for x in rows),open_min=min(x['scores']['open'] for x in rows),physical_accuracy_percent=None))
print('REVIEW_SCORES',[(x['sku'],x['scores']) for x in rows])
