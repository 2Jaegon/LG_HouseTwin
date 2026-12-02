# M876GBB231.AKOR — r160 개발자 연결

단위 m, Y-up, +Z 전면, 바닥 중앙 기준점, scale1이다.
M876GBB231-interactive.glb와 metadata/parts-motion.json, selected-controller.mjs,
selected-installation.mjs, metadata/installation-policy.json, metadata/evidence-ledger.json을 함께 사용한다.
GLB 내부 SKU가 맞는지 제어기가 검사한다. 같은 루트에 제어기를 중복 연결하지 않는다.

```js
import {createFridgeController} from './selected-controller.mjs';
const rig = createFridgeController(gltf.scene, spec);
rig.openAll({animate:true}); // 본문을 연다. 외측 매직스페이스는 개별 제어한다.
rig.setDoor(Object.keys(spec.hinges)[0], 45);
rig.update(deltaSeconds); // 매 프레임
rig.closeAll({animate:true});
// 제품 제거 시 rig.dispose(); geometry/texture 수명은 호스트가 관리한다.
```

| 문 ID | 소프트웨어 범위 상한 | 근거 |
|---|---|---|
| door_upper_left | 135° | 공식 상부 냉장문 |
| door_lower_left | 110° | 시각화 임시·공식 미확인 |
| door_upper_right | 135° | 공식 상부 냉장문 |
| door_lower_right | 110° | 시각화 임시·공식 미확인 |
| door_magic_right | 110° | 시각화 임시·공식 미확인 |
| door_magic_left | 110° | 시각화 임시·공식 미확인 |

| 서랍 ID | 소프트웨어 이동량 | 근거 |
|---|---|---|
| drawer_freezer_left_1 | 280mm | 시각화 임시 |
| drawer_freezer_left_2 | 280mm | 시각화 임시 |
| drawer_freezer_left_3 | 280mm | 시각화 임시 |
| drawer_freezer_right_1 | 280mm | 시각화 임시 |
| drawer_freezer_right_2 | 280mm | 시각화 임시 |
| drawer_freezer_right_3 | 280mm | 시각화 임시 |
| drawer_veg_left | 265mm | 시각화 임시 |
| drawer_veg_right | 265mm | 시각화 임시 |

문은0..상한의 절대각, 서랍은0..1로 제어한다. setDrawer(id,fraction),
setShelf(fraction)(해당 접이 선반이 있는 모델만)를 사용한다.
90° 문 조건과 자동 수납은 시각화 조작 가드이며 실물 인출·탈착 조건이 아니다.
문 닫기 전에 해당 내부 서랍을 수납한다. 루트 회전/위치와 개별 문 회전을 구분한다.
메시·패킹·바스켓·그립의 부모 계층과 안정적인 ID를 유지한다.
매직스페이스가 있는 모델은 외측 도어를 본문 아래 별도 노드로 두었다. 본문과 외측의 상한·근거는 위 표에서 각각 읽는다.
AnimationMixer와 제어기를 같은 노드에 동시에 적용하지 않는다. 독립 클립을 직접 쓰면
1회 재생·범위 제한·서랍 수납·보존막 연동·임시 라벨을 호스트가 처리해야 한다.

selected-installation.mjs의 assessInstallation(spec,policy,input)은 닫힌 외곽 배치와
개폐 간섭을 분리한다. 문/서랍 간섭은 항상 needs_verification/확인 필요다.
임시 메시 충돌이나 누락 데이터·임의 검증 플래그로 설치 적합/불가를 확정하지 않는다.
공식 일반 이격과 조건별 근거는 metadata/installation-policy.json의 rules를 별도로 표시한다.
0mm나 확정값으로 대체하지 않는다. 운영 설치 서비스 연결은 호스트 개발자가 수행한다.

로컬 검수: 압축을 푼 루트에서 python tools/modeling/serve_viewer.py --port 8769
주소: http://127.0.0.1:8769/tools/modeling/viewer/selected.html?sku=M876GBB231.AKOR
개별 ZIP은 해당 모델만 선택되며 통합 ZIP은16개 신규 모델을 선택할 수 있다.
Three.js0.160.0과 LICENSE를 포함한다. file:// 대신 로컬 서버로 실행한다.
