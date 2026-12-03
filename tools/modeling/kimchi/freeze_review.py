"""Keep scoring denominator and source applicability fixed before final detail revision."""
from intake import *
from parts import build
groups={
 'closed':[(25,['공식 전체 폭','공식 전체 높이','공식 전체 깊이와 포함부','해당 모델 실루엣']), (30,['문/뚜껑·서랍 수와 분할','고유 손잡이·포켓','패널 두께·외곽프레임','하부 발과 측면/상부 마감']), (20,['조작부 위치','외피·도어·패킹 구분','모델에 없는 기능을 추가하지 않음','좌표·바닥 기준과 정면/측면']), (25,['해당 SKU 색상','공식 마감 계열','글라스/금속/수지 광택 대비','사진을 붙이지 않은 실제 입체 PBR'])],
 'open':[(40,['라이너·칸 배치','선반/뚜껑 안쪽 구조','서랍/냉기 커버 형상','공식 김치통 수량과 별도 표시']), (25,['문 안쪽/뚜껑 패널','도어 바스켓 또는 뚜껑 탈취부','연속 패킹','김치통 뚜껑·클립과 부품 관계']), (20,['공식 상부 최대각/임시 제한 구분','각 문·뚜껑·서랍의 독립 동작','부품 부모 관계와 초기화','사진 대응 자세와 회전']), (15,['내부 재질과 조명','유리/투명 수지 구분','레일·세부 성형','작은 인쇄/조작부/광학 세부'])]
}
for item in read(D/'selection.json')['models']:
 s=build(item['sku']);m=s.M;rows=[];sources=read(m/'references/sources.json')
 for state,gs in groups.items():
  for gi,(w,names) in enumerate(gs):
   for j,label in enumerate(names):rows.append(dict(id=f'{state}_{gi+1}_{j+1}',state=state,criterion=label,weight=w/4,score=None,source_photos=[x['path'] for x in sources['gallery']],official_spec='references/official-product.json'))
 p=m/'qa/frozen-criteria.json'
 if not p.exists():write(p,dict(sku=item['sku'],frozen_before_final_detail_revision=True,exterior_draft_already_exists=True,criteria=rows,denominator_each=100,scoring='充足1 / 部分0.5 / 未充足・未検討0',physical_accuracy_percent=None))
 write(m/'metadata/evidence-ledger.json',dict(sku=item['sku'],checked='2026-12-03',official_spec=dict(nominal_whd_mm=item['whd_mm'],product_type=item['product_type'],installation_type=item['installation_type'],upper_max_deg=next((n['official_max_deg'] for n in s.NODES.values() if n.get('official_max_deg') is not None),None),kimchi_container_count=s.CONTAINER_COUNT,source=item['official_url'],local_file='references/official-product.json'),measured=[],related_model_reference=[],visualization_estimate=dict(nodes=s.NODES,all_interior_part_dimensions=True,materials_RGB_roughness_transmission=True,hidden_hinge_linkage=True),limits=dict(physical_path_verified=False,installation_verdict='needs_verification',required_use_angle=None,drawer_removal_clearance=None,tolerance_mm=None),next_required_evidence=[item['sku']+'의 경첩/뚜껑 개폐 평면도 또는 실물 상면·측면 영상','본체 측면 기준 문/손잡이 최대 돌출과 서랍 실제 인출·분리 범위','설치 구성과 기준면이 연결된 장 실측치']))
 for row in sources['gallery']:row['review_status']='Exact official contact sheet visually reviewed for closed/open layout and SKU finish; styled food is not geometry evidence'
 sources.update(gallery_review_complete=True,reviewed_contact_sheet_local='tmp/kimchi-20261203/'+item['model']+'-official.jpg',full_manual_review_complete=False);write(m/'references/sources.json',sources)
print('FROZEN',20)
