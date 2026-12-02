# T876MEE1H1.CKOR 도구 사용·근거 검토

검토일 2026-12-02. 기존 기준 버전은 `1e137b5c73ec59e4df7d9f245e74bdcd4fc2a1c4`이다.
이번 작업은 해당 모델만 대상으로 하며, 기존 F3D·STEP·BLEND·GLB를 재생성하지 않는다.
7개 파일의 실제 크기·SHA-256은 `qa/tool-usage-audit.json`에 기록했다.

| 도구 | 기존 작업에서 확인한 실제 사용 | 확인 근거 (모델 폴더 기준) |
|---|---|---|
| Fusion | 기존 원본 38개 바디·182개 이력에서 외함을 비우고 상세 솔리드 추가. 276개 바디 F3D 저장·STEP 내보내기. 저장본 재열기와 파라미터 편집·복구 검수 | `qa/cad-revision.json`, `qa/fusion-reopen.json`, `source/v2/T876MEE1H1-v2.f3d`, 같은 폴더의 `.step` |
| Blender | 재질, 문 5개·서랍 8개 분리/계층, 접이 선반, 글자, 16개 액션, GLB 4종 내보내기. 저장 BLEND 재열기와 정점 편집·복구 확인 | `source/v2/T876MEE1H1-v2.blend`, `qa/blend-reopen.json`, `qa/prior-execution-excerpts.json` |
| Three.js r160 | 실제 GLB 읽기, 문별 절대각/반복 입력 제한, 서랍 수납 연동, 매직스페이스 부모 관계, 제품 회전·카메라·조명·재질 인스턴스 관리 | `qa/motion-regression.json`, `integration/t876-controller.mjs`, 저장소 `tools/modeling/viewer/t876.html` |

Blender의 기존 실행 로그는 저장소 `tmp/priority-20261202/t876-full.log`에 있다.
`Saved as "T876MEE1H1-v2.blend"`, `T876_SAVED full_photo_reconstruction 276 5`,
GLB 내보내기 완료 문구가 실제로 있으며, 원래 로그 경로·해시·해당 발췌를 JSON으로 보존했다.
원본 재열기 로그 `t876-full-reopen.log`, 실제 GLB 재수입 렌더 로그
`t876-render-open.log`도 같은 방식으로 기록했다. 단순 설치 여부나 스크립트 존재만을 사용 근거로 삼지 않았다.

이번 수정에서는 Fusion을 다시 실행해 형상을 변경하지 않는다. Blender는 기존 BLEND의
재열기 검수와, 실제 interactive GLB 재수입 후 동일 상면 렌더·구간 샘플 검수에 사용한다.
재질·문 분리·애니메이션을 이번에 다시 제작하거나 GLB를 다시 내보냈다고 보고하지 않는다.
이번 실행 결과는 `qa/top-motion-review.json`, `qa/visual-sweep.json` 및 실제 실행 로그에 남긴다.
Three.js 수정은 근거 표시·고정 상면·T876 전용 설치 근거 게이트에 한정한다.

공식값은 프리스탠딩 4도어, 폭×높이×깊이 914×1,787×918mm, **상부 냉장문 최대 135°**이다.
냉동문 임시 135°와 매직스페이스 임시 110°는 별도의 시각화 제한이며 공식값이 아니다.
모든 피벗·문 두께·경로·서랍 이동량의 실물 검증은 미확인이다.
공식 스펙·실측(확인된 항목 없음)·유사 모델 참고·시각화 추정은
`metadata/evidence-ledger.json`에서 분리한다.

관련 T876MEE012의 MFL71401547 20쪽 G1293/H1667은 참고용으로만 보존한다.
해당 모델 지원에 연결된 MFL71401557도 공용 도해이므로 그 G/H를 힌지 실측값으로 승격하지 않는다.
같은 모델코드로 된 기존 파일과 계약 문서는 확인했지만, 검토 범위에서 제조사 경첩 평면도나 실측 영상은 찾지 못했다.
검색 범위와 한계는 `qa/model-specific-source-search.json`에 기록했다.

실제 설치에는 T876MEE1H1.CKOR 상부 냉장문 개폐 평면도 또는 실물 상면 영상,
본체 측면 기준 문·손잡이 최대 돌출량이 필요하다. 네 장면이나 촘촘한 샘플 검수는
연속 구간 전체의 실물 간섭 검증을 대체하지 않는다. 설치 개폐 결과는 **확인 필요**로 유지한다.
운영 HouseTwin의 코드·설치 판정 연결은 이 저장소에 없으므로 로컬 모듈·뷰어와 구분해 보고한다.
