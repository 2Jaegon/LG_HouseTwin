# D646GBB041.CKOR 웹 개발자 전달

실제 GLB는 `web/D646GBB041-interactive.glb`이며 Three.js 0.160.0(r160)로 검수한다.
단위 m, Y-up, +Z 전면, 바닥 중앙, scale1. CAD는 mm/Z-up/-Y 전면,
BLEND는 m/Z-up/-Y 전면이다. 변환 배율을 중복 적용하지 않는다.

공식 외형914×1860×709mm는 후면 운반 손잡이를 포함한다. 손잡이 제외 깊이는698mm,
도어부 너비는911mm이다. 가이드700mm 공간에709mm 전체 외곽이 들어간다고 표시하지 않는다.
후면 손잡이 제거 등 해당 설치 프로필의 조건을 별도로 확인한다.

전면4개를 모두 회전시키지 않는다. 상부 회전 노드는 `door_upper_left`, `door_upper_right`,
하부 주요 슬라이딩 노드는 `drawer_middle`, `drawer_lower`이다.
`drawer_veg_left/right`, `drawer_fresh_left/right`, 하칸의 자식 `tray_lower`도 별도 제어한다.
매직스페이스·노크온·자동 제빙기·급수 기능은 해당 모델에 없으므로 추가하지 않는다.

`d646-controller.mjs`의 `createFridgeController(root,partsMotion)`를 사용한다.
`setDoor(id,deg,{animate:true})`, `setDrawer(id,0..1,{animate:true})`, `setShelf(0..1)`,
`openAll({animate:true})`, `closeAll({animate:true})`, `reset()`, `snapshot()`, `dispose()`를 제공한다.
매 프레임 `update(deltaSeconds)`를 호출한다. 제품 회전은 별도 루트rotation.y이고 문/서랍
제어기는 배치 루트를 바꾸지 않는다. 문은 절대각으로 제한하며 반복 입력으로360도 누적하지 않는다.

상부 냉장문0..110°와 도어 두께66mm는 해당 모델 공식 근거가 있다.
**축 위치·복합 경첩의 수치 경로는 시각화 추정**이다. 공식의 안쪽 이동 설명을 재현하는
곡선을 만들었지만 공장 기구로 검증하지 않았다. D646 도해135/442mm로 축을 역산하지 않았다.
중칸380mm/하칸390mm와 내부 서랍·트레이 이동량,90° 문 조건,보존막70°,
접이 선반210mm는 시각화 임시값이다. 가이드의400mm 표시를 실제 레일 길이로 등록하지 않는다.
접이 선반은 **1단 수평 인입**이며 T876의2단 접힘 동작을 복사하지 않는다.
상부 문이 닫힐 때 내부 서랍/선반을 수납하고 하칸이 닫힐 때 자식 트레이를 수납한다.
이 수납 연동과 속도는 인터랙션 편의용이며 실제 안전장치나 자동 닫힘 힘을 구현한 것이 아니다.

GLB에는11개 클립이 있다. 상부 클립은 회전과 이동을 모두 포함한다. 기본 자세는0초에서 닫힘이다.
권장 SDK와 AnimationMixer를 같은 노드에 동시에 적용하지 않는다.
부모/자식 및 노드명을 유지하고 메시를 일괄 병합·평탄화하지 않는다.
인스턴스마다 `scene.clone(true)`에 제어기를 연결한다. 제어기는 재질을 복제하며 dispose 시
자신이 만든 재질만 해제하고 원래 재질을 복구한다. geometry/texture는 호스트가 관리한다.

## 설치 근거 게이트

`d646-installation.mjs`의 `assessD646Installation({sku:'D646GBB041.CKOR',...})`를 연결한다.
단위mm. `cabinet_front_offset_mm`은 닫힌 문 전면 기준 음수=옆장이 뒤,0=같은 선,
양수=옆장이 앞이다. `measured_niche_whd_mm`은 전체709mm 외곽의 수용 여부만 확인한다.

`profile:'manual_general'`은 후면25mm와 상부15mm 적용 조건을 다루고,
`profile:'fit_max_single'`은 D646 가이드 개구919×1869×700mm,도어부 좌우4mm,
상부9mm,손잡이 제외698mm 기준 후면2mm를 각각 다룬다. 두 프로필을 중복 가산하지 않는다.
최소 간격 단독 설치의 FM-KIT1,후면 손잡이 제거,수평·기준선 확인을 별도로 표시한다.
공식 조건을 충족한 항목도 전체 현장 설치 승인으로 묶지 않는다.

제조사/실측으로 전체 궤적을 검증하기 전까지 `door_and_drawer_sweep.status`와 `overall.status`는
항상 **`needs_verification` / 확인 필요**이다. 모형이 옆판을 통과하거나 통과하지 않는다는 이유로
실제 적합/불가를 확정하지 않는다. 입력 누락도 적합으로 바꾸지 않는다.
이 모듈은 D646 부분 확인이며 공용 카탈로그나 현장 설치 엔진 전체를 대체하지 않는다.
운영 HouseTwin 연결·배포는 포함하지 않는다.

현재 로컬 검수: `http://127.0.0.1:8769/tools/modeling/viewer/d646.html`.
실행: 저장소 루트에서 `python tools/modeling/serve_viewer.py --port 8769`.
상면0/45/90/110°와 개별 문/서랍·회전,세 옆장 위치 및 적용 프로필을 확인한다.
근거는 `metadata/evidence-ledger.json`, 실제 실행·검수 기록은 `qa/`에 있다.
