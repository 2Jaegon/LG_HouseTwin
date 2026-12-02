# D646MEE021.CKOR 실제 도구 사용 — 2026-12-02

Fusion을 실제로 실행해 보존 원본 24바디·182이력을 이어서 수정했다.
source/v2/D646MEE021-v2.f3d와 .step을 저장했고, 저장된 F3D를 다시 열어 매개변수 편집/원복·이력 오류·공유 경계0.05mm를 확인했다.
실행은 기존 FridgeJobRunner의 native adsk 작업이며 설치 사실만으로 사용했다고 집계하지 않았다.
증거: cad-revision.json, fusion-reopen.json, current-tool-execution.json의 현재 파일 해시.

Blender5.3에서 source/baseline의 실제 BLEND를 열어 원래 메시를 유지하고 재질·속이 빈 내부·문/서랍 계층·10개 액션을 작성했다.
source/v2/D646MEE021-v2.blend와 web/D646MEE021-*.glb 5종을 실제 저장·내보냈다.
저장 BLEND 재열기·정점 편집/원복은 blend-reopen.json, 실행 로그 경로/발췌/해시는 current-tool-execution.json에 있다.
외부 썸네일 캐시 쓰기 경고는 별도이며 원본 저장·재열기와 GLB 해시는 통과했다.

Three.js r160에서는 GLB 로딩·개별 문·수납·회전·임시 라벨·설치 확인필요 게이트를 구현하고 실제 로컬 화면에서 22단계를 조작했다.
viewer-review.json이 실제 화면 검수, motion-regression.json은 별도의 파일 검수다.
닫힘·열림 비교 PNG는 실제 GLB를 새로 가져와 만든 이미지이며 *-render-config.json에 출처 해시가 있다.

시각화 메시 이동은 269개 중간 표본에서 검토했다. 전 구간 연속 증명이나 실물 간섭 검증이 아니다.
공식으로 확인되지 않은 축·경로·문별 최대각·서랍 거리와 설치 간섭은 확인 필요로 남겼다.
운영 HouseTwin 화면 연결과 배포는 수행하지 않았다.
