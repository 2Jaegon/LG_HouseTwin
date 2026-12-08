# HouseTwin 광파오븐22종 · 추가 설치 조건 적용 갱신본

2026-12-04. 이전20종과 B2B 워밍드로어 조합2종을 모두 포함한다. 이번 변경은 설치 판정·추천·현장값 UI이며 기존66개 모델 파일은 바이트를 유지했다. 이전 외관·문·서랍 보고서는 이력으로 남긴다. 현재 설치 판정은 이 문서와 docs/ovens-conditions 보고서를 우선한다.

일반형14종은 좌100 / 우100 / 후면100 / 상부200 mm, 지지면850 mm 이상을 적용한다. 빌트인8종은 정확 SKU 설명서의30개 전체 설치 구성 중 해당 구성을 선택한다. 빌트인 장 후면 통로는 일반 상부45 / 하부10 / SKS50 mm이며 제품 뒷면 이격과 구분한다. 개별 좌우 최소값이 없는 경우 null/미확인으로 유지하고 실제 장 개구·삽입 본체·전면 테두리를 검사한다. 하부 절개 대안20×540 mm는 치수와 열린 통로를 확인한 때만 조건부로 적용한다.

‘도면상 충족’은 현재 모델과 입력 자료의 공간 검사 결과다. 받침·전원·실제 통풍 연결·반입·실물 개폐를 확인하기 전 전체 설치는 확인 필요다. 공식 문 축·최대각·축 이동량·열린 문 돌출과 서랍 인출량은 미확인이다. 문90°/서랍200 mm는 시각화 미리보기다. 실물 설치 확정0건이다. D 조합575 대508+21, SKS471 대559의 깊이 기준면 차이도 확인 필요다. SKS+LZ8811G는 공간 기준만 제공하며 LZ 별도 형상은 이번 제작 범위가 아니다.

웹 ZIP은 GLB22개와 설치 판정·추천 UI·검수 기록이다. 편집 원본 ZIP은 F3D11/STEP11/BLEND22개와 같은 코드·검수 기록이다. 두 ZIP을 같은 새 폴더에 풀면 편집과 웹 재내보내기를 이어갈 수 있다. Fusion은 기준 외형 설계, 최종 외관은 BLEND 기준이다. 단위·재내보내기 방법은 이전 docs/ovens와 docs/ovens-b2b 기록을 참고한다. 제조사 원본 CAD가 아니다.

## 추가 설치 조건

항목별 공간 충족·추가 작업 필요·현재 조건 불가·확인 필요와 비교값/사유/실측 지점/선행 작업/입력 근거를 반환한다. 공사 허용은 실제 완료와 분리한다. 일반/빌트인 허용, 흡배기 경로, 몰딩·걸레받이, 실측 문 전체 경로/트레이, 선반 내하중·내열, 전원·회로·동시 사용, 정비·반입을 보강했다. 인덕션은 정확한 두 모델의 검토된 공식 규칙이 필요하다. 현재 등록된 정확 조합0개이며 같은 브랜드 자동 호환을 금지한다.

개발자-인계.md와 examples/ovens-conditions의 규칙 형식·미확인 조합 예제를 제공한다. 다른 담당 가전 파일은 수정하지 않는다. 실제 현장 승인0건, 공식 개폐 수치 확인0건이며 이번 외관 정확도 재검증은 수행하지 않았다. 스캔 숫자만으로 회로·전압·하중·내열 등급·환기 연결을 확정하지 않는다.

## 로컬 적용

기존 냉장고·식기세척기가 연결된 housetwin-redesign 개발 체크아웃과 .venv-local이 필요하다. 독립 운영 서버 전체 배포본은 아니다. 전달 ZIP을 새 폴더에 풀고 그 폴더에서 실행한다.

```powershell
$env:HOUSETWIN_BASE = 'C:\작업경로\housetwin-redesign'
$env:HOUSETWIN_OVEN_INTEGRATION = 'integration/ovens-conditions'
$env:HOUSETWIN_OVEN_PORT = '4198'
$env:HOUSETWIN_OVEN_PROJECT = 'local-oven-conditions-qa'
$env:HOUSETWIN_OVEN_STORAGE = Join-Path (Get-Location) 'tmp/oven-conditions-editor-data'
python -X utf8 tools/ovens/setup_editor.py
& "$env:HOUSETWIN_BASE\.venv-local\Scripts\python.exe" -u -B tools/ovens/serve.py
```

접속: http://127.0.0.1:4198/#/c/local-oven-conditions-qa

설정 후 setup은 기존 파일을 읽어 전달본 integration/ovens-conditions/overlay만 만든다. 대상22개 키만 갱신하고 다른 카탈로그 키는 보존한다. 원래 코드·카탈로그·DB를 덮어쓰지 않는다. 코드 앵커가 다르면 중단한다. 저장은 전달본tmp 하위에만 한다. 되돌릴 때 해당 콘솔에서 Ctrl+C로4198 서버를 중지한다. 다른 기존 서버는 중지하지 않는다. 이번 작업은 푸시·병합·운영 배포하지 않았다.

## 현장값 입력과 검수

추천창에서 정확 SKU·설치 구성을 선택한 뒤 전체 주방 또는 벽 한 면을 추천한다. 선택 패널에서는 설치 대상 장, 현재 개구 위치, 전 구간 개구 치수와 출처를 확인한다. 가구 외형 박스만으로 내부 공간을 자동 인정하지 않는다. 이동·회전·높이 변경 또는 대상 장 변경 후 현장값은 보존하되 재확인한다. 재저장은 현재 위치에 해당하는 관측을 확인했다는 의미이므로 실제 현장을 확인한 뒤 실행한다.

현재 실제 UI 검수는22종·30구성의 가이드/추천/적용/저장복원/하우니와 추가 조건 UI6묶음이다. 백엔드 전체 주방·벽22종×2=44건, 추가 경계·미확인15묶음, 기존 공간 회귀를 수행했다. 모두 합성 도면이며 실제 현장·외관 정확도 검증과 별도다. 현재는 모델 파일66개 보존을 검사한다. 이전 보고서·전달본은 이력으로 유지한다.

```powershell
& "$env:HOUSETWIN_BASE\.venv-local\Scripts\python.exe" -u -B tools/ovens_conditions/test_space.py
& "$env:HOUSETWIN_BASE\.venv-local\Scripts\python.exe" -u -B tools/ovens_conditions/test_regression.py
node tools/ovens_conditions/browser_guides.cjs
```

장 개구 UI 검수는 fixtures.py로 별도 합성 프로젝트를 준비한 뒤 browser_boundaries.cjs를 실행한다. 브라우저 검수 도구는 해당 QA 프로젝트의 배치만 지우고 다시 만든다. 개인 도면 ID로 바꾸어 실행하지 않는다. 설치된 Edge/Playwright 경로는 검수 환경 기준이므로 다른 PC에서 조정한다. prepare_rules.py는 공식 원문을 다시 확보해 근거를 재검토할 때 사용한다. 전달본에서 무조건 재실행하는 초기화 도구가 아니다.

공식 원문 전체 HTML·PDF는 ZIP에 재배포하지 않는다. guide-audit.json에 정확 SKU·공식 URL·버전·페이지·원문 SHA256을 기록했다. 일반형은 정확 SKU 공식 제품의 설치환경, 빌트인은 표지에 해당 SKU가 있는 설명서 설치도를 확인했다. MZO38EBT·MZL94HBT도 각자의 설명서로 적용 범위를 확인했다.

검수 보고서는 추가설치조건-검수보고서.pdf 및 동일 내용 HTML이다. 파일별 SHA256-MANIFEST.json과 외부 SHA256SUMS.txt, delivery-tests.json으로 두 ZIP의 무결성·동시 추출·적용·다른 제품 보존을 확인한다. 기존20종/B2B ZIP은 변경하지 않았다.
