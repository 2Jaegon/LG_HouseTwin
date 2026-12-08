# R7 패키징 실행 조건과 재현

`tools/laundry/package_rear_r7.py`는 모델/코드가 준비됐다는 이유만으로 ZIP을 봉인하지 않는다. 실제8010 편집기와 적용·보존 검수를 마친 뒤 아래 계약에 맞는 acceptance JSON을 제공해야 한다. 이 문서의 예시는 입력 형식이며 검증 수행을 대신하지 않는다.

```json
{
  "actual_editor_origin": "http://localhost:8010",
  "verified_model_skus": 56,
  "host_baseline_commit": "<최종 host manifest의 baseline 커밋>",
  "existing_projects_preserved": true,
  "other_appliances_preserved": true,
  "qa_private_data_reviewed": true,
  "field_installation_approved": false,
  "production_deployed": false,
  "merge_performed_by_this_task": false,
  "purchase_performed": false,
  "reports": {
    "model": "docs/laundry/rear-r7/model-verification.json",
    "rear_render": "docs/laundry/rear-r7/render-verification.json",
    "actual_editor": "docs/laundry/rear-r7/editor/results.json",
    "host_application": "docs/laundry/rear-r7/host/actual-application-verification.json",
    "preservation": "docs/laundry/rear-r7/host/actual-preservation-verification.json",
    "host_assets": "integration/laundry/host-r7/asset-conversion.json",
    "code": "docs/laundry/rear-r7/host/code-verification.json"
  },
  "editor_artifacts": []
}
```

`reports`의 경로는 실제 파일명으로 바꿀 수 있다. 각 JSON은 실제 실행을 나타내는 `passed: true`가 있어야 한다. `actual_editor`에는 acceptance와 같은 `actual_editor_origin`, `verified_model_skus: 56`도 있어야 한다. 격리8017 실행을8010 실행으로 바꿔 적으면 안 된다. `code`의 통과는 설명되지 않은 새 회귀가 없다는 실행 근거여야 하며, 과거기준·환경 오류·미실행을 전체 테스트 통과로 표기하지 않는다. 전체 실행의 USD 임시 입출력 경로는 ASCII 전용 경로를 사용한다.

실제 편집기·설치 파일·보존·코드 보고서는 `host_manifest_sha256` 또는 `manifest_sha256`으로 모두 같은 최종 host manifest에 묶여야 한다. 코드가 바뀐 뒤 이전 버전의 통과 영수증을 재사용하면 봉인을 거부한다. 실제 편집기 최종 보고서의 `errors`는 빈 배열이어야 하고 현장 설치 미승인을 명시해야 한다. 중간 실행 오류는 별도 이력으로 남긴다.

`editor_artifacts`에는 개인정보 검토를 마친 별도 합성 검수 장면의 이미지 경로만 `docs/laundry/rear-r7/editor/...png` 형식으로 명시한다. 기본 파일 수집은 고객 집 스크린샷을 자동 포함하지 않는다. 원본 집/DB/환경 파일/쿼리 토큰/`before_base64` 복구 기록은 전달 대상이 아니다. 로컬 프로젝트 capability URL이 텍스트에 남아 있으면 생성이 중단된다.

실행 순서는 다음과 같다. 출력 폴더에는 이전 봉인 ZIP이 없어야 한다. R6 ZIP은 수정하지 않는다.

```powershell
python tools/laundry/package_rear_r7.py --acceptance "<최종 acceptance.json>" --plan-only
python tools/laundry/package_rear_r7.py --acceptance "<같은 acceptance.json>" --output "<workspace>/output/LG-Laundry-R7-56-FINAL"
```

도구는 다음을 확인한다.

1. 현재168 GLB와56계약, 수정108개 파일 해시, 원바디60개 원본 해시, 전면·문·텍스처 보존 영수증.
2. 현재36종/96개 렌더의 GLB·PNG 해시와 전체 본체/문 프레임 검사. 잘린 중간 렌더는 최종 근거가 아니다.
3. 기존 native manifest의 모든 원본 파일 해시, 신규 Fusion12·STEP12·BLEND24. `.blend1`·임시 파일·pycache는 제외한다.
4. 호스트 manifest와 검수의 기준 커밋 일치, 실제 payload SHA, 현재 canonical에서 변환된 단품36개의 이미지/노드/변환/재질과 내부0.1mm 이하의 decoded 위치 검사. 이 값은 제조사 허용오차가 아니다. 원바디20개는 호스트에서도 보존한다.
5. ZIP 내부 엔트리 유일성, CRC와 각 파일 SHA256. `.zip.partial`은 검사가 끝난 뒤 최종 ZIP으로 이름을 바꾼다. 미완성 파일이나 이미 봉인한 ZIP을 자동으로 덮어쓰지 않는다.

Web은56종 canonical168 GLB와 계약, 세탁 공통 규칙, **최종 host manifest가 참조하는 payload만** 포함한다. 예전 미적용 payload의 잔여 파일은 수집하지 않는다. 적용기는 기존 개발 앱의 기준 해시를 검사하며 모델·구매·설치 상태를 독립적으로 유지한다.

Sources는 기존 native 원본/35 BLEND와 현재 R7 원본을 함께 보존한다. 현재 단품12계열의 `*-complete-r7.blend`와 `*-parts.blend`는 각각 완성 형상과 후면 부품이다. Fusion/STEP은 해당 계열의 새 후면 파생 전체 원본이다. 모든 BLEND 수를 새 고유 제품 형상 수로 세지 않는다. 원바디 계열은 기존 편집 원본과 재질/국부 파생을 유지한다. 정확SKU 재사용 매핑은 생성되는 `MODEL-CATALOG.json`과 `MODEL-PATHS-KO.txt`를 참조한다.

R7 도구의 재결합은 기록된 R6 canonical 백업을 기준으로 한다. 이전 내보내기 스크립트만 실행하면 후면 수정이 반영되지 않을 수 있으므로 현재 완성 R7 BLEND를 직접 편집하거나, 지정한 R6 기준 자산과 R7 공식 도해/Native 부품을 사용한 `fusion_rear_r7.py → blender_rear_r7.py → apply_rear_r7.py` 절차를 따른다. 기존 원본과 R6 전달 ZIP은 이력을 유지한다. 현재 웹 적용에는 이전 ZIP의 순차 적용이 필요하지 않다.

QA에는 공식13쪽·최종96뷰·독립 형상 검토·실행 영수증과 역사적 전면 평가 JSON을 넣는다. `rear_appearance.full_rear_accuracy_verified=false`, `verified_projection_mm=null` 및 현장 미승인 상태를 유지한다. 후면90점이나 실제 설치 승인으로 바꾸지 않는다.

ZIP 생성은 로컬 적용·업로드 작업을 실행하지 않는다. `PACKAGES.json`은 파일 생성과 압축 무결성만 확인한다. 봉인 후 실제 ZIP을 푼 별도 개발 복사본에 적용/롤백 검수를 하고, jiyeonson 정상 푸시·새 Git/LFS 다운로드 대조는 부모 작업에서 별도 기록한다. 검증 뒤 ZIP 내용이 바뀌면 새 출력 폴더/새 검증 기록으로 다시 봉인한다.
