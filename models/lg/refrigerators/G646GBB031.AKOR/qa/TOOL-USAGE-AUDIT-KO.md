# 실제 도구 사용 근거 — G646GBB031.AKOR

2026-12-02. 설치 여부나 스크립트 존재만으로 실행했다고 보고하지 않는다.
보존한 자체 원본4종의 경로·해시는 `metadata/lineage.json`에 있다.

| 도구 | 확인한 실제 작업 | 파일 근거 |
|---|---|---|
| Fusion | 기존G646.f3d를 실제 열어22바디·103이력 확인. 원본 외곽42/860mm 유지, 외함3칸을 비우고249상세를 추가해271바디 F3D/STEP 저장. 저장본 재열기, 공통 경계 비교, 폭 파라미터915mm 편집 후914mm로 원복, 이력 오류 없음 확인 | `qa/baseline-cad.json`, `qa/cad-revision.json`, `qa/fusion-reopen.json`, `source/v2/G646GBB031-v2.f3d`, `.step` |
| Blender5.3 | 기존G646.blend22개 메시 유지. 재질·금속 후벽·유리/반투명 부품·분리 계층·4문/10서랍/보존막/선반16액션 제작. 실제GLB5종 내보내기. BLEND 재열기/정점 편집 원복. 최종 GLB를 독립 재수입해 렌더·구간 검사 | `source/v2/G646GBB031-v2.blend`, `qa/baseline-blend.json`, `qa/blend-reopen.json`, `qa/current-tool-execution.json`, `qa/*-render-config.json`, `qa/visual-sweep.json` |
| Three.js0.160.0 | 실제 GLB275메시,16클립과 회전/이동,4문 제한/10서랍/제품회전·재질 인스턴스 격리 검사. 실제 브라우저32단계·5파일·임시값·설치 근거 표시 확인 | `qa/motion-regression.json`, `qa/asset-pose-check.json`, `qa/installation-regression.json`, `qa/viewer-review.json`, 저장소 `tools/modeling/viewer/g031.html` |

Fusion은 기존 로컬 Scripts 실행기에서 앱의 메인 스레드 API로 실행했다.
도면·닫힌 솔리드를 편집했으며 실물 복합 경첩의 공학적 링크를 만들거나 검증하지 않았다.
문/서랍 이동은 Blender와 웹 제어기에 있다. Fusion 내부에 애니메이션을 제작했다고 보고하지 않는다.
현재 저장본의271개 공통 부품 경계를 CAD/BLEND/GLB에서0.05mm 파일 허용치로 비교했다.
Blender 글자4개는 GLB로 메시화했으며 CAD와 비교하는 공통 솔리드 수에는 넣지 않는다.
추가 CAD 상세는 완전한 공장용 파라메트릭 설계가 아니다.

실제 로그: 저장소 `tmp/priority-20261202/g031-baseline-inspect.log`,
`g031-closed-blender.log`, `g031-full-blender.log`, `g031-full-reopen.log`,
`g031-motion-review.log`, `g031-*-render.log`.
Fusion 성공 응답·실행 로그 SHA/주요 발췌는 `qa/current-tool-execution.json`에 보존했다.
BLEND/GLB 저장 해시는 `metadata/delivery-manifest.json`과 각 QA JSON에서 확인한다.

1176개 표본은 시각화 경로와 선택한 고정 메시 표면 사이의 검사다.
의도된 실/힌지/슬라이드 접촉, 문끼리·서랍끼리, 체적 포함, 표본 사이는 검증 범위 밖이다.
제조사 경로·연속 실물 스윕·시공 승인과 구분한다. 실제 개폐 간섭은 확인 필요다.
웹에서만 추가한 기능은 절대각 제어, 내부 서랍 수납/조작 가드, 임시 라벨,
제품 루트 회전과 설치 근거 게이트다. Blender 원본에도 해당 메시·액션은 들어 있다.
현재 웹 UI 검수와 운영 설치 화면/배포는 구분한다. 운영 배포는 수행하지 않았다.
