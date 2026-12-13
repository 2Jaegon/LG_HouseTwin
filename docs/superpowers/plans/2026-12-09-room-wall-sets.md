# 방마다 벽면 맞춤가구 세트 구현 계획

**목표:** 벽면 맞춤가구를 주방·거실 밖 침실(붙박이장·드레스룸)·현관(신발장)·세탁실로 넓히고, 영역으로 벽이 어느 방인지 판단해 그 방 기본 세트를 미리보기로 놓는다.

**구조:** 장 모양은 기존 `tall` 종류에 스타일(옷봉·2단 옷봉·신발 선반·열린 옷봉)을 더하고, 가전 칸은 새 종류 `appliance_tall`(냉장고장과 같은 열린 칸 + 위 수납장)로 만든다. 세트 맞추기는 `recommender/runs.py`의 순수 함수, 벽의 방 판단은 `recommender/areas.py`, 서비스는 `service_runs.py`의 `run_set`. 웹은 빈 벽을 고르면(주방 제외) 세트를 저장 전 미리보기로 넣고 오른쪽 창 '세트'에서 바꾼다.

**설계:** `docs/specs/wall-run.md` '방마다 세트' 절.

## 지킬 것
- 치수는 공개 제품 치수만: 옷장·신발장 IKEA PAX(폭 50·75·100, 깊이 58·35, 높이 201·236), 세탁실 키큰장 IKEA METOD 60×60×200. 나머지는 `housetwin` 시작값으로 표시.
- 가전 칸 판정: 세탁기·워시타워·건조기·스타일러·슈케어는 LG 빌트인 공식 기준이 없다. 카탈로그 이격(`clearance_mm`, LG 설치가이드)으로 몸체+이격이 안 들어가면 '불가', 들어가도 '판정 불가'(빌트인 기준 없음)로 둔다. 이격이 없으면 '설치 여유 확인 필요'.
- 주방 흐름(배치안·자동 채우기)과 벽을 눌러도 저장하지 않는 동작은 그대로. 세트는 놓기·저장 전까지 미리보기.
- 벽 방향: 영역이 벽 한쪽에만 있으면 그쪽을 장 정면으로(`inward_xz`, 세트에 저장). 없으면 지금처럼 집 가운데.

## 작업
1. 프리셋·종류: `cabinet_presets.json`(침실·현관·세탁실 프리셋, 출처 `ikea_pax`, 방별 세트), `cabinet.py`(tall 스타일, `appliance_tall`), API `CabKind`·`RunIn.room`. 테스트 `test_runs.py`, `test_cabinet.py`.
2. 가전 칸 판정·크기: `cabinet_fit.judge` 이격 비교, `_run_cfg`에서 고른 가전 몸체+이격으로 칸 크기. 테스트 `test_cabinet_fit.py`.
3. 세트 맞추기 `fit_set(lay, starter, by_id, ceiling_mm)`: 문·창·가구를 피한 가장 긴 빈 구간에 고정 모듈과 늘림 모듈(폭 옵션 조합)로 채움. 테스트 `test_runs.py`.
4. 벽의 방 `wall_side(start, end, zones)`: 벽 가운데 양쪽 0.3 m 점이 든 영역. 테스트 `test_areas.py`.
5. 서비스·API `POST /runs/set`, `RunIn.inward_xz`, `_wall_info`가 세트의 `inward_xz`를 씀. 테스트 `test_runs_api.py`.
6. 3D: `cabinet.js`·`cabinet_parts.py`에 옷봉(rod)·신발 선반·가전 칸, `cabinet3d.js` 재질. 테스트 `tests/web`, `test_worker_cabinet_parts.py`.
7. 웹 편집기: 방 탭 5개, 빈 벽에 세트 미리보기, '세트' 칩, `swapKinds` 방 거르기, `sw.js` VERSION.
8. 브라우저 스크린샷 점검, `uv run pytest --all`, `node --test`, 머지·배포.

## 놓치기 쉬운 것
- 천장이 2,370 mm보다 낮으면 236 프레임을 쓰지 않는다 (몸체 + 10 mm).
- 벽 길이가 가장 작은 폭(500)보다 짧으면 세트를 만들지 않고 까닭을 돌려준다.
- 문이 있는 벽: 문 양쪽 구간 중 긴 쪽만 채운다.
- 양쪽 다 영역이면 침실·세탁실·현관 쪽을 앞으로.
- 저장된 세트가 있는 벽은 세트 제안을 하지 않는다.
