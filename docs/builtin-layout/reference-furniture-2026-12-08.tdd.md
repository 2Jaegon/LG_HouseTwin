# 사진 레퍼런스의 실제 니치 가구

사진에서 읽은 가구 구성을 결정적 규칙으로 변환한다. 사진은 디자인 방향이며 제품 설치 자료나 실측 치수가 아니다. 사진별 출처·이미지 식별과 상세 선호 데이터는 별도 reference 데이터 경로에서 관리한다.

## 동작과 경계

- 실제 reference의 상부장 기본은 닫힌 장이다. `upper_niche=true`이면 `niche_mixed`, `appliance_niche=true`이면 선택적인 빈 가전 니치를 요청한다. 명시적인 유리장·상부장 없음은 유지한다. reference 미지정과 기존 composition profile의 키/동작은 유지한다.
- `wall_niche`는 아래에 실제 열린 칸, 구분 선반과 세로판, 위에 닫힌 문을 갖는다. 기존 닫힌 빈 자동 상부장 중 안전한 모듈만 변환하며 외경과 위치는 바꾸지 않는다. 낮거나 좁거나 얕은 장, 필수 설비, 창, 기존/잠금 가구는 보호한다.
- 열린 칸의 기본 높이 180 mm, 판 두께 18 mm, 위쪽 닫힌 수납 최소 120 mm는 프로젝트의 가구 생성 가정이다. 사진에서 측정한 값이나 제조사 설치 조건이 아니다. 지원하지 않는 kind/낮은 장/과도한 니치 높이는 normalize에서 거부한다.
- 선택적인 가전 니치는 기존 `tall_cafe`를 재사용한다. 키큰장 anchor와 천장·필수 모듈·작업대·창을 유지할 여유가 없으면 생략 이유를 남긴다. 가전 제품이나 SKU를 추가하지 않는다. `appliance_niche_unverified` 확인 필요를 남기고 모델·치수·전원·발열·통풍·정비 조건을 확인해야 한다. 빈 니치를 가전 설치 완료로 인정하지 않는다.
- 실제 제품 치수·수량, 필수 prep/sink/DW/cook/hood, 기존 가구, ceiling 확인 출처를 변경하지 않는다. API/서비스 최종 평가의 확인 필요 전달과 웹 service worker 버전 변경은 통합 작업에서 담당한다.

## 공유 형상

웹 `cabinet.js`와 worker `cabinet_parts.py`가 같은 local-mm 부재, 도어 범위, cavity를 만든다. GLB와 Blender는 기존 공통 부재 소비 경로를 그대로 사용한다. 니치 아래를 막는 전체 문짝/상자를 만들지 않는다. 높이 변경 시 문짝과 선반을 재계산하며 기존 천장 마감 부재를 유지한다. 사진의 무손잡이는 기존 `finish.handle='push'`를 사용한다.

## TDD 기록

RED checkpoint `09610f8`: 새 Python 계약/실물 형상 테스트 **24 실패, 7 통과**, 새 웹 실물 형상 테스트 **2 실패**를 실제 실행했다. 기존 reference가 구체적 유리 근거 없이 glass로 귀결되던 기대값도 새 요구에 맞추어 closed로 명시했다.

GREEN 실행:

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/unit/test_reference_furniture.py tests/unit/test_kitchen_composition.py tests/unit/test_worker_cabinet_parts.py tests/unit/test_cabinet.py tests/unit/test_autofill.py tests/unit/test_ceiling_finish.py -q -n0 --tb=short --cov=recommender.kitchen_composition --cov=worker.cabinet_parts --cov-report=term-missing
node --test tests/web/reference-niche.test.mjs tests/web/cabinet.test.mjs tests/web/ceiling-finish.test.mjs
```

Python **189 통과**(새 계약 31개 포함), 웹 **20 통과**. `kitchen_composition.py` coverage **96%**, `cabinet_parts.py` **99%**. 모든 기존 cabinet preset의 JS/Python 부재 수치 비교도 통과했다.

`tests/manual/verify_reference_niche_blender.py`를 일반 Python으로 준비한 뒤 Blender 5.3 background에서 실제 실행했다. 상부 니치·빈 홈카페·하부 서랍·천장 마감 **32개 공유 부재**의 실제 object 위치/크기와 열린 cavity를 검사했고 GLB와 PNG를 생성했다. PNG를 직접 확인했다. scratch 출력은 `work/reference-niche/niche.glb`, `work/reference-niche/niche.png`다. 이 probe는 제조사 설치 적합성을 판정하지 않는다.

적용한 작업 지침: `AGENTS.md`, `PROJECT_GUIDE.md`, ECC TDD workflow와 verification loop. 탐색은 Graphify code-only graph를 우선 사용했고 `.env`를 읽거나 변경하지 않았다.
