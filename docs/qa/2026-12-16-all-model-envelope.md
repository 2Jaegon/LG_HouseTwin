# 기존 모델 외곽과 전 모델 기하 검사

기준: `fc2714f2` 포함 `work/appliance-model-envelope`. 전 모델 설치 점검 중 기하·외곽 부분만 담당했다. 운영 배포와 브라우저 검수는 이 하위 작업에서 실행하지 않았다.

## 재현과 수정

기존 X321/Y321/Z321 8종은 공식 본체 깊이 670 mm와 전달 GLB 깊이 707 mm의 차이가 `size_note`에만 있었다. 폭 1 m·깊이 680 mm의 선택 영역과 깊이 1 m인 벽 실측값을 사용하면 `_model_fit`이 배치를 반환하고, 실제 GLB 외곽은 영역 끝을 27 mm 넘어갔다. 직접 입력한 공간의 카탈로그 추천도 670 mm만 검사했다.

8종에 기존 `model_review` 계약을 연결했다. 기존 `review_product`, 영역 판정, 자유 배치, 카탈로그 공간 검색과 재검증이 더 큰 외곽을 검사하게 한다. 공식 본체·GLB·배치 중심의 의미는 보존한다. 메타데이터의 해시는 전달 ZIP 원본이 아닌 현재 배포 GLB 바이트이며 `sha256_scope`에 이를 적었다. 제조사 이격의 미확인값을 채우지 않았다.

대상: X321GB3S, X321MB3S, X321SG3S, Y321GB3S, Y321MW3S, Y321SS3S, Z321GC3CS, Z321SG3CS.

AS065CWHA는 기존 정면 근거와 W/D 기준 차이 상태를 그대로 보존했다. 축을 임의로 바꾸지 않고 기존 공식/모델 외곽의 합집합을 검사한다. `service.py`, `model_datum.py`, 카탈로그 공식 치수, GLB, UI 코드는 수정하지 않았다.

## TDD와 실행 결과

- RED: `tests/unit/test_legacy_model_envelope.py`의 680/706 mm 영역에서 `no_fit` 대신 `conditional`과 배치가 반환됐다. 넓은 영역에서도 요구 깊이가 707 mm가 아닌 670 mm였다. 8종의 `model_review` 부재와 전체 외곽 검토 누락도 실패했다.
- 첫 실행은 74 실패·9 통과였다. 그중 카탈로그 검색 1건은 테스트의 `CATALOG_LINEUP=all`과 제품군 대표 SKU 때문에 fixture를 바로잡아야 했다. 이를 운영 라인업으로 고친 뒤 해당 한 건을 별도 재실행해 실제 `conditional != no_fit` 실패를 확인했다. 이 fixture 실패를 제품 오류로 집계하지 않는다.
- RED 체크포인트: `61f6b025`, fixture 보완 `cb45cac5`, 운영 라인업 재현 `38bf706e`. 기존 커밋을 재작성하지 않았다.
- GREEN: `uv run --no-sync pytest tests/unit/test_legacy_model_envelope.py tests/unit/test_uploaded_model_review.py tests/integration/test_product_models.py tests/integration/test_uploaded_model_review_api.py -n0 -q --tb=short` — **579 통과**, 48.83초.
- 웹: `node --test tests/web/all-appliance-geometry.test.mjs tests/web/rig-sweep.test.mjs tests/web/rig-sweep-ui.test.mjs tests/web/jiyeon-cabinet-candidates.test.mjs` — **50 통과**, 16.46초.
- Python AST 2개, Node 구문 2개, `git diff --check` 통과.
- 공유 가상환경에는 `pytest-cov`와 `coverage`가 없어 코드 커버리지 측정은 실행되지 않았다. 생산 변경은 메타데이터 8개이며 해당 8개 모두 매개변수 회귀에 포함했다. 공유 환경에 패키지를 추가하지 않았다.
- 저장소 전체 Python/웹 검사는 부모 통합 브랜치에서 별도로 실행한다. 위 수치는 이 하위 작업의 관련 검사 결과다.

## 전 모델 자동 검사 범위

`tests/web/all-appliance-geometry.test.mjs`는 실제 Three.js GLTFLoader와 MeshoptDecoder로 **513 SKU / 고유 GLB 340개 / 리그 138 SKU / 문·서랍 501부위**를 검사한다. 메모리 사용을 제한하도록 GLB 한 파일씩 처리하고 해제한다.

- 실제 메시 외곽과 index 치수의 1 mm 이내 일치, 설치 높이 기준, 선택 색상 variant 존재.
- 모든 등록 리그의 노드와 이동 메시 연결, 검사가 원본 자세를 바꾸지 않는지.
- 실제 컨트롤러에서 모든 문·서랍을 함께 열기·닫기: 애니메이션을 충분히 진행한 결과와 즉시 목표 자세가 일치하는지.
- 기존 실제 손잡이 중간 경로, 서랍 인출, 장애물·미완료·캐시 검사는 `rig-sweep` 테스트를 함께 실행했다.

이 자동 검사는 브라우저 이미지 디코딩과 외형의 수동 시각 검수가 아니다. 문이 있는 품목 357개 중 리그가 없는 **219개**는 정적 GLB로 남으며, 임의 경첩이나 공식 최대각을 만들지 않았다. 501부위의 연결·동기 동작 검사는 모든 독립 위상 조합의 동시 충돌이나 실물 힌지·설치 허용오차를 증명하지 않는다. 공식 근거와 현장 조건이 부족한 항목은 확인 필요를 유지한다.

사용 스킬: ECC `tdd-workflow`, `verification-loop`. 구조 탐색은 기존 graphify 보고서를 먼저 읽었으며 최종 그래프 갱신은 부모 통합 단계에서 수행한다.
