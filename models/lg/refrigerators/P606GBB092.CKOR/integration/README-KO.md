# P606GBB092.CKOR 웹 개발자 전달 규약

기준 엔진은 Three.js **r160 (0.160.0)** 입니다. 실서비스 배포는 하지 않았습니다.
`web/P606GBB092-interactive.glb`, `metadata/parts-motion.json`,
`integration/p606-controller.mjs`를 함께 사용합니다.

단위는 m, Y-up, +Z가 정면이며 원점은 바닥 중심입니다. scale=1에서 외곽은
914×1,863×709mm, 후면 핸들을 제외한 깊이는698mm입니다. 미세 인쇄 돌출로
GLB 측정 깊이에0.14mm가 더 있으며 허용 검수 오차1mm 안입니다.
상부2문은 힌지, 중칸/하칸은 회전하지 않는 직선 서랍입니다.

```js
import {createP606Controller} from './p606-controller.mjs';
const spec = await fetch('./parts-motion.json').then(r => r.json());
const gltf = await loader.loadAsync('./P606GBB092-interactive.glb');
const instance = gltf.scene.clone(true);
scene.add(instance);
const control = createP606Controller(instance, spec);
control.setDoor('door_upper_left', 110, {animate: true});
control.setDrawer('drawer_freezer', 1, {animate: true});
// 프레임 루프에서 호출
control.update(clock.getDelta());
```

두 냉장문은0..110° 절대값 입력으로 제어합니다. 방향은 자동으로 좌우 대칭이며
360° 누적 회전하지 않습니다. 공식 최대110°와 설명서32쪽 개방폭1,155mm를
적용했습니다. 숨은 복합 경첩의 축과 이동 경로는 외곽치수에 맞춘 재현값입니다.
기구학 검증이나 현장 벽·가구 간섭 인증으로 사용하지 마세요.

각 서랍은0..1 비율이며 인출 제한은 모두 임시값입니다.

| 노드 | 임시 제한 / 조건 |
|---|---|
| `drawer_convertible` | 360mm, 독립 중칸 |
| `drawer_freezer` | 398mm, 독립 하칸 |
| `drawer_upper_left_produce`, `drawer_upper_left_fresh` | 240mm, 왼쪽 냉장문90° 이상 |
| `drawer_upper_right_produce`, `drawer_upper_right_fresh` | 240mm, 오른쪽 냉장문90° 이상 |
| `tray_freezer_upper` | 하칸의 자식, 본체 이동 중208mm 상대 보정, 추가170mm |
| `folding_shelf` | 뒤로195mm/위로8mm, 공식 방향·임시 이동량 |

`setTray(f)`는 하칸80% 이상에서만 허용합니다. 하칸을 닫으면 추가 트레이를
자동 수납합니다. 냉장문을90° 미만으로 닫으면 연관 내부 서랍을 수납합니다.
가드 각도·연동 비율·감속은 실측값이 아닙니다. `setFoldedShelf(f)`는 별도입니다.
왼쪽 문 접이 가스켓은 상부문 동작에 따라 자동으로 접힙니다.

`openAll()`은 공식 사진 대조 자세로 상부110°, 중칸55%(198mm), 하칸100%입니다.
모든 임시 제한까지 열려면 `openAll({toLimits:true})`를 사용하세요.
`closeAll({animate:true})`, `reset()`, `snapshot()`을 제공합니다.
`reset()`은 제품 루트의 위치·방향·스케일을 보존합니다. 제품 전체 회전은
`instance.rotation.y`에서 하고, 문 노드와 전체 제품 회전을 분리하세요.

GLB의10개 클립은 모두0초부터 시작합니다. BLEND 원본은 하칸/트레이 연동을
포함한11개 원본 action입니다. controller와 AnimationMixer를 같은 노드에 동시에
적용하지 마세요. 기본 통합은 controller이며, 클립에는 추가 트레이 조작이
포함되지 않으므로 전체 제약을 원하면 controller를 사용합니다.

인스턴스마다 `scene.clone(true)`와 새 controller를 생성합니다. controller는 재질을
인스턴스별 복제하므로 투명도 설정이 다른 냉장고로 전파되지 않습니다.
동일 루트 중복 바인딩은 거부합니다. `dispose()`는 controller 소유 재질만 해제하고
원래 재질을 복구합니다. 공유 geometry/원본 재질은 해제하지 않으므로 호스트의
참조 수에 따라 별도로 관리하세요. 재로드 시 이전 controller를 해제하세요.

바스켓·유리·외장에 개별 PBR 재질을 사용합니다. GLB에 외부 이미지/버퍼 의존성은
없습니다. 렌더는 조명·톤매핑에 따라 달라지므로 검수 뷰어 설정을 참고하세요.
P606에 없는 노크온·매직스페이스를 다른 모델에서 복사하지 않았습니다.

오프라인 검수: 패키지 루트에서 `python tools/modeling/serve_viewer.py --port 8767`
실행 후 `http://127.0.0.1:8767/tools/modeling/viewer/p606.html`을 여세요.
로컬 파일을 직접 더블클릭하면 ES module/CORS 제약으로 열리지 않을 수 있습니다.
공식값/임시값 구분은 `metadata/unconfirmed.json`, 실제 최종 검수 상태는
`qa/delivery-audit.json`을 확인하세요.
