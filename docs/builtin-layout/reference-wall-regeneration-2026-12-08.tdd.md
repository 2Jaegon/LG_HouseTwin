# 사진 벽 재설계의 이전 측판 잔류

## 원인과 변경

사진 레퍼런스로 벽 한 면에 Fit & Max 냉장고를 적용한 뒤 같은 선택으로 기본 배치를 요청하면 후보가 0개였다. 같은 사진을 다시 요청해도 키큰장 반대편 후보가 사라졌다. 실제 `run.fit`은 `fitmax-g646`의 매입폭이 **18 mm 부족**하다고 올바르게 차단했다.

새 autofill 계획은 현재 필요한 측판만 포함하여 외경을 계산한다. `_asm_rows`는 필요 없어진 `end_l/end_r/filler_l/filler_r`를 요청에서 생략했고, 같은 preset을 이어 쓰는 `_run_cfg`는 기존 parts 위에 요청을 병합했다. 따라서 예전 측판 18 mm가 남아 현재 외경의 안쪽을 차지했다.

수정은 `_asm_rows`에서 해당 kind가 지원하는 계획 소유 측판·필러 값을 **현재 값 또는 명시적 0**으로 전달하는 것뿐이다. 장 외경·실제 제품 치수·모델 수량·공식 매입 판정·일반 수동 편집의 병합 규칙은 바꾸지 않는다. 이전 ID와 마감은 이어 쓴다.

## TDD와 실행

RED checkpoint `0bbac1b`: 새 전용 회귀 **7 실패 / 17.92초**. 사진→사진의 좌·우 교체 2개, 사진→기본 2개, 측판·필러 명시값 계약 3개가 실제 실패했다.

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/integration/test_reference_wall_regeneration.py -q -n0 --tb=short
```

최소 수정 후 같은 명령 **7 통과 / 12.96초**. 실제 API 후보 생성·적용·저장·현재 조건 재판정을 실행하며, 이 회귀와 무관한 GLB rebuild만 fixture에서 생략한다. 각 초기 좌·우 배치에서 사진과 기본 재생성 모두 좌·우 안전한 후보를 얻고, 냉장고가 1개이며 공식 치수와 같고, 실제 수동 장과 고정한 수동 장의 배치·설정·고정 상태가 보존됨을 검사한다.

관련 기존 회귀:

```powershell
..\LG_HouseTwin\.venv\Scripts\python.exe ..\run_kitchen_tests.py --repo . tests/unit/test_assembly.py tests/unit/test_runs.py tests/unit/test_cabinet_fit.py tests/integration/test_assembly_api.py::test_confirm_saves_assembly_and_cabinets tests/integration/test_assembly_api.py::test_swap_smaller_fridge_readjusts_neighbours tests/integration/test_builtin_scenarios.py::test_B_l_shape_ceiling_pantry_to_glass_colour_keeps_counter_and_corner -q -n0 --tb=short
```

**48 통과 / 20.38초**. API 명령은 Windows 로컬 TestClient 소켓 제한을 피하기 위해 승인된 sandbox 외부 실행을 사용했다. 전체 회귀, 브라우저, 사용자 원본 프로젝트, 환경 파일은 이 작업에서 변경하거나 실행하지 않았다.

조사에는 Graphify 우선 탐색, 구현에는 ECC TDD workflow와 verification loop를 적용했다. 기반 commit은 `a31cda9`이며 ROOT의 미커밋 서비스/인테리어 파일은 수정하지 않았다.
