# 포터블·전자레인지·TV 설치 회귀 검수 (2026-12-16)

작업 브랜치: `work/appliance-portable-clearance`, 기준 `e3cd1544`.
이 문서는 전체 모델 이격 개선의 분담 검증이다. 전체 테스트·개발 브라우저 검수는 통합 브랜치에서 별도로 확인한다. TV 현장 조건 연결의 API 검증 결과는 아래 후속 기록에 포함했다. 운영 반영은 하지 않았다.

## 바뀐 동작

- 포터블 HEI1V9E는 실제 탁자/조리대 지지가 필요하지만 매립 타공, 인덕션 하부장 자동 생성, 매립 깊이, 매립형 후드 경로를 적용하지 않는다. 기존 빌트인 BEI3ANBLE의 매립 규칙은 유지한다. 내열·전원·방열과 정확 SKU의 설치 조건은 계속 확인한다.
- 전자레인지 MW23FDI의 앞쪽 문 열림 공간을 검사한다. 공식 문 회전 정보가 없을 때 기존 600mm 가정값을 사용하며 제조사 치수로 표시하거나 적합으로 승격하지 않는다.
- TV의 받침 포함 여부는 확인한 실제 스탠드 폭·깊이로 검사하고, 화면 전체의 충돌은 기존 본체 외곽으로 검사한다. 스냅·명시적 미리보기·적용·저장 복원이 같은 받침 치수를 사용한다.
- TV 35종의 공식 치수·무게·VESA와 설치 방식을 별도 자료에 기록했다. 스탠드 24종의 실제 GLB 노드 기준을 검사했고, 그중 복수 높이가 있는 115QNED90BS는 받침 크기 완화를 보류한다. 다른 23종은 현재 모델 매핑/해시와 치수가 일치할 때만 작은 받침을 사용한다.
- 스탠드 상판 하중, 스탠드 고정, 벽걸이 VESA/브래킷 하중/벽체 고정은 서로 별도 판정이다. 고객의 긍정 답변이나 화면상 배치만으로 설치 확인을 완료하지 않는다.

## 테스트 먼저 진행한 기록

| 단계 | 실패 확인 | 수정 후 |
| --- | --- | --- |
| 포터블 지지 면·전자레인지 문 앞 공간 | 7 실패 / 5 통과 (`7d852c43`) | 12 통과 (`3534caa1`) |
| 포터블의 불필요한 일반 타공·키트 질문 | 2 실패 / 13 통과 (`6b6d0959`) | 관련 25 통과 (`c7a2134e`) |
| TV 실제 받침과 설치 조건 | 16 실패 / 2 통과 (`2fcad715`) | 18 통과 (`daafb830`) |
| 변경된 GLB 기준 무효화·상판 스냅 | 2 실패 / 21 통과 (`c5909ba8`) | 포터블 포함 38 통과 (`2c820395`) |

검증 파일은 `tests/unit/test_portable_microwave_clearance.py`, `tests/integration/test_portable_support_api.py`, `tests/unit/test_tv_installation.py`, `tests/integration/test_tv_support_api.py`다. API 검수는 임시 프로젝트의 실제 Service/테스트 API 경로를 사용하며 3D 재생성은 기존 fixture로 대체했다. Ego 실제 화면을 검사했다고 주장하지 않는다.

TV 사례: 65QNED65BBA(화면 1447mm, 받침 1185mm)가 1200mm 상판에 들어감, 1184mm 상판은 차단, 화면 옆부분 충돌도 차단. OLED65C5ENA 벽걸이와 스탠드 전환은 같은 모델의 임의 치수 변경으로 승인하지 않는다. 115QNED90BS는 높이 구성 미확인 유지. 모든 35종에 대해 출처·설치 방식·확인 필요 상태를 확인했다.

## 관련 회귀 결과

다음 13개 파일: **279 통과, 165.20초**.

```powershell
uv run --no-sync pytest tests/unit/test_tv_installation.py tests/integration/test_tv_support_api.py tests/unit/test_portable_microwave_clearance.py tests/integration/test_portable_support_api.py tests/unit/test_feasibility.py tests/unit/test_fit.py tests/unit/test_pose.py tests/unit/test_mount.py tests/unit/test_surface.py tests/integration/test_catalog_strict.py tests/integration/test_drawn_vs_checked.py tests/integration/test_hood.py tests/integration/test_fridge_induction_handoff.py -n0 -q
```

실제 실행은 위 pytest를 coverage 7.18.0의 `coverage run --branch -m pytest`로 감싸 측정했다. 공유 개발 환경은 바꾸지 않고 로컬 uv 캐시의 coverage를 PYTHONPATH로 사용했다.

| 모듈 | 분기 포함 커버리지 |
| --- | ---: |
| tv_installation | 95% |
| pose | 87% |
| fit | 94% |
| feasibility | 88% |
| service_catalog | 87% |
| 합계 | 89% |

## 통합 시 확인할 사항

- `evaluate_tv_installation(sku, mode=None, answers=None)`와 `determine_mode(product)`를 기존 현장 설치 결과에 연결했다. 응답은 `checks/questions/unknowns/status/final_approval` 및 `method/unit/input_type`를 포함한다. 긍정 현장 답변은 기사 확인이 있어야 적합이고, 최종 설치 승인 필드는 항상 false다.
- API가 TV GLB와 `models/products/index.json`을 읽을 수 있어야 검증된 받침 크기를 쓴다. 누락·변경된 파일은 안전하게 본체 전체 검사와 확인 필요로 돌아간다.
- 전체 Python/웹 테스트와 Ego 실제 화면 검수는 통합 담당 작업으로 남는다. 제조사 방열·정비 공간의 미확인값은 추정하지 않는다.

사용한 스킬: ECC `tdd-workflow`, `verification-loop`.


## TV 현장 조건 API 연결 후속 검증

부모 변경 `59ff31be`를 이 분담 작업트리에 병합한 뒤 진행했다. 일반 가전 조건과 세탁 적층 계산은 그대로 두고, TV만 해당 판정기로 연결했다.

- RED `4b976bd7`: `tests/integration/test_tv_site_api.py` **7 실패 / 1 통과**. TV가 기존 현장 판정 지원 범위에 포함되지 않아 설치 체크·경고·저장 판정에 결과가 나오지 않는 문제를 재현했다.
- GREEN `98d8aa19`: **8 통과**. 명시적 미리보기/배치·설치 확인·저장 복원 경로에 TV 판정이 반영된다. 정확 SKU의 설치 방식과 미확인 공식 조건은 사용자 답변으로 덮어쓰지 못한다.
- 스탠드 하중 부족, 벽걸이 VESA/하중 불일치, 기사 확인의 고정 불가 답변은 각각 부적격이다. 고객의 긍정 답변은 확인 필요이고, 기사 확인이 있어도 공식 방열·정비 근거 미확인은 남는다.
- 위치를 바꾸면 기존 공통 지문 검사로 확인값이 오래된 것으로 표시된다. 원래 측정값·기사 확인 기록은 삭제하지 않는다. 받침 외부로 나온 화면의 충돌도 계속 차단한다.

관련 회귀 **76 통과, 27.32초**:

```powershell
uv run --no-sync pytest tests/unit/test_tv_installation.py tests/integration/test_tv_support_api.py tests/integration/test_tv_site_api.py tests/integration/test_appliance_site_answers_api.py tests/integration/test_all_appliance_site_api.py tests/integration/test_catalog_strict.py tests/integration/test_portable_support_api.py -n0 -q
```

위 테스트를 branch coverage로 실행한 결과: `service_appliance_install` 82%, `tv_installation` 95%, 합계 87%. 전체 테스트와 Ego 검수는 이 분담 작업에서 실행하지 않았다.
