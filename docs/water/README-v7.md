# HouseTwin 정수기 v7 개발 인계

기준은 기존 30 SKU(데스크20/빌트인8/바닥2). 이전 HouseTwin-water-30-preview.zip은 보존한다. 외관 90점 초과 및 공식 설치 완전 검증은 0/30, 실제 브라우저 검수도 0/30이다. 현재 전달본은 검수 보완 개발본이며 전체 완료본이 아니다.

## 기존 가전과의 비교

G646GBB341.AKOR의 index entry/models merge와 checklist의 sum(weight*fulfillment), 식기세척기의 size_m/origin/front/geometry_group 및 preview motion 구분, 오븐의 products catalog와 base-files/patch 방식을 확인했다. 정수기는 같은 연결 구조에 water_motion과 실물 검증 상태를 분리한다. 문·랙 규칙은 가져오지 않는다.

기존 web index의 file/source만 있던 항목에 catalog,size_m,units,up,front,origin,geometry_group,finish,water_motion,parts를 추가했다. 이전 file 경로와 GLB 노드 이름은 유지한다. 850mm는 미리보기 기본값이며 설치 기준이 아니다. 선택 설치면은 site.selected_surface={id,kind,top_y_mm,bounds_xz_mm:[minX,minZ,maxX,maxZ],evidence}로 저장한다. kind=countertop/floor, evidence=measured/site_verified/scan/unknown. 스캔만으로 설치 통과시키지 않는다.

## 기준 웹과 적용

현재 접근 가능한 개발 편집기는 sibling housetwin-redesign이다. 이 폴더는 Git 저장소가 아니므로 최신 개발 브랜치와 동일하다고 확인할 수 없다. 정확한 기준 파일 SHA256은 integration/water/base-files.json에 기록했다. 다른 브랜치에 무조건 덮어쓰지 않는다.

1. 대상 dist/js/viewer.js 및 remodel.js 해시와 base-files.json을 비교한다. 다르면 자동 적용을 중단하고 정수기 변경만 수동 재배치한다.
2. 백업/작업 브랜치를 확보하고 dist를 작업 디렉터리로 하여 각 patches/*.patch에 git apply --check를 실행한 뒤 적용한다. 전체 viewer.js/remodel.js는 이 웹 ZIP에 포함하지 않는다.
3. web/models/products/water-purifiers/*.glb 및 web/js/water-*.js를 각각 대응 dist 경로로 복사한다. catalog/water-purifiers도 복사한다.
4. index-delta.json의 models 키와 catalog-delta.json의 products를 SKU 기준으로만 병합한다. 다른 가전과 기존 인덱스를 유지한다.
5. 서버의 기존 서비스에 tools/water/water_service.py 및 판정 모듈을 연결한다. serve.py/serve_sync.py는 기존 편집기를 읽는 개발용 진입점이며 운영 배포용 서버 교체 파일이 아니다. HOUSETWIN_BASE로 기존 개발 편집기 경로를 지정한다.
6. 카탈로그 선택, 설치면 적용, 이동, 동작, 결과, 저장/새로고침과 빌트인 숨김·본체 이동을 실제 편집기에서 검수한다. 브라우저 연결 실패 때문에 본 전달본은 해당 검수를 완료 처리하지 않았다.

## 되돌리기

적용 커밋을 되돌리거나 적용 전 백업을 사용한다. patch를 역적용하기 전 git apply -R --check로 후속 변경과 충돌 여부를 확인한다. 제거 대상은 이 패키지가 추가한 정수기 SKU와 water 전용 파일뿐이다. 공유 viewer/remodel이나 전체 인덱스를 이전 버전으로 덮지 않는다.

## 원본과 재출력

원본 ZIP은 models/lg/water-purifiers/<SKU>/source의 F3D/STEP/BLEND와 생성 코드 및 부품 recipe를 보관한다. 개선된 WD325AS는 유지했다. CAD 치수 수정은 기존 F3D를 열어 수정 후 STEP을 내보내고 Blender에서 부품·재질·원점을 보존하여 GLB로 내보낸다. 생성 스크립트는 재현 참고이며 전체 모델을 재생성하라는 지시가 아니다. prepare/expand 일괄 실행은 수동 수정 메타데이터를 덮을 수 있어 피한다.

GLB m / +Y up / +Z front. 빌트인은 상부 기준점과 LowerAssembly 오프셋을 별도 관리한다. 숨김은 렌더링만 바꾸며 판정은 유지한다. 회전축이 추정인 동작은 설치 통과 근거가 아니다.

## QA와 한계

inventory-v7.json 및 PROGRESS-v7.md: SKU별 작업 구분. geometry family는 검증된 고유 형상 수가 아닌 후보 분류다. final-glb-representatives-v7.json: 실제 GLB 입력으로 생성한 5종 방향별 렌더. 점수는 미검수 항목이 있어 null 유지. dimension-audit.json과 공식 출처는 치수 기준점을 별도로 기록한다. WD325AS의 419/460mm는 본체/전체 기준이고 AHB에는 근거 없이 상속하지 않는다.

surface-tests-v7.json 및 기존 자동 검사: 코드 동작 검증. browser-qa-v7.json: 접속 차단. 실물 검증 없음. 공간 적합은 검사한 항목 범위이며 공사 허용만으로 적합으로 승격하지 않는다. 모델별 호스·필수 외장품·정비 치수 등 근거가 없는 값은 계속 확인 필요다.

## v7 confirmed code fixes

DesktopOutletPivot now moves without requiring a built-in WaterHeadPivot. Desktop instance isolation and saved-pose restoration are tested using the actual desktop node layout. Unrelated appliance groups remain untouched. Rotation controls use each contract motion range rather than two hard-coded SKU names. Surface selection is currently manual entry of the actual surface ID and measured boundaries; scene-object picking is not implemented or claimed. Packaged backend loads catalog/water-purifiers when native source folders are absent.
