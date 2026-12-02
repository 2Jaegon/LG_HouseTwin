# D646GBB041.CKOR 실제 사용과 검수 근거

검토일2026-12-02. 입력 인수인계 폴더는 그대로 두고 `source/baseline/`에 작업 사본4개를
가져왔다. 원본 경로·SHA-256은 `metadata/lineage.json`에 있으며 원본4종은 변경하지 않았다.
다른 냉장고의 형상을 대체 원본으로 사용하지 않았다.

| 도구 | 이번 실제 작업 | 파일·실행 근거 |
|---|---|---|
| Fusion | D646 F3D를 실제 열어28개 바디·130개 이력 확인. 현재 공식 도해47/42mm 분할 보완, 기존 외함을3칸으로 비움,197개 상세 솔리드 추가.225개 바디 F3D·STEP 저장. 저장본 재열기·폭 파라미터 편집/원복 검수 | `qa/baseline-cad.json`, `qa/cad-revision.json`, `qa/fusion-reopen.json`, `source/v2/D646GBB041-v2.f3d`, `.step` |
| Blender | 기존 D646.blend의28개 메시를 유지·수정. 재질, 내부 선반/라이너/바스켓/서랍,상부2개 복합 이동 및7개 슬라이딩 노드,1단 선반과 보존막,11개 액션 제작.4개 GLB 내보내기. 저장본 재열기·정점 편집/원복, 실제 GLB 재수입 렌더/구간 검수 | `source/v2/D646GBB041-v2.blend`, `qa/blend-reopen.json`, `qa/current-tool-execution.json`, `qa/*-render-config.json`, `qa/visual-sweep.json` |
| Three.js r160 | 실제 GLB의 치수/부품/회전+이동 클립,문별 제한·서랍 연동·제품 회전 검수. 독립 뷰어와 D646 전용 설치 근거 게이트 연결 | `qa/closed-file-check.json`, `qa/motion-regression.json`, `qa/installation-regression.json`, 저장소 `tools/modeling/viewer/d646.html` |

설치 여부나 스크립트 존재만으로 실행했다고 집계하지 않았다. 실제 로그는 저장소
`tmp/priority-20261202/d646-baseline-inspect.log`, `d646-closed.log`, `d646-full.log`,
`d646-full-reopen.log`, `d646-motion-review.log`, `d646-render-*.log`에 있다.
Fusion은 기존 로컬 Scripts 실행기의 메인 스레드 작업을 사용했으며,작업 성공 응답과
저장된 원본 해시·재열기 결과로 확인했다. Blender의 실제 저장/내보내기 발췌와 로그 해시는 JSON에 보존한다.
설치된 프로그램이나 아직 실행하지 않은 브라우저 검사 코드를 실제 화면 검수와 혼동하지 않는다.
최종 화면 검수 결과는 별도 `qa/viewer-review.json`으로 기록한다.

공식914×1860×709mm와 후면 손잡이 제외698mm,상부110°,도어부911mm,도해 두께66mm를 구분한다.
현재 단독 설치 전면 도해의47mm 상부 틈새는 기존42mm 초안과 달라 수정했다.
가이드135/442/400mm는 해당 그림의 기준선에 따른 표시이며 전체 이동 경로로 승격하지 않았다.
실제 복합 경첩의 수치 경로,중칸380/하칸390mm 등의 이동량과 사진 자세는 시각화 추정이다.
공식의 안쪽 이동을 표현하는 곡선을 사용했지만 제조사 기구·실측으로 검증하지 않았다.

CAD/BLEND 공통225개 솔리드 경계를0.05mm 제작 파일 허용치로 비교한다.
Blender의4개 편집 글자는 GLB 메시로 내보내며 CAD에는 글자 형상을 추가하지 않았다.
보이는 모서리 반경·색·거칠기·투명도는 사진 재현이며 실물 계측값이 아니다.
추가 CAD 상세는 전체 치수 변경에 자동 대응하는 공장 파라메트릭 설계가 아니다.

구간 검수는 상부0..110°·주요 서랍·하칸 트레이 총966개 시각화 샘플이다.
표면 교차 검사의 제외 대상과 샘플 사이의 한계는 `qa/visual-sweep.json`에 기록했다.
연속 실물 스윕·설치 인증이 아니다.실제 문/서랍과 옆판의 간섭 결과는 **확인 필요**로 유지한다.
운영 HouseTwin 소스나 설치 화면 연결은 이 저장소에 없으므로 로컬 검수와 구분한다.
