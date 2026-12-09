<!-- junction-v5-current -->
# 현재 전달본 v5 — r160 화면 재검수 대기

현재 활성 GLB: web/P606GBB092-inspection-v5.glb. 편집 원본: models/lg/refrigerators/P606GBB092.CKOR/source/v5/P606GBB092-v5.blend. 기존 integration/motion-v4-controller.mjs 이름은 유지하며 새 parts-motion.json·공통 reference-pose.mjs와 함께 사용한다. 기존 v3/v4 원본·GLB는 보존했다. Fusion CAD는 이번에 수정하지 않았으며, Blender에서 접합부 메시·부모 계층·문/중앙 플랩 클립을 보완했다. 실제 GLB의 수치 표면 검사와 BLEND/GLB 재열기는 통과했다. **현재 v5의 실제 r160 화면 검수는 브라우저 조작 중단으로 미완료다.** 이전 QA 이미지/점수/브라우저 기록은 이전 버전의 이력이다. 내부 치수·가상 축·미확인 최대각/인출량은 추정/임시이며 실제 설치는 확인 필요다. 상세: docs/modeling/motion-self-collision-20261208/junction-v5-20261209/DEVELOPER-HANDOFF.md.

<!-- previous-junction-delivery -->
<!-- current-motion-v4 -->
# 현재 문·서랍 동작 전달본 v4

web/P606GBB092-inspection-v4r2.glb + integration/motion-v4-controller.mjs + metadata/parts-motion.json을 함께 사용한다. 편집 원본은 source/v4r2/P606GBB092-v4r2.blend이며 닫힌 CAD 고정 형상은 source/v3 F3D/STEP를 보존했다. 외형 규격·재질·서랍 치수·인출량은 유지하고 문 위치/회전 클립을 보완했다. 공식 사진·연결 영상에 따른 시각화 재구성이며 실제 축·복합 경첩 법칙·미확인 최대각·레일 인출량과 설치 적합은 확인 필요다. 임시 표시각은 제조사 최대각이 아니다. 상세 근거와 검수: docs/modeling/motion-self-collision-20261208/geometry-v4/DEVELOPER-HANDOFF.md. 전체 최신 요약은 geometry-v4를 따른다.

P606 최신 편집 원본은 source/v4r2/P606GBB092-v4r2.blend다. 기존 v4도 보존했다. 상부2곳·냉동칸2곳 측벽 라이너에 표시용 내측1mm 차이를 줘 본체와 겹친 면의 줄무늬를 제거했다. 뒤판은 기존 위치를 유지했다. 실측 치수가 아니며 제품 외형·문/서랍 크기·동작은 바꾸지 않았다.

<!-- previous-motion-delivery -->
# P606GBB092.CKOR

보존한 catalogue 원본에서 이어서 수정한 Fit & Max 냉장고입니다.
`source/baseline`은 변경하지 않았고, 수정 가능한 F3D·STEP·BLEND는 `source/v2`,
실제 GLB5종은 `web`에 있습니다. 공식 P606 설명서와 제품 스펙으로
914×1,863×709mm를 확인했습니다. 공유 P616 그림의1,860mm는 적용하지 않았습니다.

문2개, 직선 하부 서랍2개, 상부 내부 서랍4개, 별도 냉동 트레이와 접이식 선반을
구분합니다. 상부문 최대110°는 공식값입니다. 모든 서랍 인출량·경첩 내부 경로는
재현 추정값이며 UI와 메타데이터에 임시 제한으로 표시합니다.

개발자는 `integration/README-KO.md`에서 제어·회전·인스턴스 수명 규약을
확인하세요. 로컬 r160 검수 뷰어는 `tools/modeling/viewer/p606.html`입니다.
공식 자료의 모델 적용 판단은 `references/REVIEW-KO.md`와 `references/sources.json`,
실제 완료 여부는 `qa/delivery-audit.json`과 `metadata/delivery-manifest.json`에 기록합니다.

시각 점수는 수정 전에 고정한32개 항목의 공식 자료 재현 검수입니다.
실물 정확도 백분율이나 비공개 기구 치수의 검증 수치가 아닙니다.
제조사 미공개값은 시각 WIP와 분리해 미확인 항목으로 유지합니다.
향후 모델 작업도 중간 WIP에서 멈추지 않고 같은 요청 안에서 수정·검수·전달 정리까지
진행하며, 의미 있는 단계별 커밋·푸시를 남깁니다.

<!-- delivery-status -->
형상·재질 보완과 원본/GLB 검증은 완료했습니다. 브라우저 제어 연결 오류로 실제 r160 전체 조작 검수는 미완료이며 최종 전달 승인을 보류합니다. qa/browser-blocker.json의 남은 검수를 연결 복구 후 진행해야 합니다.
<!-- /delivery-status -->

## 최신 추가 공간 검수 — inspection-v1

최신 원본은 source/v3, 최신 가동 파일과 설치/공간 검사 계약은 metadata/delivery-manifest.json 및 integration/INSPECTION-KO.md를 읽는다. 이전 버전은 보존했다. 이번 추가 검수와 실물 설치/운영 연결을 구분한다.
