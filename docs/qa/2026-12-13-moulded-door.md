# 맞춤장 몰딩 도어 검수 (2026-12-13)

사용자 요청: 유리 도어의 네 테두리 구조에 들어간 불투명 판을 넣는다. 전체 문 두께는 유지하고 손잡이는 steel·black·brass만 쓴다. 기존 문 없는 선반장은 open 옵션을 재사용한다.

## 변경

- `parts.door_profile`: 기존 flat / 새 shaker. 생략한 기존 설정은 그대로다.
- 일반 도어 모듈 13종에서 선택한다: fridge, appliance_tall, sink, base, wall, pantry, tall, glass_wall, glass_tall, low, low_wall, oven_tall, hood_cab.
- 특수형 코너·수납형 아일랜드·TV월과 서랍 전용은 새 형상 지원 범위에서 제외했다. 서랍/open/pullout/flap/문 없는 옷봉에는 몰딩을 적용하지 않는다.
- 웹과 worker가 같은 외곽 18 mm, 네 테두리와 들어간 불투명 중앙판을 만든다. 중앙판 6 mm·테두리 기본 50 mm는 프로토타입 형상 가정이고 제조 규격이 아니다. 작은 문은 테두리 폭을 줄여 양의 크기를 유지한다.
- 몰딩 테두리와 중앙판은 front 마감을 쓰고, 투명 유리나 금속 프레임으로 취급하지 않는다.
- normalize와 JSON 왕복에서 옵션을 보존한다. 내부 유효 치수·외경·손잡이 돌출 envelope는 기존 평면 도어와 같다.
- 벽면 장 편집기에 도어 형태와 3종 손잡이를 연결했다. 기존 push/groove에서 몰딩으로 바꾸면 steel을 선택하고, open/서랍 등으로 바꾸면 flat으로 돌린다.
- 웹 캐시 버전 v301. 사진·분석 CSV는 PR에 넣지 않았다. 운영 머지·배포는 하지 않았다.

## 테스트 근거

| 보장 | 검증 | 결과 |
|---|---|---|
| 몰딩 옵션이 없는 상태에서 재현 테스트가 실패 | `uv run pytest tests/unit/test_cabinet_shaker.py -n0 -q` | RED 30건 실패: door_profile 미허용 |
| 웹에 중앙판이 없어서 재현 실패 | `node --test tests/web/cabinet-shaker.test.mjs` | RED 6건 실패, 기존 유리/open 2건 통과 |
| 옵션 왕복·치수 보존·3종 손잡이·웹/worker 형상·불투명 GLB | 새 테스트와 기존 cabinet/worker/finish-role 테스트 | Python 137건 통과 |
| 기존 문·문 열림·몰딩 형상 | cabinet-shaker + cabinet 웹 테스트 | 23건 통과 |
| 웹 전체 | `node --test tests/web/*.test.mjs` | 1425 통과, 4 skip, 실패0 |
| 느린 테스트 포함 Python 전체 | `uv run pytest --all -q --tb=short` | 5962 통과, 12 skip, 3 xfail, 메모리 부족2 fail·2 setup error (500.46s) |
| 메모리 부족으로 실패한 정확한4항목 | 해당 네 항목 `-n0` 순차 재검수 | 4/4 통과 (46.84s) |
| 변경 Python 모듈 커버리지 | coverage로 관련134테스트 실행 | cabinet 84%, cabinet_parts 96%, 합계90% |

전체 병렬 검사에서 Blender OIDN out-of-memory, numpy 22.3 MiB 할당 실패, 두 integration fixture의 MemoryError를 확인했다. 코드를 바꾸지 않고 해당 네 항목만 순차 실행해서 모두 통과했다. 전체 명령이 한 번에 무오류 종료했다고 보고하지 않는다.

별도 로컬 Three.js 비교 페이지를 Ego Lite에서 열어 평면 도어와 몰딩 도어의 외곽·들어간 불투명 중앙판을 시각 확인했다. 원래 문짝 두께와 외곽이 같고 중앙판이 투명하지 않음을 확인했다. 임시 비교 화면은 git에 넣지 않았다.

`node --check`, Python `py_compile`, `git diff --check` 통과. graphify code-only 생성·변경 후 update를 수행했다. ECC tdd-workflow, git-workflow, verification-loop를 적용했다.

## PR #163 자산 목록과의 관계

현재 기준 jaegon에는 PR #163의 exporter/CSV가 아직 없다. 그 PR의 스크립트를 이 PR에 중복 도입하지 않았다.

PR #163 원본 exporter를 현재 recommender로 별도 실행한 결과:

- model-assets.csv: 장22종, 8988 bytes, 원본과 행·바이트 동일.
- material-presets.csv: 마감44종, 6900 bytes, 원본과 행·바이트 동일.

새 장·마감 ID를 만들지 않고 별도 door_profile 옵션을 추가했기 때문이다. 현 exporter의 door_profiles 열은 기존 parts.style/유리 종류만 담고 새 도어 단면 형태를 읽지 않는다. 따라서 합친 뒤 자산 목록에서 몰딩 capability와 조건부 손잡이 지원을 표현하려면 exporter/스키마의 별도 보강이 필요하다. 이 검수의 동일 결과가 새 기능이 이미 CSV에 표시된다는 뜻은 아니다.

## 확인하지 않은 범위

- 운영 서버·고객 프로젝트·실제 사용자 저장 데이터는 변경하지 않았다.
- 방 전체의 설치 판정 규칙을 늘리거나 제작·시공 가능한 몰딩 규격을 인증한 작업이 아니다.
- 벽면 편집기의 새 옵션 실제 조작은 별도 개발 환경 UI 확인 대상으로 남긴다. 순수 형상·변환과 전체 웹 테스트는 위 결과로 확인했다.
