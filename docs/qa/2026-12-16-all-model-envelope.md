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

## 상향 뚜껑의 전방 여닫이 오판 후속 수정

부모 통합 브랜치 `b8596ac2`를 반영한 뒤 추가 재현했다. 공개 GLB 목록에 있는 통돌이 세탁기 26종과 뚜껑형 김치냉장고 4종은 제품 방식이 알려져 있지만 공식 개방 높이가 없다. 기존 `front_space()`는 높이 값이 없으면 일반 전방 여닫이의 기본 600 mm를 적용했다. 제품 앞 500 mm에 높이 400 mm 장을 두면 TR16DV6·T18DX7·K220S111을 비롯한 이 30종 모두 `front_blocked/no_fit`이었다.

`fit.opens_upward()`는 카탈로그의 정확한 품목·방식 또는 기존에 등록된 유효한 개방 높이만 사용한다. 알려진 상향 뚜껑에 전방 여닫이 기본값을 적용하지 않으며, 모르는 개방 높이·힌지·인출 경로는 `lid_path_unknown/conditional`로 남긴다. 앞 통로 검사는 독립적으로 유지되어 낮은 앞 장이 있는 경우 `passage_narrow`는 계속 나온다. 새 라벨만 공통 표시 사전에 추가했다. GLB·물리 치수·각도·공식 높이·다른 모델의 근거는 변경하지 않았다.

- RED 체크포인트 `b88285ea`: 신규 71건 중 **66 실패·5 통과**. 잘못된 전방 600 mm와 `no_fit`, 누락된 미확인 뚜껑 경로를 각각 확인했다.
- GREEN: 같은 71건 **모두 통과**. 30종 전체의 낮은 앞 장, 대표 3종의 빈 공간·상부 선반·영역 추천, K135LW123의 공식 1448 mm 기준 아래/동일/위 경계를 검사했다. 전방 드럼 세탁기 및 방식 미확인 제품의 기존 전방 검사는 보존했다.
- 관련 검증: `uv run --no-sync pytest tests/unit/test_upward_lid_clearance.py tests/unit/test_fit.py tests/unit/test_pose.py tests/unit/test_jiyeon_cabinet_motion.py tests/unit/test_jiyeon_appliance_site.py tests/unit/test_all_appliance_site.py tests/unit/test_cabinet_fit.py tests/integration/test_jiyeon_general_cabinet.py tests/integration/test_all_appliance_site_api.py -n0 -q --tb=short` — **296 통과**, 19.69초.
- 이 후속 수정의 브라우저·전체 테스트는 부모 통합 브랜치에서 수행한다. 실제 뚜껑 최대 높이와 전체 경로가 없는 30종을 설치 적합으로 확정하지 않는다.
