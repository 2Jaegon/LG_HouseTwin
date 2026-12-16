# 공식 장 설치 규칙이 없는 모델의 본체 초과 판정 (2026-12-16)

분담 브랜치 `work/appliance-portable-clearance`에서 부모 통합 커밋 `b8596ac2`를 병합한 뒤 검증했다. 운영 반영과 원본 프로젝트 변경은 하지 않았다.

## 원인과 수정

`recommender.cabinet_fit.judge()`의 일반 `rule=None` 분기가 `outline.w.fits=False`인 경우도 무조건 `unknown`을 반환했다. 장 동기화는 이 결과를 가전 판정에 반영하므로, 실제로 장보다 큰 모델이 판정 불가로 남았다.

정확 사례는 D646GBB021(914×1860×709mm)과 내폭 900mm 장이다. 설치 규칙이 없더라도 확인된 본체 폭·높이·깊이가 장 안쪽을 넘으면 `no_fit`을 반환하고 해당 축의 부족한 mm를 표시한다. 다른 축의 본체나 실측값이 없어도 이미 확인된 초과를 숨기지 않는다. 본체가 딱 맞거나 넉넉히 들어가도 공식 기준 미확인은 계속 `unknown`이다.

기존 일반 냉장고와 appliance_tall의 설치 여유 검사, 공식 규칙이 허용한 전면 돌출은 변경하지 않았다. DUE6BGE의 550mm 깊이 장은 해당 공식 규칙에 따라 조건부를 유지한다. 제품 치수나 장 크기를 자동 변경하지 않는다.

## 테스트 먼저 확인한 결과

- RED `f793a093`: **8 실패 / 4 통과**, 폭·높이·깊이 초과와 일부 치수 미확인에서 문제 재현.
- GREEN `0e9819f0`: **12 통과**. 단위 검사와 실제 임시 프로젝트 API를 모두 확인.
- API에서 장 생성 → 동기화 → 새로 조회 → 설치 확인까지 초과가 불가로 유지된다. 장 실측값을 본체 크기까지 늘리면 초과만 해제되고 설치 기준 미확인은 남는다. 모델 ID와 치수는 그대로다.
- 기존 가전장 단위/API 관련 회귀: **95 통과, 89.17초**, `cabinet_fit` 분기 포함 커버리지 **90%**.

```powershell
uv run --no-sync pytest tests/unit/test_cabinet_body_overflow.py tests/integration/test_cabinet_body_overflow_api.py tests/unit/test_cabinet_fit.py tests/unit/test_bay.py tests/unit/test_jiyeon_cabinet_motion.py tests/integration/test_jiyeon_general_cabinet.py tests/integration/test_cabinet_api.py -n0 -q
```

실제 실행은 coverage 7.18.0의 `coverage run --branch --source=recommender.cabinet_fit -m pytest`로 감쌌다. 공유 개발 환경에 설치하지 않고 기존 uv 캐시를 PYTHONPATH로 사용했다. 새 회귀 API는 임시 집과 기존 테스트 fixture를 사용하며 Ego 화면 검수는 포함하지 않는다.

`git diff --check`와 LLM 호출 없는 graphify 갱신 완료. 사용 스킬: ECC `tdd-workflow`, `verification-loop`.

## 전체 검사에서 발견한 인덕션 타공 회귀와 보정

최종 통합 `a98e1410`의 전수 묶음 검사에서 `test_assembly_refit.py` 2건과 `test_builtin_scenarios.py` 6건이 실패했다. 별도 프로세스로 refit을 재현해 **2 실패 / 3 통과, 36.85초**를 확인했으며 메모리 오류가 아닌 코드 회귀였다. 기존 기대값이나 테스트를 느슨하게 바꾸지 않았다.

BEI3HRBLE(유리 외형 575×59×515mm)이 들어간 800×910×600mm 장에서 `interior()`의 타공 미정값 0을 본체 내경으로 비교해 폭 575mm·깊이 515mm 부족으로 처리했다. 이 값은 0mm 공간이 아니라 타공 미정이다. 공식 타공 560×480mm도 유리 외형보다 작으므로 단순히 0만 예외 처리해서는 해결되지 않는다.

보정은 세 기준면을 분리한다.

- 유리 외형은 조리대 전체 폭·깊이에 들어가는지 본다.
- 해당 SKU의 공식 매립 본체(BEI3HRBLE 550×470mm)는 측판·뒷판을 제외한 장 몸통과 비교한다. 공식 값이 없으면 다른 모델의 치수를 빌리지 않는다.
- 타공은 기존 `cooktop_install`의 정확 SKU 판정을 재사용한다. 미정 0은 확인 필요, 작으면 불가, 같으면 타공 항목만 확인, 크면 허용 범위 미확인이다.

장 전체 높이를 매립 여유 높이로 대신 사용하지 않는다. 받침·방열·전원·후드·매립 깊이는 기존 설치 판정에서 확인하며 전체 결과를 적합으로 승격하지 않는다. 장과 가전 치수, 저장된 타공값을 자동 수정하지 않는다. 냉장고 실제 본체 초과 차단과 공식 식기세척기 전면 돌출 예외는 유지한다.

- RED `026f4cde`: 새 단위·API 검사 **11 실패 / 1 통과, 11.08초**.
- GREEN `07bfc5b7`: 새 검사와 기존 본체 초과·돌출 회귀 **24 통과, 18.84초**.
- 전체 검사에서 문제난 refit·builtin 두 파일 **12 통과, 96.58초**. 이전의 8실패 전부 해결.

```powershell
uv run --no-sync pytest tests/unit/test_cooktop_cabinet_dimensions.py tests/integration/test_cooktop_cabinet_dimensions_api.py tests/unit/test_cabinet_body_overflow.py tests/integration/test_cabinet_body_overflow_api.py -n0 -q
uv run --no-sync pytest tests/integration/test_assembly_refit.py tests/integration/test_builtin_scenarios.py -n0 -q
```

추가 기존 `test_cabinet_fit.py`, `test_cooktop_install.py`까지 포함한 6개 파일은 **73 통과, 36.10초**, 분기 포함 합산 커버리지 **83%**(cabinet_fit 76%, cooktop_install 89%)였다. 이 실행은 두 모듈의 전체 범위를 분모로 삼으며 다른 냉장고·가전장 테스트 파일을 다시 포함하지 않은 수치다. 이전 전체 가전장 회귀 95건의 cabinet_fit 90% 결과와 별도 기록이다.
