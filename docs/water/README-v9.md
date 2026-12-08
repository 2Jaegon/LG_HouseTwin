# HouseTwin 정수기 v9 — 부분 검수 진행본

30종 원본을 유지하고 WU923ACB만 추가 수정했습니다. 30종 완료본 또는 외관 90점 초과 승인본이 아닙니다.
v8 변경에 더해 세척수 암·칼라·금속 노즐 4부품을 Fusion에서 바꾸고 STEP 재가져오기 후 기존 Blender 가동부에 연결했습니다. 사진 추정 치수는 설치 규칙으로 승격하지 않았습니다.

## 적용 및 검수
현재 개발 편집기의 파일 해시를 integration/water/base-files.json과 대조하고 patches의 정수기 변경과 index-delta/catalog-delta 키만 병합합니다. 전체 viewer.js/remodel.js/index를 덮지 마세요.
GLB는 m, Y-up, +Z 정면. WaterHeadPivot·WashHeadPivot·LowerAssembly·FixedAssembly를 유지합니다. 피벗은 미리보기이며 실물 간섭 적합 근거가 아닙니다.
격리 편집기는 기존 v8 빌드 사본이며 변경 GLB와 카탈로그만 갱신했습니다. 2026-12-08 재시도도 접속 단계에서 실패했습니다. 자동 테스트 통과는 실제 브라우저 검수가 아닙니다.

## 원본 재출력
Fusion에서 기존 F3D를 열어 수정하고 STEP을 내보냅니다. fusion_dual_v9.py는 한 번 수행한 수정 이력이므로 중복 실행하지 마세요. before-v9에는 복구 원본이 있습니다(이전 v8 ZIP에도 보존).
Blender 부품 교체는 재가져온 STEP에서 생성한 v9-*.obj를 사용했습니다. blender_dual_v9.py와 native-reopen-v9.json을 참고하세요. 반복 수정 시 최신 BLEND를 기준으로 작업하고 조작 노드 및 packed texture를 보존합니다.

## 되돌리기
WU923ACB의 v8 파일과 메타데이터로만 되돌리거나 정수기 전용 커밋을 되돌립니다. 다른 가전 변경은 포함하지 않습니다. 원격 푸시·병합·운영 배포는 하지 않았습니다.
외관 점수, 미공개 설치 치수, 실제 UI 검수는 PROGRESS-v9.md와 appearance-review-v9.json에 분리했습니다.
