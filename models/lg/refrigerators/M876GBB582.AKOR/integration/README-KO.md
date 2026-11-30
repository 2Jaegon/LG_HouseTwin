# M876GBB582.AKOR — 개정 중인 개발 연결본

현재 WIP입니다. 닫힘·열림90점 검수를 아직 부여하지 않았습니다.
기존 b125 원본을 수정한272개 내부/도어 부품과20개 기존 외관 부품이 있습니다.
F3D/STEP는 닫힌 편집 형상, BLEND/GLB는 재질·개폐 계층을 포함합니다.
작은 모서리 반경·내부 깊이·숨은 경첩 위치는 재현용 추정입니다.

`M876GBB582-interactive.glb`, `metadata/parts-motion.json`,
`m876-controller.mjs`를 함께 사용합니다. GLB 단위는m, Y-up, +Z전면,
바닥 중앙, 배율1입니다. 닫힘 등록 크기는0.914×1.860×0.918m입니다.

```js
import {createM876Controller} from './m876-controller.mjs';
const scene = gltf.scene.clone(true);
const controller = createM876Controller(scene, spec);
controller.openMagic('right', {animate:true}); // 주문0, 바깥문100° 재현 자세
controller.setDoor('door_upper_right', 55);    // 외측 문은 부모를 따라 움직임
controller.setDoor('door_magic_right', 30);    // 부모 기준 상대 개방각
controller.update(deltaSeconds);             // 기존 렌더 루프에서 호출
controller.reset();                          // 배치 위치·제품 yaw 유지
controller.dispose();                       // 공유 geometry는 지우지 않음
```

주문 ID는`door_upper_left/right`, `door_lower_left/right`이고,
바깥문 ID는`door_magic_left/right`입니다. 바깥문은 해당 냉장 주문의 자식입니다.
문과 AnimationMixer를 동시에 구동하지 마세요. 별도 mullion_fold 클립은
왼쪽 냉장 주문과 함께 재생해야 합니다. 컨트롤러는 이를 자동으로 결합합니다.

냉장 주문 최대135°만 정확한 제품 스펙으로 확인했습니다.
냉동문135°와 바깥 매직문110°는 임시 소프트웨어 제한입니다.
공식 최대각이나 실물 간섭 검증값으로 표시하지 마세요.
`openAll()`은 공식 사진 대조 자세(냉장135/냉동110/매직0)를 만듭니다.
G646 Fit&Max의 안쪽 이동 경로를 이 프리스탠딩 제품에 적용하지 않았습니다.

서랍은9개이며 문을90° 이상 연 뒤`setDrawer(id, 0..1)`로 조작합니다.
문을 닫으면 연결 서랍을 먼저 넣습니다. 인출 길이와90° 기준은 재현용입니다.
노크온은`setKnockOn(true)`로 내부등을 켜고10초 후 끕니다.
호스트의 조명 환경과 투명 재질을 유지하세요.

실제 파일 검사: `node tools/modeling/viewer/verify-m876.mjs`.
로컬 r160 검수: `/tools/modeling/viewer/m876.html`.
아직 실제 서비스에 배포하지 않았습니다.
