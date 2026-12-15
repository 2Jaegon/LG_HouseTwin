# 배치하기 첫 자리와 벽 붙이기 개선 계획

> 실행: 이 스레드에서 직접 차례로 한다 (단계마다 테스트 → 머지 → 배포 → 실제 사이트 확인).

**목표:** 목록의 '배치하기'를 누르면 제품이 그 제품에 맞는 자리(주방 벽, 싱크대 줄, TV는 벽 등)에 바로 미리 보이고, 어디에 어떻게 놓일지 한 줄로 알려 준다. 벽에 걸거나 붙여야 하는 제품은 끌어도 벽에 붙어 다닌다.

**구조:** 서버에는 이미 좋은 자리 찾기(`auto_place` → `_auto_spot_in`, 영역·조리대·장 칸·벽걸이 높이까지)가 있다. 그런데 화면의 '배치하기'는 이것을 안 쓰고 화면 가운데 바닥(`viewer.previewOrigin`)에 방향 고정(yaw π/2)으로 미리 보기를 띄운다. 그래서 식기세척기·냉장고가 방 한가운데, 벽걸이 TV가 바닥 한가운데 떠 있고 "벽 설치면을 선택해 주세요"만 뜬다. 자리 찾기를 저장 없이 돌려 주는 API를 하나 더 두고, 미리 보기를 그 자리에서 시작한다.

**기술:** FastAPI·`core.service.Service`(Python), 빌드 없는 ES 모듈 웹(`apps/web/js`), pytest, node --test, playwright-core(실제 사이트).

## 재현 (2026-12-15, lg-housetwin.pages.dev, 샘플 스캔 집)

- 식기세척기 DEE6BGE '배치하기' → 방 가운데 바닥에 생김 (싱크대 줄이 바로 옆인데도).
- 벽걸이 TV OLED65C5ENA '배치하기' → 바닥 가운데에 TV가 누워 있듯 떠 있고, 벽을 따로 골라야 함. '벽에 붙이기'를 눌러도 '벽을 선택해 주세요'만.
- 스탠드형 TV·냉장고도 같은 자리(화면 가운데), 방향도 늘 같은 쪽.
- 미리 보기를 끌 때 벽 붙기는 6 cm 안에서만(`snapCatalog` reach .06) 되어 벽에 잘 안 붙는다. 벽걸이 제품은 끌면 바닥 높이 평면으로만 움직이고 고른 벽에서 떨어져 '벽면과 맞지 않아요'가 된다.

## 정한 것

- 첫 자리 = 서버 `auto_place`와 같은 자리 (같은 함수를 저장 없이). 같은 제품을 '배치 확정'하면 손대지 않은 경우 `POST /auto-place`로 저장해 장 칸 내기·인덕션 하부장·영역 안내까지 그대로 탄다. 끌어서 옮긴 뒤 확정하면 지금처럼 엄격 확정(`strict`).
- 자리를 못 찾으면(꽉 찬 집, 문·창·천장 제품) 지금처럼 화면 가운데 바닥에서 시작한다.
- 안내는 미리 보기 줄 한 줄: "주방 벽에 놓을게요"처럼 영역 이름과 붙는 곳. 긴 설명은 넣지 않는다.
- 벽걸이 제품(TV 벽걸이형·벽걸이 에어컨·후드·상부장): 끌면 가리킨 벽에 걸려 미끄러지고(`hangPose`), 고른 벽 id가 같이 바뀐다. '벽에 붙이기'는 가장 가까운 벽에 바로 건다.
- 뒷면을 붙이는/빌트인 제품: 끌 때 벽 붙기 거리를 놓인 제품 끌기와 같게(`snapAt`) 한다.
- 화면 문구·레이아웃 대개편은 UI 계획(같은 날 `2026-12-15-ui-ux-cleanup.md`)에서 한다.

## Review Focus

1. 영역을 안 그린 집(방 하나) — 영역 없이 벽 따라 찾기, 안내는 "벽에 놓을게요".
2. 자리가 없는 집 — 404/빈 응답이면 예전처럼 화면 가운데, 오류 알림 없음.
3. 미리 보는 동안 다른 창에서 집이 바뀜 — 확정 때 서버가 다시 찾으니 자리가 조금 달라질 수 있다(같은 함수라 대개 같다).
4. 후드(후드 없는 인덕션이 있을 때) — 자리 찾기 대신 바로 `auto-place` (후드 후보 자리에 단다).
5. 꾸미기 가구·러그 — 러그는 방 가운데, 가구는 벽 따라. 크기를 바꾼(size_override) 가구는 그 크기로 찾는다.

---

### 작업 1: 저장 없이 자리 찾기 API

**파일:** `services/core/core/service.py`(auto_place 옆 `auto_spot`), `services/api/api/main.py`(라우트), 테스트 `tests/integration/test_auto_spot.py`

**인터페이스:**
- `Service.auto_spot(pid, sku, size_m=None) -> dict` :
  `{"found": bool, "direct": bool, "pose": {"center_xz", "yaw_rad", "wall_id"}, "base_m", "size_m", "verdict", "reasons", "area": {kind,name,missed}, "surface": {"kind","id"} | None}`
  - `direct=True`: 후드처럼 자리를 고를 것 없이 바로 놓는 제품 (화면은 곧장 auto-place).
  - `surface`: 벽걸이면 `{"kind":"wall","id":wall_id}`, 가구 윗면 위면 `{"kind":"countertop","id":r.on}`, 아니면 None.
- `POST /api/projects/{pid}/auto-spot` body = AutoPlaceIn (sku, size_m) → 위 dict. 집을 바꾸지 않는다(문지기 불필요, 읽기와 같이).

- [ ] 실패하는 테스트: 샘플 집에서 냉장고 → found, 벽 붙음(wall_id), auto_place 결과와 같은 center_xz·yaw; 벽걸이 TV → surface.kind == "wall", base_m > 0.5; 프로젝트 placements 수 그대로.
- [ ] `auto_place`를 `auto_spot`을 쓰게 나누고 통과.
- [ ] 커밋.

### 작업 2: 미리 보기를 그 자리에서 시작

**파일:** `apps/web/js/placementdraft.js`(begin이 pose·base_m·surface·auto를 받음), `apps/web/js/remodel.js`(beginCatalogPlacement·renderCatalogActions·commit), 테스트 `tests/web/placementdraft.test.mjs`

- [ ] 실패하는 테스트: `begin({..., pose, base_m, surface, auto})`면 state의 pose·base_m·surface가 그 값, `moved=false`, `auto` 유지; `update` 뒤 `auto` 없어짐; `confirm`은 auto면 `commitAuto`를 부르고 check는 안 부른다.
- [ ] 구현: remodel은 auto-spot을 먼저 부르고, found면 그 자리로 begin, direct면 바로 auto-place, 아니면 예전처럼.
- [ ] 미리 보기 줄 문구: auto이고 안 옮겼으면 `areaPlace` 꼴 한 줄("주방 벽에 놓을게요"), 판정은 auto-spot verdict.
- [ ] 커밋.

### 작업 3: 끌 때 벽에 붙기

**파일:** `apps/web/js/remodel.js`(`snapCatalog`, previewSnap; 벽걸이는 hangPose로 surface 갱신, draftAlign 바로 걸기)

- [ ] 실패하는 테스트(node): 벽걸이 미리 보기 끌기 대상 계산 함수가 가리킨 점에서 가까운 벽 면에 붙은 pose와 그 벽 id를 돌려준다.
- [ ] 구현 후 실제 사이트 e2e로 확인 (TV 끌기 → 벽 따라 이동, 확정 가능).
- [ ] 커밋.

### 작업 4: 검증·배포

- [ ] `uv run pytest --all`, `node --test tests/web/*.test.mjs`, sw.js VERSION 올림.
- [ ] PR → 머지 → Pages·API 배포 확인 → lg-housetwin.pages.dev/#/new로 새 집 만들어 식기세척기·냉장고·벽걸이 TV·스탠드 TV·공기청정기 배치하기 스크린숏 → 시험 집 삭제.

## 더 들어온 것 (2026-12-15 지예 전달 점검)

- 추천 카드(`data-splace`)의 '배치'로 냉장고(Fit & Max 650L)를 놓으면 "도면 안에 들어오도록" / "겹쳐요"가 뜨고 확정이 안 됨. 같은 `beginCatalogPlacement`를 타므로 작업 2로 같이 고친다. 확인: 샘플 집 "거실과 주방이 이어진 집"에서 추천 카드 '배치' → 바로 확정.
- 안 옮긴 자동 자리는 화면의 겹침 검사(`catalogGeometry`)와 엄격 판정(`pose-check`)을 건너뛰고 auto-spot 판정을 쓴다. 장 줄에 끼우는 식기세척기, 조리대 위 가전은 원래 겹치는 자리라서 (확정은 auto-place가 장을 잘라 낸다).
- 첫 자리는 기다리지 않는다: 예전처럼 화면 가운데에서 곧장 미리 보기를 띄우고, auto-spot 답이 오면 그동안 안 옮겼을 때만 그 자리로 옮긴다 (샘플 집에서 서버 계산은 0.04~0.08초).
- 정수기를 놓으면 다른 물건과 겹치는 것: 작업 5로 따로 재현해서 고친다.
