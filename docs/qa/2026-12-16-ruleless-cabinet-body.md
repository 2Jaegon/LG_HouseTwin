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
