# HouseTwin water v8 — 검수 진행본

기존 30종을 재사용했으며, 전체 완료 또는 외관 >90을 주장하지 않습니다.
WS511SH와 WD522MC는 기존 Fusion 원본을 실제 수정하고 STEP을 다시 열어 OBJ mm로 전달한 뒤 기존 Blender와 GLB에 반영했습니다.
WU523ACB는 CAD를 유지하고 Blender 재질만 수정했습니다. 조작부 사진 텍스처는 GLB에 내장됩니다. 사진 기반 치수·재질은 설치 규칙의 공식값이 아닙니다.

## 적용

현재 개발 파일의 해시를 integration/water/base-files.json과 비교하세요. 정수기 patches 및 index-delta/catalog-delta 키만 병합합니다. 전체 viewer.js/remodel.js/인덱스를 덮지 않습니다.
tools/water/prepare_editor_v8.py는 기존 편집기를 tmp/water-editor-v8로 복사하고 문맥·해시를 확인해 패치합니다. 변경된 원본이면 중단합니다. start_editor_v8.ps1로 격리 사본을 실행합니다.
첫 HTTP 실패를 해결한 뒤 카탈로그 → 배치면 → 인스턴스별 동작 → 설치 결과 → 저장·새로고침을 검사해야 합니다. 합성 공간을 실물 설치 승인으로 보고하지 않습니다.
빌드 식별자와 원본 해시는 editor-build-v8.json, 접속 실패는 editor-diagnostics-v8.json을 확인하세요.

## 원본과 재내보내기

원본 ZIP의 각 source 폴더에 F3D/STEP/BLEND가 있습니다. before-v8 로컬 백업과 v7 ZIP은 보존됩니다. 스크립트는 기존 파일에 적용한 수정 이력을 보존하므로 일괄 재실행하지 마세요.
CAD 변경은 fusion_refine_ws511_v8.py, fusion_refine_desktop_v8.py; Blender 변경은 blender_*_v8.py; 최종 재개방/GLB 검사는 verify_finish_v8.py를 참고합니다.
GLB는 m, +Y up, +Z front이며 기존 노드와 제어 계약을 보존합니다. 움직임과 하부 위치는 preview_only입니다.

## 되돌리기

정수기 로컬 커밋만 되돌리거나 보존한 v7 정수기 파일로 복원합니다. 다른 가전 변경을 되돌리지 마세요. 원격 푸시·병합·운영 배포는 하지 않았습니다.
