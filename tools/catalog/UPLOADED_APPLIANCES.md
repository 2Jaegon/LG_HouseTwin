# 2026-12-07 제품 전달본 이관

ECC TDD/verification 적용. 업로드 ZIP의 코드·설치 예제는 실행하거나 앱으로 복사하지 않는다. 확정된 정규 SKU 연결표는 `uploaded-appliances-2026-12-07.plan.json`이다. 원본 Downloads ZIP은 변경하지 않는다.

## 재현

Node 26.13.0 / npm 11.20.0에서 확인했다. 의존성 버전과 registry integrity는 `model-import-deps/package-lock.json`에 고정했다. 별도 빈 `work/model-import-deps`에 두 package 파일을 복사하고 설치한다. 전역 설치·홈 설정 변경·라이프사이클 스크립트 실행은 필요 없다.

Node 검증에서는 `LGB_MODEL_IMPORT_DEPS`에 이 의존성 폴더를 명시할 수 있다. 명시한 경로가 잘못되면 실패하며, 명시하지 않고 선택적 패커 의존성이 없는 환경에서는 실제 압축·썸네일 관련 4개 검사만 이유와 함께 skip한다. 나머지 7개 경로·SKU·hash·공유/아카이브 검사는 계속 실행한다. 이번 작업에서는 의존성을 실제 설치하고 11개 모두 실행했다.

```powershell
npm ci --prefix <workspace>/work/model-import-deps --cache <workspace>/work/npm-cache --ignore-scripts
python tools/catalog/extract_uploaded_appliances.py --plan tools/catalog/uploaded-appliances-2026-12-07.plan.json --downloads <ZIP폴더> --out work/uploaded-appliance-inputs
node tools/catalog/import_uploaded_appliances.mjs --plan tools/catalog/uploaded-appliances-2026-12-07.plan.json --inputs work/uploaded-appliance-inputs --repo . --deps <workspace>/work/model-import-deps --stage work/uploaded-appliance-stage
```

기본은 dry-run이다. stage의 모델·썸네일·index/handoff/companions와 차이 기록을 검토한 후 같은 명령에 `--apply`를 붙인다. 이관 전 baseline 원본 모델 SHA가 일치하는 체크아웃에서 재현한다. 이미 적용한 작업트리의 새 파일을 원본 입력으로 다시 압축하지 않는다.

## 보존 계약

모델은 기존 trusted importer처럼 `EXT_meshopt_compression.EncoderMethod.FILTER`만 적용한다. 추가 단위 변환·회전·재중심화·비균등 스케일·부재 병합·텍스처 축소를 하지 않는다. 노드명/부모·TRS/애니메이션/variant 매핑/재질 수치를 전후 비교하고 원본 bbox와 0.15mm 이내인지 다시 검사한다. 정확한 예약 이름 `glass`와 `finish`만 화면 덧칠을 피하도록 `handoff_glass`/`handoff_finish`로 바꾼다. [glTF Transform 공식 문서](https://gltf-transform.dev/modules/extensions/classes/EXTMeshoptCompression)에서 설명하는 FILTER 필터의 정밀도 특성과 구분해, 바이트 단위 무손실이라고 주장하지 않는다.

썸네일은 incoming SKU의 oblique/front QA 이미지를 우선해 360×360 WebP로 만든다. 다른 색상·비교 합성·로고 확대 사진을 고르지 않는다. GLB는 출력 SHA를 포함한 새 파일명으로 쓰며 기존 다른 바이트를 덮어쓰지 않는다. index와 companions의 최종 used-set에서 제외된 파일만 경로를 검증한 뒤 `archive/superseded-models-2026-12-07`에 원래 SHA 그대로 보관한다. WU923AWB가 공유하는 기존 본체·파우셋과 다른 SKU가 계속 쓰는 모델은 유지한다.

14개 모델에서 공식 본체 치수와 전달 GLB 외형의 차이가 10mm를 넘었다. 공식 치수를 GLB bbox로 바꾸거나 모델을 줄이지 않는다. handoff `size_note`/`size_comparison`에 실제 숫자·출처·raw SHA를 기록하고 `model_review.state=check`로 남긴다. 차이의 원인이 모두 받침이라고 단정하지 않는다.

AS065CWHA는 공식 W710×H800×D422와 GLB X422×Y800×Z710의 기준축이 다르다. 제공 문서·노드 centroid·공식 정면/측면 사진을 비교한 결과 LG 로고·상태 표시·스툴을 향하는 +Z 작동 정면을 보존한다. 전체 90도 회전은 정면을 옆으로 바꾸므로 하지 않았다. handoff와 lineage manifest에 `axis_basis_review_required` 및 두 공식 사진 URL·판단 근거를 기록한다. 공식 본체 사양·제조사 설치 조건은 별도다.

## 검증

패커 RED `537b708`: 7 failed → GREEN `bf3a785`: 7 passed. 연결 검증 RED `16d6d12`: 3 failed. 후속 결합 검증은 Node 11 passed(패커 line100%, importer96% 이상), Python 추출기 6 passed/87% coverage다. 합성 ZIP의 업로드 스크립트 미실행, 경로·hash 오류 거부, dry-run 미저장, 정규 SKU↔incoming variant, 공유 파일 보존·원본 archive SHA를 확인한다.

```powershell
node --test --experimental-test-coverage tests/web/uploaded-appliance-packer.test.mjs tests/web/uploaded-appliance-importer.test.mjs
python -m pytest tests/unit/test_uploaded_appliance_extract.py -n0 --cov=appliance_extract --cov-report=term-missing
```

실제 4 ZIP SHA 검증 후 50 GLB와 508 raster 이미지만 읽어 80 SKU/80 썸네일을 stage에 구성했다. source/output SHA는 `data/models/uploaded-appliances-2026-12-07.json`에 보관한다. 정규 SKU/카탈로그·판매 상태·설치 판정·전체 모델 회귀는 ROOT 통합 검증에서 확인한다.

실제 적용: 80 SKU·50 GLB·80 썸네일, 미사용 원본 25 GLB 보관. 기존 활성 GLB **209,049,320B**, 보관으로 이동 **5,382,928B**, 그대로 유지 **203,666,392B**, 새 50개 **9,540,552B**, 최종 활성 **213,206,944B**다. 210MB는 기존 전체에 대한 예산이므로 새 자산 추가분을 분리해 ROOT에서 예산을 검토한다. Accessor/Texture dedup만으로는 77,348B 절감되었고, 내장 이미지가 총 1,496,201B여서 모두 없애더라도 기존 상한을 만족할 수 없다. 이미지 손실·단위 변경·새 양자화·기존 공유 파일 재압축으로 예산을 맞추지 않았다. 최종 자산은 검사한 FILTER 전용 출력 그대로다.

기존 웹에 포함된 MeshoptDecoder로 신규 50파일의 **1,325개 압축 bufferView**를 실제 해독했다. source/output SHA·노드명 Counter·primitive 개수·모든 variant·80개 썸네일 hash와 25개 원본 archive hash를 확인했다. 루트 GLB 295개는 index/companions의 used-set과 정확히 일치하며 WU923AWB 본체·파우셋은 원래 파일을 유지한다.
