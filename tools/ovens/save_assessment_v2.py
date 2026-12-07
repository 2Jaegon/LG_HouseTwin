"""Enter reviewed decisions, NOT an automated image grader.

Run only after visually inspecting the current comparison sheets, both full-SKU
front/reference contacts, opened overviews and unique-family details.
"""
from research import *
assert '--reviewed-current-images' in sys.argv, 'Review current images before entering these decisions.'
decisions={
 'MLJ39HW':([38,23,14,10,9],[23,27,18,14,9]),
 'MLJ39KR':([38,23,14,10,9],[23,27,18,14,9]),
 'MLJ39PR':([38,23,14,10,9],[23,27,18,14,9]),
 'MLJ39ER':([38,23,14,10,9],[23,27,18,14,9]),
 'MLJ32EWSO':([38,23,14,10,9],[24,27,18,14,9]),
 'MLJ32PWSO':([38,23,14,10,9],[24,27,18,14,9]),
 'MLJ32HWS':([38,23,14,10,9],[24,27,18,14,9]),
 'MLJ32ERS':([38,23,14,10,9],[24,27,18,14,9]),
 'MLJ32HRS':([38,23,14,10,9],[24,27,18,14,9]),
 'MLJ32MRS':([38,23,14,10,9],[24,27,18,14,9]),
 'MLJ39EWO':([37,23,14,10,9],[23,27,18,14,9]),
 'MLJ39WW':([37,23,14,10,9],[23,27,18,14,9]),
 'MLJ39EW':([37,23,14,10,9],[23,27,18,14,9]),
 'ML39BW':([37,22,14,10,9],[23,27,18,13,9]),
 'MZO38EBT':([38,23,14,10,8],[23,28,18,13,9]),
 'MZ941CLCAT':([38,23,14,10,8],[23,27,18,13,9]),
 'MZ385EBTA':([37,23,14,10,8],[23,27,18,13,9]),
 'MZ385EBT1':([37,23,14,10,8],[23,27,18,13,9]),
 'MZL94HBT':([38,23,14,10,8],[23,28,18,13,9]),
 'MZ3217BGS':([38,24,14,10,8],[23,27,18,14,9])
}
improvements={
 'slim39':['전면 비율·다이얼 위치 및 반사 정리','비대칭 조리실·안쪽 메뉴·라벨 보완','곡면 프레스·접시 림·도어 씰·래치 추가'],
 'oven32':['상부 스테인리스·통풍 슬롯·정확 SKU 안내 라벨','고정 물통 베이스와 움직이는 문 분리','접시·지지부·중앙 안쪽 유리·검은 다이얼 보완'],
 'old39':['사진 표기와 다이얼 위치·색상 정합','곡면 조리실·유리 접시·림·팬 타공 보완','도어 안쪽 초크·유리·씰·래치 추가'],
 'black39':['검은 전면·조작부 위치와 재질 정리','정확 SKU 설명서 열린 도해 대조','조리실·원형 접시·도어 안쪽 보완'],
 'builtin941':['두 다이얼·푸시 버튼·손잡이 위치 정리','고정 상부/하부와 움직이는 문 경계 수정','설명서의 접시·도어 내부 구조 보완'],
 'builtin385':['모델별 조작부·검은 그립·문 경계 정리','고정 하부 테두리와 전면 사진 정합','설명서의 접시·프레스 조리실·도어 내부 보완'],
 'builtinMZO':['별도 버튼 배열·그립·고정 패널 경계 정리','상부 안쪽 스테인리스·측면 타공 보완','측면/상부 케이스 프레스·통풍구 추가'],
 'builtinMZL':['터치 조작부·다이얼·금속 그립 정합','상부 안쪽 스테인리스·측면 타공 보완','측면/상부 케이스 프레스·통풍구 추가'],
 'sks':['디스플레이를 포함한 전체 이동 도어 정리','사각 법랑 트레이·4단 지지부·물통 표현','광택 조리실·도어 유리·씰·래치 보완']
}
comparisons={v['sku']:v for v in json.loads((D/'comparison-index.json').read_text('utf8'))};reviews=[]
for sku in ORDER:
 m=json.loads((M/sku/'metadata/contract.json').read_text('utf8'));kind=m['visual_kind'];f=json.loads((M/sku/'qa/finalize.json').read_text('utf8'));closed,opened=decisions[sku]
 dc=['미세 모서리·케이스 이음과 받침 비율은 사진 기반 근사','그립/다이얼의 미세 단면·반사와 체결부 일부 차이']
 do=['프레스 모서리·지지부/롤러의 미세 단면은 단순화','도어 유리 적층·씰 표면과 작은 체결/표기 일부 차이']
 if sku in ['ML39BW','MZ941CLCAT','MZ385EBTA','MZ385EBT1']:do.append('전체 열린 사진 대신 정확 SKU 도해를 주근거로 사용해 표면 대조에 한계')
 if kind in ['builtinMZO','builtinMZL']:do.append('타공·프레스의 세부 깊이와 열린 금속 반사는 사진 기반 근사')
 if kind=='sks':do.append('광택 프레스 리브의 정확한 곡률·홈 단면은 근사')
 reviews.append({'sku':sku,'visually_reviewed':True,'closed_points':closed,'open_points':opened,'improvements':improvements[kind],'deductions_closed':dc,'deductions_open':do,'reviewed_comparison_sha256':comparisons[sku]['comparison_sha256'],'reviewed_native_source_sha256':f['native_source_sha256']})
dump(D/'visual-assessment-v2.json',{'reviewer':'Codex agent visual self-review; no external assessor or same physical unit validation','method':'Existing rubric weights retained. Inspected both 20-SKU official-front/revised contacts, closed/opened overviews, exact-SKU photo/manual comparisons and family-detail renders. Scores describe visible appearance at product-preview scale; dimensions and installation are separately tested. Five primary opened references are manual diagrams; source limitations remain explicit.','reviews':reviews})
print('ENTERED_VISUAL_REVIEW_NOTES',len(reviews))
