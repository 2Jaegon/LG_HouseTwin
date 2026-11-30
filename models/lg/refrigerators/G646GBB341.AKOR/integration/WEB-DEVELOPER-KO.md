# 웹 개발자 전달 메모

대상: G646GBB341.AKOR / 현재 HouseTwin 카탈로그 키: `G646GBB341`.
라이브 사이트는 수정하거나 배포하지 않았습니다.

## 교체할 파일과 연결 위치

1. `web/G646GBB341-interactive.glb`와 `metadata/parts-motion.json`,
   `integration/g646-controller.mjs`, `integration/g646-kinematics.mjs`를
   서비스의 정적 자산 경로에 복사합니다. 두 모듈은 같은 폴더에 둡니다.
2. `housetwin-index-entry.json`은 제품 한 항목의 수정안입니다. 전체 index.json을
   덮어쓰지 말고 G646GBB341의 기존 b36 파일 연결만 바꿉니다.
3. 현재 서비스의 `loadVariant`는 GLB의 scene을 복제해 반환하고 제품 애니메이션
   클립은 넘기지 않습니다. 파일 교체만으로 문 버튼이 생기지 않습니다.
4. `tmpl.clone(true)` 후 기존 `m.traverse(...)` 재질·그림자 처리가 끝난 곳과
   `g.add(m)` 사이에서 모델마다 `createG646Controller(m, spec)`를 한 번 연결합니다.
   임시 드래그 preview에는 연결하지 않습니다. 루트 공간이나
   방 전체에 연결하지 않습니다. placement_id별로 컨트롤러를 보관합니다.
5. 렌더 루프에서 `controller.update(deltaSeconds)`를 호출하고, 배치를 교체하거나
   지울 때 해당 컨트롤러의 `dispose()`를 호출합니다. 구체적 예제는 README.md.

현재 서비스 연결 위치의 예시입니다. `fridgeSpec`을 미리 읽고 모듈을 import한 뒤
기존 mesh 순회가 끝난 곳에 아래 코드를 넣습니다.

```js
if (!preview && modelKey(p) === 'G646GBB341') {
  fridgeControllers.get(p.placement_id)?.dispose();
  fridgeControllers.set(p.placement_id, createG646Controller(m, fridgeSpec));
}
g.add(m);
// 기존 requestAnimationFrame(loop)의 dt는 초 단위:
for (const controller of fridgeControllers.values()) controller.update(dt);
```

## 문·서랍·회전

- `setDoor('door_upper_left', 55, {animate:true})`: 절대 **도 단위**.
  왼쪽/오른쪽 부호는 모듈 안에 있습니다. 추가 음수나 `rotation +=`를 쓰지 않습니다.
  문은 회전과 안쪽 이동을 함께 합니다. 회전값만 복사하면 설치 경로가 깨집니다.
- 문 ID: `door_upper_left`, `door_upper_right`, `door_lower_left`, `door_lower_right`.
  개별 문·전체 열기·닫기·초기화를 지원합니다.
- `setDrawer(id, .5)`: 인출 비율 0..1. 해당 문이 열린 뒤 실행합니다.
  문을 닫으면 해당 서랍을 먼저 넣습니다. 실제 인출 mm는 추정값입니다.
- 공간에서 제품 전체를 돌릴 때는 기존 placement group의 yaw를 사용합니다.
  컨트롤러는 그 배치 좌표·회전·배율을 바꾸지 않습니다.
- GLB는 m / Y-up / +Z 전면 / 바닥 중앙 / scale 1입니다. 0.001 변환을
  다시 하지 않습니다. 닫힘 기준 등록 크기는 0.914 × 1.860 × 0.709m입니다.
  열린 문의 외곽 크기로 제품을 다시 맞추거나 가운데 정렬하지 않습니다.

## 재질과 상태

원래 PBR 재질·노드 이름·부모 계층을 유지합니다. 모든 mesh를 하나로 합치거나
일괄 색상으로 교체하면 내부와 개별 문 제어가 깨집니다. 투명/굴절 부품에는
조명 환경이 필요합니다. 모듈은 복제 모델 간 투명 재질과 조명 상태를 분리합니다.
노크온은 실제 내부 조명을 켜고 10초 뒤 끕니다. 기존 애니메이션 Mixer와 이 모듈로
동일 문을 동시에 구동하지 않습니다.

상부 냉장문은 공식 제품 규격의 0..110°를 적용했습니다. 하부 냉동문은 임시
0..110° 소프트웨어 제한이며 공식 최대각이 확인된 값이 아닙니다. 복합 경첩의
이동 경로는 G646 설치 도면의 110° 자세, 측면 135mm, 문 뒤쪽 선 기준 전방
442mm, 문 두께 66mm에 맞춘 가상 2축 재현입니다. 내부 축 간격·중간 각도별
이동량은 LG 공장 도면으로 확인된 값이 아닙니다. 상면도만으로 하부 냉동문의
독립 최대각이나 실제 경첩 구조를 확정하지 않았습니다.
이 미확인 사항은 서비스에서 공식 설치 검증값으로
표시하지 않습니다. 닫힘은 모든 문 0°입니다.

G646 Fit & Max 전용 설치 가이드와 일반·기존 빌트인 제품을 구분했습니다.
가이드의 M625 빌트인 108°/측면22mm 사례를 G646에 적용하지 않습니다.
G646의 상부110°/측면4mm 역시 모든 일반 냉장고에 공통인 값은 아닙니다.
[LG 설치 가이드](https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide)와
[LG 2축 설명](https://www.lge.co.kr/story/buying-guide/choicecrossroad-fit-and-max-refrigerator)을
확인했고 근거와 적용 범위는 `references/installation/motion-research.json`에 있습니다.

실제 GLB로 Three.js r160/r180의 로딩, 회전 배치, 복제 2대의 독립 동작,
문 4개·서랍 10개·반복 입력 제한·재질 분리·dispose를 검사했습니다.
`qa/host-r160-compatibility.json`, `controller-regression.json`,
`viewer-door-regression.json`에서 검사 대상 파일의 SHA256을 확인할 수 있습니다.

최종 파일은 실제 **r160 브라우저 화면**에서도 검수했습니다. 네 문 개별55°,
전체 열기·닫기, 반복110° 제한, 제품 yaw90/180/270 유지, 화면 드래그 회전,
정적 GLB 전환, 서랍 자동 복귀·노크온·초기화를 확인했습니다.
`qa/viewer-review.json`과 `viewer-r160-observations.json`, 화면 JPG 3장에
실제 파일 해시와 결과가 있습니다. 화면의 경고·오류는 관찰되지 않았습니다.

내부 디자인은 사용자가 현재 수준을 수용하여 추가 세부 형상 작업을 종료했습니다.
닫힘90.625/열림91.25는 이전 공식 사진 대조 체크리스트 점수로 유지하며,
실물 정확도 백분율이나 새 공인 검수 점수가 아닙니다.
웹 전달 작업은 준비되었고, 공식 하부 최대각과 내부 기구 수치 확인만 남습니다.

## 공식 자료 추가 재조회

2026-11-30에 정확한 G646GBB341 지원 페이지의 다운로드 목록을 다시 조회했습니다.
등록 설명서는 PDF(2026-06-17)와 온라인(2026-07-02) 두 항목이며, 현재 파일과
기존 파일이 같습니다. 냉동문 높이 조절 설명의 **3mm는 높이**이며 개방각이 아닙니다.
공용 스토퍼 안내도 모델별 차이가 있다고 명시하여 G646 최대각 근거로 사용하지
않았습니다. 2026년 11월 카탈로그의 G646 항목도 오토클로징을 상칸으로 한정합니다.
추가 검토에서도 냉동문 최대각·내부 축 간격·각도별 이동량의 확정 수치를 찾지 못해,
기존 GLB의 형상·애니메이션과 110° 임시 제한을 유지했습니다.
출처·문서 해시·제외한 근거는 `references/installation/followup-20261130.json`에,
추가 실제 파일 검사는 `qa/freezer-followup.json`에 연결되어 있습니다.
