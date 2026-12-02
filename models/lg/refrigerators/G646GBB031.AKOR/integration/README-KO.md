# G646GBB031.AKOR — Three.js r160 연결

`G646GBB031-interactive.glb`, `metadata/parts-motion.json`,
`g031-controller.mjs`, `g031-installation.mjs`, 값별 `evidence-ledger.json`을 함께 사용한다.
이 모듈은 정확한 SKU만 받는다. 다른 냉장고·공용 카탈로그에 일괄 적용하지 않는다.

단위 m, Y-up, +Z 전면, 바닥 중앙 원점, scale1이다. 루트 위치/회전으로 제품을 배치하고,
개별 문을 제어할 때 루트까지 회전시키거나 각도를 누적하지 않는다.

```js
import {createFridgeController} from './g031-controller.mjs';
const rig = createFridgeController(gltf.scene, spec);
rig.setDoor('door_upper_left', 110);  // 공식 상부 제한
rig.setDoor('door_lower_right', 55); // 하부0..110은 임시 범위
rig.openAll({animate:true});
// 매 프레임
rig.update(deltaSeconds);
// 냉장문을90도 이상 연 뒤 해당 내부 서랍을 조작한다(시각화 조작 조건).
rig.setDrawer('drawer_veg_left',1);
rig.setShelf(1);
rig.closeAll({animate:true});
// 제품 제거 시 rig.dispose(); geometry/texture 수명은 호스트가 관리한다.
```

문 노드는 `door_upper_left/right`, `door_lower_left/right`4개다.
서랍은 `drawer_veg_left/right`, `drawer_fresh_left/right`,
`drawer_freezer_left/right_1/2/3`10개이며0..1로 제어한다.
`mullion_fold`는 왼쪽 상부 문을 따르고, `fold_shelf`는1단 슬라이딩이다.
각 문 아래에 외판·프레임·라이너·바스켓·개별 그립을 유지한다.
내부 서랍은 본체 좌표에 두고 문이 닫힐 때 자동 수납한다.

0..110° 절대값 제한으로 반복 열기나 제품 회전 후에도360°로 누적되지 않는다.
각도·시간 입력은 유한 수만 받는다. 인스턴스별 재질을 복제해 투명도 변경을 격리한다.
한 루트에 제어기를 중복 연결하지 않는다. 최종 사용자는 AnimationMixer와 이 제어기를
같은 노드에 동시에 쓰지 않는다. GLB의16개 독립 클립을 직접 쓰려면 루프를1회로
제한하고 문과 보존막의 연동·서랍 수납·임시값 표시를 호스트가 처리해야 한다.
권장 경로는 위 제어기다. 실제 클립에는 회전과 축 이동이 모두 들어 있다.

closed/upper-open/lower-open/open 정적 파일은 사진 검토용 자세다.
lower-open/open의 냉동문110°는 공식 최대각 사진이라는 뜻이 아니다.
현재 뷰어는 파일을 바꿀 때 닫힌 기준 치수를 확인한 다음 요청한 자세를 적용한다.
투명 유리와 반투명 서랍은 중립 환경광/PBR 환경맵을 사용하고 transparent 재질의
depthWrite를 끈다. 색·광택·투명도는 사진 재현 추정이며 계측된 광학상수가 아니다.

설치 판정은 `assessG031Installation({sku:'G646GBB031.AKOR', ...})`로 별도 수행한다.
닫힌709mm 전체 외곽 수용 여부와 문/서랍 개폐 간섭을 분리한다.
옆장 전면이 뒤·동일선·앞인 위치를 분리하되 모두 근거 없는 개폐 간섭은
`door_and_drawer_sweep.status === 'needs_verification'`, 한국어 **확인 필요**다.
가짜 검증 플래그나 임시 애니메이션의 충돌 결과로 이를 통과/불가로 바꾸지 않는다.
일반 설명서와 Fit & Max 단독 설치의 간격·기준선·키트/손잡이 제거 조건은 별도 표시한다.
단독 가이드700mm에 일반 후면25mm를 중복 가산하거나 도해135/442mm로 축을 역산하지 않는다.
가이드 수치가 충족돼도 전체 설치 적합은 확인 필요다.

검수 실행: 압축을 푼 루트에서 `python tools/modeling/serve_viewer.py --port 8769`.
주소 `http://127.0.0.1:8769/tools/modeling/viewer/g031.html`.
Three.js0.160.0과 라이선스는 ZIP에 포함한다. file:// 대신 로컬 서버를 사용한다.
‘화면 동작 순서 검수’로32단계·같은 상면4각도·옆장3사례를 재실행할 수 있다.
운영 HouseTwin 소스/설치 화면은 이 저장소에 없어 로컬 전달용 화면까지만 검수했다.
운영 연결 시 근거 게이트와 임시 라벨을 함께 연결해야 한다. 운영 배포는 하지 않았다.
