# M876GBB582.AKOR — 웹 개발자 전달본

공식 사진 대조 고정32항목 검수는 닫힘91.25/100, 열림90.625/100입니다.
실물 정확도 백분율이 아닙니다. 상세 근거·남은 차이는 `qa/checklist.json`입니다.
기존 b125 원본을 수정한427개 공통 부품과20개 기존 외관 부품이 있습니다.
F3D/STEP는447개 편집 가능한 솔리드, BLEND는447메시와6개 편집 가능한
글자 그래픽, GLB는 글자까지 메시로 변환한453메시입니다.
F3D 주요 치수 수정·원복과 재열기, BLEND 재열기 및 실제 GLB를 검수했습니다.
작은 모서리 반경·내부 깊이·숨은 경첩 위치는 재현용 추정입니다.

`M876GBB582-interactive.glb`, `metadata/parts-motion.json`,
`m876-controller.mjs`를 함께 사용합니다. GLB 단위는m, Y-up, +Z전면,
바닥 중앙, 배율1입니다. 닫힘 등록 크기는0.914×1.860×0.918m입니다.

```js
import {createM876Controller} from './m876-controller.mjs';
const scene = gltf.scene.clone(true);
const controller = createM876Controller(scene, spec);
// 기존 배치 그룹은 배율1을 유지하고, 위치와 Y축 회전을 원하는 대로 설정합니다.
scene.rotation.y = Math.PI / 2;
controller.openMagic('right', {animate:true}); // 냉장문0, 바깥문100° 재현 자세
controller.setDoor('door_upper_right', 55);    // 외측 문은 부모를 따라 움직임
controller.setDoor('door_magic_right', 30);    // 부모 기준 상대 개방각
controller.update(deltaSeconds);             // 기존 렌더 루프에서 호출
controller.reset();                          // 배치 위치·제품 yaw 유지
controller.dispose();                       // 공유 geometry는 지우지 않음
```

본체 문 ID는`door_upper_left/right`, `door_lower_left/right`이고,
바깥문 ID는`door_magic_left/right`입니다. 바깥문은 해당 냉장문의 자식입니다.
문과 AnimationMixer를 동시에 구동하지 마세요. 별도 mullion_fold 클립은
왼쪽 냉장문과 함께 재생해야 합니다. 컨트롤러는 이를 자동으로 결합합니다.
한 인스턴스에 컨트롤러를 중복 연결하지 마세요. 새 인스턴스는 별도 clone과
컨트롤러를 만듭니다. 개별 조명도 옵션 `{light: pointLight}`로 넘길 수 있습니다.
컨트롤러의 문 각도는 부모 기준 절대값이며 누적 회전이 아닙니다.

냉장문 최대135°만 정확한 제품 스펙으로 확인했습니다.
냉동문135°와 바깥 매직문110°는 임시 소프트웨어 제한입니다.
공식 최대각이나 실물 간섭 검증값으로 표시하지 마세요.
`openAll()`은 공식 사진 대조 자세(냉장135/냉동110/매직0)를 만듭니다.
G646 Fit&Max의 안쪽 이동 경로를 이 프리스탠딩 제품에 적용하지 않았습니다.

서랍은9개이며 문을90° 이상 연 뒤`setDrawer(id, 0..1)`로 조작합니다.
문을 닫으면 연결 서랍을 먼저 넣습니다. 인출 길이와90° 기준은 재현용입니다.
노크온은`setKnockOn(true)`로 내부등을 켜고10초 후 끕니다.
호스트의 조명 환경과 투명 재질을 유지하세요.
GLB의 `KHR_materials_transmission`·IOR와 각 메시의 PBR 재질을 유지해야
바스켓/유리가 정상 표시됩니다. 모든 메시를 같은 색/불투명 재질로 치환하지
마세요. 컨트롤러가 복제한 투명 재질은 depthWrite를 꺼서 정렬을 보완합니다.
중립 조명/환경을 공급하고, r160보다 다른 버전에서는 같은 검수를 반복하세요.

실제 파일 검사: `node tools/modeling/viewer/verify-m876.mjs`.
로컬 r160 검수: `/tools/modeling/viewer/m876.html`.
검수는 문6개 개별 개폐, 두 매직문 단독/결합, 전체 닫기/초기화, 서랍9개,
제품 yaw0/90/180/270과 마우스 자유회전, 노크온 자동 소등, GLB4종 전환입니다.
실제 로딩 파일 SHA와 화면은 `qa/viewer-r160-final-observations.json` 및
`qa/viewer-r160-*.png`에 있습니다. 실제 서비스에는 배포하지 않았습니다.

`metadata/delivery-manifest.json`의 경로·SHA가 전달본 기준입니다.
`metadata/unconfirmed.json`의 임시 제한/추정값 표시를 서비스 UI에도 유지하세요.
CAD는 사진 단면을 공유하지만 작은 시각용 bevel·재질·글자·애니메이션은
Blender/GLB에 있습니다. 외형 매개변수 변경 시 내부 솔리드는 별도 검토해야 합니다.
