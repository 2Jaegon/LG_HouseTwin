# HouseTwin 정수기 냉장고 기준 수정 묶음
이 전달본은 검수 완료품 선언이 아닌 실제 수정 파일과 검수 기록입니다.
원본 ZIP은 4종 F3D/STEP/BLEND, 웹 ZIP은 4종 GLB와 해당 SKU 변경분만 포함합니다. 기존 30종 전달본 위에 적용하세요.
index-delta.json과 catalog-delta.json의 해당 SKU만 키 기준으로 병합하세요. GLB는 index file 경로에 복사하고 기존 파일/메타데이터 해시를 백업하세요. 전체 viewer.js/remodel.js/index 덮어쓰기 금지.
기존 v9 정수기 제어기와 서비스가 전제입니다. WU923ACB 설치 규칙 수정은 포함된 installation-review.patch를 기준 파일 해시와 비교해 적용하고 sink_mounting.py를 추가하세요. 다른 개발 변경과 충돌하면 수동 병합하세요.
검증: python -m unittest discover -s tools/water -p "test_*.py" 및 node tools/water/test_motion.mjs. 개발 편집기에서 배치/두 인스턴스 제어/하부 이동·숨김/판정/저장복원을 별도로 검사하세요.
되돌리기: 이번 4종 GLB와 해당 SKU JSON 항목, 적용한 규칙 패치만 백업으로 복원하세요.
재출력: 기존 F3D를 Fusion에서 열어 STEP으로 내보내고 재열기 검사 후 Blender에 부품을 전달합니다. 포함 스크립트는 작업 폴더 구조에 종속되므로 경로를 확인하세요. Blender 5.3에서 원본을 열고 meter/Y-up/extras 설정으로 GLB를 출력하세요. 인쇄만 바꾸면 Fusion 재생성 불필요.
미검증 작은 부품·회전축·후면 치수는 실제 설치 간섭 통과 근거로 사용하지 마세요.
