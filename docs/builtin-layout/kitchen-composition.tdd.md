# 레퍼런스별 기능 가구 구성 — TDD 증거

2026-12-07. ECC `tdd-workflow`, `verification-loop` 적용. 기준 `1dd3a46`, 작업 브랜치 `work/kitchen-composition`. 이 문서는 순수 구성 엔진 범위이며 API·실제 후보 통합은 별도 담당이다.

## 문제와 계약

기존 `autofill._plan_side.storage`는 일반 수납을 `base_door`, 손질대를 `base_drawer3`로 고정하고 `_uppers`는 `wall_door`만 생성했다. 레퍼런스 경로는 구조·색상 위주로 반영해 `cabinetRules.lower/upper/door_style`가 실제 기능 가구 구성으로 연결되지 않았다.

`fill_wall(context)`에 `context.composition`이 있을 때만 구성 규칙을 적용한다. 미지정은 기존 결과를 유지한다.

```text
composition = {
  lower: mixed | drawers | doors,
  upper: closed | glass_mixed | open | none,
  pantry: off | prefer,
  reference_id?: 기존 ReferenceAnalysis.referenceId
}
```

- `COMPOSITION_PROFILES`: `balanced`, `storage`, `display`.
- `from_reference(ref)`: 기존 검증된 ReferenceAnalysis 또는 dict의 명시적인 기능 필드를 위 계약으로 변환한다. 사진에서 치수나 가전 모델을 추측하지 않는다.
- 상부 기능 우선순위는 없음/오픈 선반 → 명시적인 유리 기능·재질 → 미러 또는 불투명 재질이다. `flat`은 평면 형태이므로 유리/닫힌 수납과 독립적이다. `none`은 빈 자동 상부장만 제거하며 필수 후드·선택 모듈·기존/잠긴 장은 유지하고 천장 마감 목록과 상부 채움률을 다시 계산한다.
- `pantry_request(context)`: 기존 가전 키큰장 블록에 최대 한 개의 비가전 `tall_pullout`을 제안한다. 이미 비가전 키큰 수납이 있으면 유지하고 추가하지 않는다.
- `compose(plan, context)`: 빈 자동 수납 모듈의 실제 preset을 변경한다. `locked`, `preserve`, `existing`, `composition_preserve_keys`는 보호한다.
- 결과 `plan.composition`은 `requested`, `applied`, `skipped`, `sources`를 반환한다. 생략 사유는 일반 `issues`에도 `composition_skipped/info`로 제공한다.

가전 SKU·대수·본체 치수와 싱크/후드, 필수 손질대 및 내려놓기 공간의 위치·치수를 유지한다. 유리 혼합은 설비 위 구간을 피하고 닫힌 상부장을 남길 수 있을 때만 실제 `wall_glass/glass_wall`을 선택한다. 서랍은 `base_drawer2/3`, 오픈 상부는 `wall_open`, 팬트리는 `tall_pullout`을 사용한다.

추가 팬트리는 기존 `fill_wall`의 필수 가전·작업대·창/장애물 규칙으로 다시 계산한다. 실패하면 성공했던 원안과 생략 사유를 반환한다. 팬트리의 시작 폭 400mm와 서랍/전시 모듈의 최소 400mm는 프로젝트 preset을 활용한 설계 기본값이며 LG 가전 설치 기준이 아니다. 스캔 천장 출처와 미확인 상태를 승격하지 않는다.

## 실제 실행 결과

작업트리에서 실행한 명령:

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/unit/test_kitchen_composition.py -n0 -q --tb=short
```

RED: **20 failed, 2 passed**. 실제 `fill_wall`에서 유리장·서랍·팬트리 preset이 없고, 생략 사유와 profile 검증이 없는 실패를 확인했다. Checkpoint `daf49e6`.

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/unit/test_kitchen_composition.py -n0 -q --tb=short --cov=recommender.kitchen_composition --cov-report=term-missing
```

GREEN: **22 passed**, 신규 순수 모듈 **93%** statement coverage. Checkpoint `e333373`.

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/unit/test_kitchen_composition.py tests/unit/test_autofill.py tests/unit/test_assembly.py tests/unit/test_runs.py tests/unit/test_cabinet.py tests/unit/test_style_ref.py -n0 -q --tb=short
```

관련 회귀: **97 passed**. 변경한 Python 두 파일의 AST 파싱 PASS, `git diff --check` PASS. 새 순수 코드에서 외부 호출·동적 실행·키 처리 패턴 없음. 이 가상환경에는 ruff/pyright가 없어 해당 도구 검사는 실행하지 않았다. 이 구성 작업은 공유 API·웹·렌더러 파일 및 환경 파일을 변경하지 않았다.

후속 기능 우선순위 TDD: 실제 원본 `ref_1`은 `upper_kind=mirror`, `ref_2`는 `matte`이며 둘 다 `door_style=flat`이다. 제공된 5개 원본에는 투명 유리 진열 상부장을 명시한 JSON이 없으므로 데이터를 바꾸거나 미러를 투명 유리라고 보고하지 않았다. 원본을 복사한 구조화 입력의 `upper_kind=glass`와 유리 상부장 명시 설명은 평면 앞판과 함께 존재할 수 있도록 검증했다. `upper=none`을 반대로 닫힌 장으로 바꾸던 실패도 포함한다.

- RED checkpoint `4e8b60b`: **6 failed, 1 passed**.
- GREEN checkpoint `585bc9f`: 전체 구성 **29 passed**, 순수 모듈 **96%** coverage; 기존 autofill/assembly/runs/cabinet/style_ref **75 passed**.

| 보장 | 테스트 |
|---|---|
| 유리장·닫힌장·서랍·팬트리가 실제 preset/kind로 생성됨 | `test_balanced_profile_creates_actual_glass_drawer_and_pantry_presets` |
| 가전 다중집합·치수와 필수 손질대 유지 | `test_profile_does_not_change_appliance_dimensions_quantities_or_required_prep` |
| 싱크·가전·후드 보호, 상부장 혼합 여유가 없으면 이유와 생략 | `test_glass_accent_protects_sink_cooktop_dishwasher_and_hood`, `test_small_upper_run_keeps_closed_storage_with_clear_omission_reason` |
| 좁은 벽·창·낮거나 미확인 천장에서 팬트리 강제 삽입 금지 | `test_narrow_wall_keeps_successful_full_plan_when_pantry_cannot_fit`, `test_pantry_window_conflict_falls_back_without_covering_window`, `test_optional_pantry_requires_known_ceiling_and_does_not_pierce_it` |
| 기존 팬트리·수동/잠긴 모듈 유지 | `test_existing_pantry_is_not_duplicated_or_retyped`, `test_manual_or_locked_modules_are_preserved` |
| 레퍼런스 ID와 디자인 출처를 설치 기준과 구분 | `test_reference_fields_map_to_function_profile_with_existing_reference_id`, `test_profile_sources_are_design_references_linked_to_reference_id_not_installation_rules` |

## 디자인 참고 출처

아래는 기능 수납과 외관 구성의 참고 자료다. 프로젝트의 기존 `reference_id`와 연결해 표시하되 기존 업로드 사진의 출처를 이 페이지로 바꾸지 않는다. 제조사 설치·방열·고정·급배수 적합의 근거로 사용하지 않는다.

- [IKEA: 유리 상부장과 닫힌 수납장을 조합한 주방 사례](https://www.ikea.com/kr/ko/rooms/kitchen/gallery/high-gloss-white-kitchen-cabinets-with-lots-of-storage-pub92899050/) — 일부 유리 진열장과 닫힌 수납, 작업·수납형 아일랜드의 조합.
- [IKEA: 주방 도어와 서랍 앞판 선택](https://www.ikea.com/kr/ko/rooms/kitchen/how-to/how-to-choose-kitchen-cabinet-doors-and-drawer-fronts-pubc05393f0/) — 도어·서랍·유리 앞판의 기능과 외관 차이.
- [IKEA: 선반과 서랍 수납](https://www.ikea.com/kr/ko/cat/shelves-drawers-24258/) — 용품 종류에 따른 접근 가능한 수납.
- [LX Z:IN: 냉장고와 가구를 이어 구성하는 수납](https://www.lxzin.com/styling/style-trend/detail/8866) — 기존 가전 유지, 수납 종류 조합, 높이·앞선·재질의 정리.
- [Houzz: 2026 주방 기능 선택 조사](https://www.houzz.com/magazine/these-are-the-kitchen-features-homeowners-are-choosing-right-now-stsetivw-vs~184236557) — 용도별 수납과 기능을 묶은 아일랜드 사례. 국내 모델 설치 조건과 구분한다.
- [NKBA: 2027 주방 트렌드 발표](https://nkba.org/press/nkba-2027-kitchen-trends-report-signals-shifts-in-kitchen-design/) — 기능별 구역, 수납·팬트리와 정돈된 외관 방향. 북미 조사이며 국내 설치 승인 근거가 아니다.

## 외부 통합 확인 항목

ROOT는 실제 신규 자동설계에 profile을 명시하고, spec → fill_spec → context 전달 및 저장·재검증, 레퍼런스 mapper 연결과 카드 설명을 맡는다. 비가전 tall 모듈도 계획한 `w/h/d`를 `_asm_rows`에서 정확히 넘겨 preset 기본 폭으로 되돌아가지 않게 해야 한다. 전체 2D 영역·설치·문 열림·동선 평가는 기존 서비스의 최종 후보 판정을 통과해야 한다.

웹은 기존 cabinet preset의 유리·서랍 부재를 그리는 코드가 있으며 실제 화면 검증은 ROOT가 수행한다. worker의 기존 `glb.boxes_for_room` placement 본체와 Blender `build_scene.build`의 모델 없는 placement fallback은 단일 상자 경로다. `tests/manual/verify_kitchen_ceiling_blender.py`를 실제 실행해 확인했다: `wall_glass`와 `tall_pullout`의 GLB 본체 POSITION accessor는 각각 **24 정점인 공유 단위 큐브**, Blender 5.3 본체는 각각 **8 정점의 단일 상자**였다. 따라서 현재 worker 본체에서 투명 유리문/선반/서랍 형상까지 웹과 같다고 주장하지 않는다. 천장·좌석 상판·탈착형 후면은 별도 공통 부재로 실제 렌더링하며 이 한계와 구분한다.
