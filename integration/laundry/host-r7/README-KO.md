# 8010 개발 편집기 · LG 세탁 R7 최소 변경 전달

기준은 실제 호스트 `cc272656` / 서비스워커 `lgb-shell-v213`이다. 이 기준에는 별도 작업의 R6 56모델·직렬 배치·조명·가전 선택·도면 경계가 이미 들어 있다. 그 작업을 중복 이식하거나 예전 `3f394da0` 파일로 되돌리지 않는다. 이 패키지는 운영 배포나 Git 병합 도구가 아니다.

## 변경 범위

- 단품 세탁기16·건조기20의 호스트용 GLB36개와 이 모델들의 index/handoff/후면 근거 기록을 갱신한다. 원바디 워시타워20개는 기존 GLB 파일명·바이트·index/handoff 값을 유지한다. 다른 가전 GLB, 제품 카탈로그, 라인업, 썸네일은 수정하지 않는다.
- 원본 Fusion/STEP/BLEND 및 canonical GLB는 이 적용기에서 쓰지 않는다. 호스트 파생 GLB는 `finish`/`glass` 재질 이름 충돌만 피하고 수동 리그용 animation clip을 제외한다. 원본 내장 사진 텍스처는 재압축하지 않으며 전부 byte hash가 동일하다. 노드·로컬행렬·재질값 및 meshopt 재디코드 좌표를 검사한다. 내부0.1mm 내보내기 비교 기준은 제조사 허용오차가 아니다.
- 기존 직렬 코드를 재사용한다. 정확한 세탁기×건조기×문서상 키트만 미리보기/적용할 수 있다. FG24EN+RD20ENER처럼 현재 놓인 미확인 짝도 후보에 명시하며 비활성으로 표시한다. 건조기 선택에서도 공식 하부 세탁기·키트를 보고 기존 세탁기를 선택할 수 있다. 임의 모델 추가·교체는 하지 않는다.
- 직렬 해제는 두 SKU/ID를 유지하며 키트·직렬 연결을 제거하고 바닥에 나란히 배치한다. 알려진 공간 위반은 저장하지 않는다. 실제 조립 치수·완성 높이·수평/지지·전원·급배수·기구 경로는 계속 확인 필요다. 15mm 간격은 시각화 추정이다.
- 문 상태는 사용자가 실제 조작할 때만 placement의 선택적 `laundry_door_state`에 저장한다. 공용 Pose/Product 스키마나 미입력/비세탁 placement에 None 키를 추가하지 않는다. GET 기본0은 응답으로만 계산하며 저장하지 않는다. 단품 두 대와 원바디 두 문의 개별 상태를 저장/재로딩한다. 문 저장은 `_rebuild`를 호출하지 않으며 룸 GLB를 재생성하거나 설치 판정을 승격하지 않는다.
- RG20GN은 정보 전용으로 모델/보유품에 유지하고 단품 구매 링크·금액 합산·혜택 요청에서 제외한다. 직렬 호환을 키트 재고나 구매 가능으로 바꾸지 않는다. 이 변경은 새 세트 결제 흐름을 추가하지 않는다.
- v217은 등록된 세탁 56 SKU만 공통 `laundry_site_unknown` 사유로 제한한다. 새 배치·이동/pose-check·zone/typed 검색·하우니의 제품 검색·기존 프로젝트 읽기·구매/배치 카드가 같은 `conditional` 또는 더 나쁜 판정과 현장 확인 사유를 재사용한다. 모델별 연결·경로·호스·바닥·전기·접근·반입·조립 실측 검증 엔진은 아직 없으므로 모두 `check`이며 핀·스캔·사용자 승인만으로 통과시키지 않는다. 명확한 공간 불가 및 공식 직렬 제외 판정을 유지한다. 판매 상태는 이 판정과 별개다.
- 프로젝트 GET의 판정 보강은 응답 사본에만 적용하며 DB 저장·룸 GLB 재생성을 호출하지 않는다. 기존 프로젝트를 읽었다는 이유로 저장하지 않는다. 이후 사용자가 명시적으로 배치를 수정/저장한 경우에만 같은 파생 사유가 해당 저장 결과에 포함된다.
- 등록 모델의 문이 양수 중간각도이거나 rig 열림 상태이면 `닫힘 검사 외형`과 `현재 문 열림 표시 범위`를 구분한다. 움직이는 AABB를 닫힘 외형과 비교한 빨간 치수 경고는 보류하며, 닫힌 상태에서는 원래 치수 비교를 유지한다. 현재 표시 AABB·추정 피벗/각도는 전체 회전 경로의 실제 간섭 통과 근거가 아니다. 다른 가전의 치수/문 제어는 유지한다.
- v218은 정확한 장착 기준·설치 완료 높이가 없는 상단 제품의 천장 판정을 보류한다. 최초 pose 판정과 직렬용 추가 여유 재검사의 추정 높이 위반을 `conditional`로 분리한다. 본체 높이 합도 공식 최소 설치 높이로 쓰지 않는다. 다리 제거·조정 여부와 상부 여유는 계속 미확인이며, 하단 단품 외형·평면·벽·공식 직렬 제외처럼 독립적으로 확인된 불가는 유지한다. 비교값과 입력 근거는 `unverified_stack_height` source에 기록한다.
- v219는 주문시트·화면 하단 합계·혜택 SKU가 같은 구매 제외 규칙을 쓴다. 기존 `Product.purchase_eligible`과 똑같이 options의 false/0/"false"/"0"만 제외하며 RG SKU를 하드코딩하지 않는다. 가격은 같은 product.price_krw를 사용하고 구매 제외 수와 가격 미확인 수를 구분한다. 혜택 요청이20개를 넘어 models:null이 되어도 서버의 기본/명시 목록 양쪽에서 같은 속성으로 제외한다. 중복·수량·unknown SKU와 기존 가구/주방 계산을 보존한다. host placement API에 없는 owned/new_purchase 필드는 새로 해석하지 않으며, home.owned의 별도 가전을 같은 SKU라는 이유로 신규 배치에서 차감하지 않는다.

## 적용 전 확인과 되돌리기

`manifest.json` 및 `SEALED.json`을 먼저 확인한다. 새 기준이 아닌 파일이나 병행 수정이 있으면 전체 사전 검사에서 중단한다. 스토리지·.env·.git은 적용 대상에 없다. 원본 `p_002` 등 기존 프로젝트를 검수용으로 바꾸지 않는다.

```powershell
python integration/laundry/host-r7/apply_host.py --target "<실제 HouseTwin 앱 폴더>" --check
python integration/laundry/host-r7/apply_host.py --target "<실제 HouseTwin 앱 폴더>" --apply --receipt "<개인 작업 폴더>/laundry-r7-application.json"
python integration/laundry/host-r7/apply_host.py --target "<같은 실제 앱 폴더>" --verify-installed
```

새 receipt 경로를 사용한다. 이 파일은 이전 호스트 코드/메타데이터의 복구본이며 Git에 올리지 않는다. 적용 중 파일이 바뀌면 이미 쓴 파일만 안전하게 복구하며 이후 병행 변경은 보존한다. 정상 적용 후에도 뒤에 바뀐 파일을 롤백으로 덮지 않는다.

`--check`는 설치 전 기준만 검사하므로 이미 설치된 호스트의 재적용을 거부한다. 설치 후에는 쓰지 않는 `--verify-installed`로49파일의 최종 해시를 검사한다.

```powershell
python integration/laundry/host-r7/apply_host.py --target "<같은 HouseTwin 앱 폴더>" --rollback --receipt "<같은 개인 receipt 경로>"
```

호스트 Python 프로세스의 재시작과 브라우저 새 캐시 확인은 별도로 한다. 작업 중인 다른 프로세스나 서비스는 임의 종료하지 않는다. 앱 버전은 `lgb-shell-v219`이다.

세탁 전용 패널의 `data-laundry-door-input` 각도 슬라이더로 단품 1문, 원바디 2문 및 공식 직렬 두 제품의 문을 개별 조작한다. 0·중간·끝 각도는 해당 rig의 시각화 범위이며 공식 최대 각도나 설치 간섭 통과 근거가 아니다. GLB가 늦게 준비되면 패널을 새로 만들지 않고 조작부만 갱신한다. 일반 가전의 문 열기/닫기 UI는 보존한다.

건조기를 선택하면 아래 세탁기·키트 후보만 표시하며, 세탁기용 위 건조기 후보가 없다는 문구를 함께 표시하지 않는다. 15 mm 추정 간격 안내는 직렬 미리보기·적용 또는 공식 조합의 현재 직렬 상태에서만 표시한다. 일반 현장 설치 확인 안내는 유지한다. 이 문구 수정은 각도 제어·문 상태 저장 코드와 별개다.

기존 프로젝트와 브라우저가 참조할 수 있는 원래 단품 GLB 36개를 삭제하지 않는다. 따라서 기존 `test_index_lists_exactly_the_lineup`의 '미참조 GLB가 없어야 한다' 조건만은 실패한다. `verify_preservation.py --target <APP> --baseline-receipt <PRIVATE_RECEIPT>`로 잔존 파일이 정확히 원본 세탁 36개이며 해시가 동일하고, 다른 모델 레코드 477개·원바디 20개가 보존되었는지 별도 검증한다. 이를 전체 원본 테스트 통과라고 보고하지 않는다.

## 별도 검수 프로젝트

새 합성 프로젝트를 Service를 통해서만 만들 수 있다. 기존 프로젝트를 읽거나 변경하지 않는다. `--all-models`는 같은 새 프로젝트에 56종을 넣는다. 생성된 개인 marker에는 검수 URL이 있으므로 Git/ZIP에 넣지 않는다.

```powershell
python integration/laundry/host-r7/seed_review_project.py --app-root "<적용한 실제 앱 폴더>" --output "<개인 작업 폴더>/r7-qa-project.json" --all-models
```

원본을 쓰지 않고 사전 확인할 때는 격리 복사본과 격리 storage를 지정한다.

```powershell
python integration/laundry/host-r7/serve_review.py --app-root "<격리 앱 복사본>" --storage "<새 격리 storage>" --port 8017
```

## 모델 재생성이 필요한 다음 작업

원본 작성자가 RAW를 동결한 뒤에만 수행한다. 기존에 설치된 gltf-transform/meshoptimizer 의존성 경로를 지정하며 설치나 네트워크 실행 코드는 없다. `--update-assets`는 canonical을 수정하지 않고 host 파생36개만 만든다.

```powershell
python integration/laundry/host-r7/apply_host.py --update-assets "<canonical laundry 저장소>" --deps "<기존 node_modules의 부모 폴더>"
python integration/laundry/host-r7/finalize_manifest.py --baseline-app "<수정 전 호스트 기준>" --canonical-root "<canonical laundry 저장소>"
```

후면 근거는 `rear_appearance`의 정확 모델 지원 문서 URL·PDF쪽·해시를 따른다. 공용 설명서 그림의 윤곽을 반영한 표시 모델이며, 후면 정밀도90점·돌출 실측·연결점 좌표·실제 재질 검증을 의미하지 않는다. `mechanical_dimensions_verified=false`, `verified_projection_mm=null`을 유지한다.

검증은 별도 기록한다: 코드/격리 테스트, 원격 자산 무결성, 실제8010 편집기 수용, 제조사/현장 설치 승인은 서로 다른 항목이다. 사용한 절차는 ECC `tdd-workflow` 및 `verification-loop`이며 최종 결과는 docs/laundry/rear-r7/host를 참조한다.
