# T876MEE1H1 웹 개발자 전달 규약

Three.js r160(0.160.0) GLTFLoader로 web/T876MEE1H1-interactive.glb를 로드합니다.
integration/t876-controller.mjs의 createFridgeController(scene,partsMotion)를 사용하세요.
단위m/Y-up/+Z 정면/바닥 중앙/scale1. mm→m를 다시 적용하지 마세요.
CAD는mm/Z-up/-Y 정면,BLEND는m/Z-up/-Y 정면입니다.

5개 힌지 노드: door_upper_left/right, door_lower_left/right, door_magic_right.
우측 바스켓 캐리어는 전체문, 바깥 패널은 door_magic_right에 속합니다.
전체문 4개와 우측 매직스페이스를 독립 조작합니다. 왼쪽 외측문/노크온/자동 제빙기는 없습니다.
setDoor(id,degrees,{animate:true}), setDrawer(id,0..1), setShelf(0..1),
openAll({toLimits:false,animate:true}), openMagic('right',{animate:true}),
closeAll({animate:true}), reset(), snapshot(), dispose()를 제공합니다.
매 프레임 update(deltaSeconds)를 호출합니다. 전체 제품 회전은 루트rotation.y입니다.
제어기는 위치/루트 회전을 보존하며 문은 절대각도로 지정해360도 누적을 막습니다.

냉장문135도만 공식값입니다. 냉동문135도/외측문110도 제한,고정축,서랍265/280mm,
접이선반275mm 및 세부 피벗은 재현 추정입니다. 공식 공장 기구로 표시하지 마세요.
사진 자세는 상부135도/하부110도/별도 외측100도입니다.
서랍은 연결된 문을90도 이상 연 다음 인출합니다. 문을 닫으면 서랍과 접이선반이 수납됩니다.
정확 모델의1단 접이 선반에 맞춰 앞쪽 선반만 인입하고 뒤쪽은 고정합니다. 인입 거리는 시각화용 추정입니다.

원본 장면에서 clone(true) 후 각 인스턴스에 별도 제어기를 붙이세요. 제어기는 재질을
복제하고 dispose 시 자체 복제만 해제·원래 재질을 복원합니다. 공유geometry/texture는
호스트의 참조 수에 따라 관리합니다. 메시 이름·계층을 유지하고 병합/평탄화하지 마세요.
최신 inspection GLB 클립15개는0초부터 시작합니다. AnimationMixer와 제어기를 같은 노드에 동시에
적용하지 마세요. GLB 글자는 메시여서 외부 글꼴이 필요 없습니다. BLEND 글자는 편집 가능합니다.
GLB는 외부 이미지/버퍼 의존성이 없습니다. 투명 재질에는 환경맵과 적절한 조명을 제공합니다.
추가 CAD 상세는 전체 치수 변경에 자동 대응하는 공장 파라메트릭 모델이 아닙니다.

로컬 검수: 패키지 루트에서 python tools/modeling/serve_viewer.py --port 8769
http://127.0.0.1:8769/tools/modeling/viewer/t876.html
빌트인/FitMax 경로와 일반 힌지를 혼동하지 마세요. 현장 설치 승인/웹 배포는 포함하지 않습니다.

## 2026-12-02 공식값·설치 근거 게이트

`metadata/evidence-ledger.json`에 수치별 분류와 출처를 기록했습니다.
914×1787×918mm와 상부 냉장문 최대135°만 해당 모델의 확인된 외형/각도입니다.
135°가 확인되어도 고정축·중간 이동 경로·문 두께가 검증된 것은 아닙니다.
하부135°/외측110°·서랍/선반 거리·모든 피벗은 시각화 임시값입니다.
관련 T876MEE012의 MFL71401547 p20 G1293/H1667로 축을 역산하지 마세요.
공용 설명서의 열린 외곽을 해당 SKU의 실측 스윕으로 사용하지 마세요.

설치 화면 연결 시 `t876-installation.mjs`의 `assessT876Installation({sku: 'T876MEE1H1.CKOR', ...})`를
사용합니다. 단위mm. `cabinet_front_offset_mm`은 닫힌 냉장고 전면 기준이며
음수=옆장이 뒤,0=같은 선,양수=옆장이 앞으로 나옴입니다. 위치 분류만 수행합니다.
`measured_niche_whd_mm`은 닫힌 외곽 수용 여부만 확인하며 설치 승인이 아닙니다.
`measured_wall_gaps_mm`의 left/right/rear/ceiling, `overhead_cabinet_present`,
`measured_door_top_to_cabinet_mm`으로 근거가 있는 간격 항목을 각각 표시합니다.
벽·천장100mm와 상부 가구가 있을 때 문 위25mm를 개폐 간섭과 합치지 마세요.
센서 부재로25mm를 면제하지 않습니다. 다른 현장 조건은 별도 검증이 필요합니다.

해당 모델의 실측 경로가 승인되기 전까지 `door_sweep.status`는 항상
`needs_verification`(확인 필요)입니다. 모형의 충돌 유무나 임의의 `factoryVerified` 입력으로
이를 적합/불가로 바꾸지 않습니다. `overall`도 확인 필요입니다.
호스트가 임시 GLB/BVH/애니메이션으로 별도 적합 판정을 만들지 않도록 이 결과를 우선하세요.
이 모듈은 T876 전용 부분 검토이며 공용 설치 엔진 전체를 대체하지 않습니다.
G646의 제로 클리어런스·110°·4mm·단독 키트 규칙은 적용하지 않습니다.

로컬 뷰어에 동일한 상면 카메라0/45/90/135°와 세 옆장 위치 예시를 추가했습니다.
운영 HouseTwin 화면은 연결·배포하지 않았습니다. 로컬 검수 기록과 운영 검증을 혼동하지 마세요.
