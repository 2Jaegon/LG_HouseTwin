# A202W 웹 개발자 전달 규약

기준 로더·렌더러는 **Three.js r160 (0.160.0)** 입니다. 다음3개 파일을 연결합니다.

- `web/A202W-interactive.glb`
- `metadata/parts-motion.json`
- `integration/a202-controller.mjs`

저장소에서 가져올 때는 Git LFS 실제 데이터를 내려받으세요. 포인터 텍스트를
GLB로 웹서버에 복사하면 로드되지 않습니다. 전달 ZIP은 실제 바이너리를 포함합니다.

단위는 m, Y-up, +Z 정면, 원점은 바닥 중앙이며 scale=1입니다.
600×1,383×629mm 외곽을 적용했습니다. CAD 원본은 mm/Z-up/-Y 정면이며
BLEND에서0.001을 적용한 상태입니다. GLB를 웹에서 다시0.001로 줄이지 마세요.

```js
import {createA202Controller} from './a202-controller.mjs';
const spec = await fetch('./parts-motion.json').then(r => r.json());
const asset = await loader.loadAsync('./A202W-interactive.glb');
const instance = asset.scene.clone(true);
scene.add(instance);
const control = createA202Controller(instance, spec);
control.setDoor(125); // 초기 개별 조작 예시: 문을 먼저 즉시 엽니다.
// 문이 임시 허용각100° 이상 열린 뒤 개별 서랍을 인출합니다.
control.setDrawer('drawer_freezer_2', 1, {animate:true});
// 렌더 프레임마다 호출
control.update(clock.getDelta());
```

문부터 서랍까지 순서대로 애니메이션하려면
`control.openAll({pullDrawers:true,animate:true})`를 사용하세요.
`setDoor(...,{animate:true})` 직후 개별 `setDrawer()`를 호출하면 아직 문이
허용각에 도달하지 않아 가드가 거부할 수 있습니다. 개별 UI에서는
`snapshot().door_deg >= 100`을 확인한 후 서랍 버튼을 활성화하세요.

개별 제어는 문0..135° 절대값, 서랍0..1 비율입니다. 누적 각도 입력으로360°를
계속 더하지 않습니다. 문은 우측 고정 축 주위로 열립니다. 이 축과135°는
재현값이며 공식 최대각 또는 공장 복합 경첩 데이터로 표시하지 마세요.
Fit&Max의 이동 경로는 이 일반 냉동고에 복사하지 않았습니다.

| 노드 | 임시 인출 제한 |
|---|---|
| `drawer_ice` | 220mm, 상단 불투명 얼음 보관칸 |
| `drawer_freezer_1`~`drawer_freezer_5` | 각275mm, 위에서 아래 순서 |
| `drawer_freezer_6` | 245mm, 높이가 큰 최하단 서랍 |

서랍 인출을 위해 문100° 이상을 요구합니다. 모든 길이·허용각·래치 간격은 임시입니다.
즉시 닫기(`setDoor(0)`)는 관련 서랍을 즉시 수납합니다. 애니메이션 닫기는 서랍을
먼저 수납하며, 그동안 문이100° 아래로 내려가지 않도록 대기합니다.
이 속도·연동은 웹 재현 규칙이며 실제 제품의 감속·연동비를 검증한 값이 아닙니다.

`openAll()`은 사진 대조125°/모든 서랍 수납 자세입니다.
`openAll({pullDrawers:true,toLimits:true,animate:true})`는 문135°와7개 서랍의 임시
최대 인출을 순서대로 수행합니다. `closeAll({animate:true})`, `reset()`, `snapshot()`을
제공합니다. `reset()`은 제품 루트의 위치·회전·스케일을 보존합니다.
제품 전체 회전은 `instance.rotation.y`에서 하고 문 노드를 전체 제품 회전에 쓰지 마세요.

메시 병합·계층 평탄화·부품 이름 제거를 하면 제어 계약이 깨집니다.
문/서랍의 부모-자식과 노드 이름을 유지하세요. 같은 루트 중복 바인딩은 거부합니다.
인스턴스마다 새 `scene.clone(true)`와 controller를 생성합니다. 재질은 controller가
인스턴스별로 복제해 다른 냉동고로 상태가 전파되지 않게 합니다.
`dispose()`는 자체 복제 재질만 해제하고 원래 재질을 복원합니다. geometry/텍스처 등
공유 자산은 호스트의 참조 수에 따라 별도로 해제하세요.

원본8개 action과 실제 GLB8개 클립은0초부터 시작합니다. AnimationMixer 방식과
controller 방식 중 하나를 선택하고 동일 문·서랍에 동시에 적용하지 마세요.
클립은 독립 동작 예시이고, 인출 가드·닫힘 대기 제약은 controller가 담당합니다.
정비 시 우측 걸림부 해제와 시계방향 탈거는 공식 설명서의 별도 절차이며,
일상적인 직선 인출 애니메이션과 구별했습니다.

금속·플라스틱·투명 서랍·패킹을 별도 PBR 재질로 전달합니다. 표면에 스튜디오 반사를
붙이지 않았습니다. 호스트는 중립 환경광/환경맵과 적절한 조명을 제공하세요.
검수 뷰어는 r160 RoomEnvironment/PMREM을 사용합니다. 조명별 색 차이를 실측 오차로
해석하지 마세요. GLB에 외부 이미지/버퍼 의존성은 없습니다.

F3D/STEP는 대응하는 편집 가능한 닫힘 부품 구조이고, 애니메이션·리깅·미세한
라운딩·텍스트는 BLEND에 있습니다. BLEND의13개 텍스트 그래픽은 GLB에서 메시로
내보냈으며 CAD의 인쇄 형상으로 집계하지 않습니다. 제조사 CAD나 실측 색은 아닙니다.
BLEND 텍스트는 맑은 고딕을 사용합니다. 글꼴이 없는 편집 환경에서는 대체 글꼴을
지정하세요. GLB 텍스트는 메시이므로 웹 런타임의 외부 글꼴 의존성은 없습니다.

패키지 루트에서 `python tools/modeling/serve_viewer.py --port 8767`을 실행하고
`http://127.0.0.1:8767/tools/modeling/viewer/a202w.html`을 여세요.
`qa/delivery-audit.json`과 `qa/viewer-review.json`의 실제 브라우저 검수 완료 여부를
확인한 뒤 연결하세요. 파일 더블클릭은 ES module/CORS 제약이 있습니다.
실서비스 배포·다른 작업자에게 메시지 발송은 포함하지 않았습니다.

A202W는 공식 사진·규격·기능과 동일한 b77 원본을 확인한 공통 형상 색상 파생본입니다.
A202S f5011d6에서 보완한 형상을 이어받았고, 화이트 에나멜/본체 PBR을 별도로 적용했습니다.
형상 재사용과 원본 해시는 metadata/lineage.json에 기록했습니다. SDK 동작 계약은 공통입니다.
화이트 외장은 비금속 재질이며 색·광택은 공식 사진 추정값입니다.
