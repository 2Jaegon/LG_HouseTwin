# Worker 일반 주방 가구 부재 TDD

웹의 `cabinet.js.layout`은 실제 측판·문짝·프레임·유리·선반을 만들지만 기존 worker는 일반 장의 외경 한 상자로 속을 막았다. `worker/cabinet_parts.py`의 순수 local-mm body 규칙을 GLB와 Blender가 함께 사용하도록 바꿨다. 웹 파일·공유 API·서비스·가전 모델·카탈로그·환경 파일은 변경하지 않았다.

지원 일반 종류는 counter/filler/end_panel/fridge/dishwasher/sink/drawer/pantry/glass_wall/base/wall/tall/glass_tall/low/low_wall/oven_tall/cooktop_base/hood_cab이다. 웹과 같은 실제 닫힌 앞판, 2·3단 서랍 앞판, 인출 팬트리 앞판·선반, 열린 수납, 유리문 네 변 프레임과 4mm 유리판을 만든다. 경첩·인출 metadata도 GLB에 보존한다. 가전장 내부는 빈 상태를 유지하고 선택 가전의 외경은 바꾸지 않는다.

`glb._cabinet_part_boxes`가 body·천장·좌석·후면 모두 같은 local-mm → world-m 좌표와 팔레트 role을 사용한다. Blender는 지원 장의 기존 제품 상자를 생략하고 GLB job의 동일 body 상자를 그린다. `asm.counter/plinth`로 모듈의 상판·걸레받이를 숨기는 경우, `viewer.setAssembly`와 같은 continuous finishes를 별도로 생성하며 동일 싱크볼·공식 수치가 있는 인덕션 타공을 유지한다. 천장·후면·좌석 부재를 body helper에 다시 붙이지 않아 중복하지 않는다.

## RED와 GREEN

RED checkpoint `e045f97`: 새 테스트를 실제 실행하여 **67 failed**. 미구현 pure helper, GLB의 불투명 단일 장 상자, 개별 앞판 누락과 연속 상판 누락을 확인했다.

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/unit/test_worker_cabinet_parts.py -q -n0 --tb=short --cov=worker.cabinet_parts --cov-report=term-missing
```

같은 테스트 **67 passed**, 신규 pure helper **99%** statement coverage. 정규화한 기본 종류·실제 프리셋·치수/마감 변형 **60개**를 Node에서 실행한 웹 `layout`의 각 부재 이름·role·bbox·front metadata·cavity와 직접 비교했다. 유리 투명도·서랍/인출 앞판·속빈 DW host·실제 DW 크기 불변·연속 상판 타공·회전된 타공의 웹 수치 비교도 포함한다.

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/unit/test_worker_cabinet_parts.py tests/unit/test_ceiling_finish.py tests/unit/test_worktop_extension.py tests/unit/test_island_finish.py tests/unit/test_glb.py tests/unit/test_runner.py tests/unit/test_cabinet.py -q -n0 --tb=short --cov=worker.cabinet_parts --cov-report=term-missing
```

관련 회귀 **144 passed**, pure helper **99%**. 기존 천장 테스트의 폐기된 제품 단일상자 기대값은 실제 부재가 본체 높이를 넘지 않으며 원 외경이 유지되는 검증으로 교체했다.

웹 관련 Node 회귀 **20 passed**, 변경 Python 5파일 AST 파싱 및 `git diff --check` PASS. ruff/pyright는 기존 환경에 미설치여서 실행하지 않았다. ECC `tdd-workflow`와 `verification-loop`를 적용했으며 전체 프로젝트 회귀는 ROOT 통합 검증에서 수행한다.

## 실제 GLB·Blender 실행

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe tests/manual/verify_kitchen_ceiling_blender.py
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' -b --factory-startup -P tests/manual/verify_kitchen_ceiling_blender.py
```

GLB 실제 결과: wall_glass **12부재**, tall_pullout **13부재**, base_drawer3 **12부재**. 장을 막는 단일 product node가 없으며, 투명 유리 node 두께 **4mm**, alpha **0.12**와 별도 프레임·선반이 있다.

Blender **5.3.0** 실제 메시: 일반 장 **57개 부재**의 world 위치·크기가 GLB job과 일치했다. 유리 Alpha **0.12** / Transmission Weight **0.88**, 별도 유리 프레임·선반, 팬트리 **5선반**, 서랍 **3앞판**을 확인했다. 기존 천장·좌석·후면 **36부재** 수치, 선택 천장 영역 **8㎡**, 영역 밖 천장 보존과 실제 DW **598×815×600mm** 검증도 통과했다. **480×320 Cycles PNG**를 실제 생성하여 확인했다.

## 표현과 설치 판정의 한계

corner/island_storage/tvwall의 특수 조합 본체는 명시적인 legacy fallback이다. 이번 일반 주방 가구 부재 지원에 포함하지 않으며 GLB `cabinet_fallback` metadata로 구분한다. 이들 특수형까지 웹과 동일하다고 주장하지 않는다.

유리 색·투명도와 패널/금속/석재의 근사 roughness·metallic은 팔레트에서 읽는다. 웹의 절차적 나뭇결·리브드 유리 텍스처를 worker에 새로 생성하지는 않는다. 인출장 내부는 기존 웹과 같은 선반 및 닫힌 인출 전면이며 레일·수납 바스켓 제조 형상을 추가하지 않는다.

가구 형상·싱크볼 설계값·후면 통풍 슬롯을 실제 설치 적합의 근거로 사용하지 않는다. 제조사 이격·급배수·전원·방열·정비/고정 검증은 기존 규칙 기반 판정을 유지한다. 참고 디자인 출처는 `kitchen-composition.tdd.md`와 기존 `reference_id`를 따르고 공식 국내 모델 설치 자료와 구분한다.
