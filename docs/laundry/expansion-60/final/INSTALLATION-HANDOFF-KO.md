# 웹 개발자 인계 · 동일 판정과 설치 보류

자산과 카탈로그는 models/lg/laundry/shared/asset-registry-r6.json을 기준으로56 SKU만 추가한다. 원바디 내부의 세탁부/건조부 구성코드는 별도 판매SKU로 세지 않는다. MODEL-CATALOG.json의 SKU·형상·마감·내장텍스처·원본·평가·판매 근거 매핑을 사용한다. 런타임에 형상을 색상별 CAD로 복제하지 않는다.

설치 응답은 아래 세 경로의 동일한 result 객체다. 구매/하우니에서 별도 규칙을 다시 계산하거나 간략한 폭 합/높이 합을 통과 기준으로 만들지 않는다.

```text
GET /api/projects/{pid}/placements/{plid}/laundry
  -> result
GET /api/projects/{pid}/placements/{plid}/laundry/hownee
  -> 동일 result
GET /api/projects/{pid}/placements/{plid}/laundry/purchase
  -> 동일 result
```

result.compatibility는 조합·키트·블루투스, result.site는 현재공간, result.commerce는 세트/단품/키트 조달이다. site.groups의 공간 충족/추가 작업 필요/현재 조건 불가/확인 필요는 항목별로 유지한다. 각 checks에는 comparison(입력·공식기준·연산자·단위), measurement(실측기준점·point_ids), input_evidence(스캔/실측/현장확인 등), official_sources(URL·모델·설치방식·PDF쪽·기준면), prerequisites, work(허용/계획/완료 전 상태)가 있다. 숫자가 없으면 null을 유지한다. 공식값과 실제값을 같은 지점·단위로 확인한 항목만 통과시킨다.

공사 허용은 허용범위일 뿐 완료증거가 아니다. 현장확인·모델범위·실행가능성이 있는 계획만 조건부로 바꾸며 기존 위반 current_status를 보존한다. 제품 이동·회전·높이조정·배치모드/키트 변경 시 pose_signature가 달라져 급배수/설비/서비스 입력을 재평가한다. 공급/배수 핀만으로 실제 연결·수압·호스 경로·단면 높이·접지·공유회로·숨은배관을 통과시키지 않는다.

원바디는 mode=one_body, 멤버1, 별도키트 없음, state.door_angles.washer/dryer다. 단품은 standalone/parallel/stacked 및 state.door_deg다. 직렬은 washer 아래/dryer 위와 compatibility.json에 공식 확인된 정확조합만 사용한다. 키트 미선택이면 필요한 문서상키트를 표시하며, 다른키트 선택은 적용 확인 필요이지 물리적불가 추정이 아니다. 블루투스 미지원으로 물리호환을 뒤집지 않는다. 직렬완료높이/장착오프셋이 없으면 preview_only를 유지한다.

공식 단품 열린깊이1410/1380mm 등은 해당제품의 기준면에서 잰 값이다. 두 제품의 장착좌표와 문별 기준면을 적용하기 전 하나의 직렬 필요깊이로 대체하지 않는다. 열린깊이만으로 힌지경로·피벗·최대각을 확정하지 않는다. 미리보기 스윕은 중간각도까지 보이지만 physical_collision_eligible=false이며 현장판정은 확인 필요다.

하우니 설치 안내는 laundry-hownee.js의 결정적 질문형 도움말이다. 판정 객체의 이유·비교값·실측점·선행작업을 그대로 보여주며 새 통과 규칙을 만들지 않는다. 외부 주대화 UI는 이 개발본에 없으므로 그 화면의 별도 연결을 검수했다고 표현하지 않는다. 향후 주대화에 연결할 때 위 GET 응답 전체를 사용하고 현재 card/purchase/hownee 동일성 검사를 유지한다.

구매 링크는 commerce.py의 한국 당일 확인 가드를 통과한 정확SKU에만 노출한다. 정보전용·판매예정/알림·단종·품절·확인필요는 구매가능으로 변환하지 않는다. KG24E-20G는 한 구매상품과 세 구성품을 분리하고 세트가격을 한 번만 합산한다. RG20GN은 세트구성 표시만 허용하며 단품목록/단품구매버튼을 막는다. KX25GA20ENR은 구매버튼 허용을 항상 false로 유지한다. 포함키트와 단품키트재고는 다른 상태다. 신선하지 않은 판매정보는 가격·배송·CTA를 보류한다.

후속 시연 전 collect_current_sales_r6.py로 새 tmp 스냅샷을 만들고 refresh_commerce_r6.py --snapshot <스냅샷>으로 적용한다. 원래 스냅샷을 새 날짜로 재라벨하지 않는다. 코드를 적용해 서버에 새 데이터를 읽힌 뒤 browser_final_r6.cjs의 구매검사를 재실행한다. 실제 구매/운영배포/병합은 하지 않는다.

실제160코드·56SKU편집기·직렬16회귀·구매3경우·기존프로젝트/DW·별도냉장고뷰어 검수와 ZIP/LFS 검증은 각 영수증으로 분리했다. 호스 총허용길이·공식플러그수·바닥지지/숨은배관·전기회로·조립/반입/정비공간·정밀키트장착·실제문경로는 현장확인 전까지 보류한다.
