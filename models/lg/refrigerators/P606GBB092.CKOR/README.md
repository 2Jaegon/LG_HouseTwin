<!-- junction-v5-current -->
# 현재 전달본 v5 — r160 화면 재검수 대기

현재 활성 GLB: web/P606GBB092-inspection-v5.glb. 편집 원본: models/lg/refrigerators/P606GBB092.CKOR/source/v5/P606GBB092-v5.blend. 기존 integration/motion-v4-controller.mjs 이름은 유지하며 새 parts-motion.json·공통 reference-pose.mjs와 함께 사용한다. 기존 v3/v4 원본·GLB는 보존했다. Fusion CAD는 이번에 수정하지 않았으며, Blender에서 접합부 메시·부모 계층·문/중앙 플랩 클립을 보완했다. 실제 GLB의 수치 표면 검사와 BLEND/GLB 재열기는 통과했다. **현재 v5의 실제 r160 화면 검수는 브라우저 조작 중단으로 미완료다.** 이전 QA 이미지/점수/브라우저 기록은 이전 버전의 이력이다. 내부 치수·가상 축·미확인 최대각/인출량은 추정/임시이며 실제 설치는 확인 필요다. 상세: docs/modeling/motion-self-collision-20261208/junction-v5-20261209/DEVELOPER-HANDOFF.md.

<!-- previous-junction-delivery -->
# P606GBB092.CKOR

## 방열·가구장 연동 전달본 — 2026-12-04

현재 설치 배치 기준은 `metadata/installation-layout.json`이며, 사용법은 `docs/modeling/installation-20261204/DEVELOPER-HANDOFF.md`를 따른다. 통합 뷰어는 `tools/modeling/installation/index.html?sku=P606GBB092.CKOR`. 기존 installation-policy/검사 장면은 이전 검수 근거로 보존했으며 새 후면 배치 규칙과 합산하지 않는다. 이전 GLB·CAD·BLEND는 보존했으며 현재 문 동작은 v4 보완을 따른다. 수치가 확인된 설계 간격과 실물 설치 승인·통풍 성능·문 간섭은 분리하며 후자는 확인 필요다.

## 문 동작 v4 — 2026-12-08

# 현재 문·서랍 동작 전달본 v4

web/P606GBB092-inspection-v4r2.glb + integration/motion-v4-controller.mjs + metadata/parts-motion.json을 함께 사용한다. 편집 원본은 source/v4r2/P606GBB092-v4r2.blend이며 닫힌 CAD 고정 형상은 source/v3 F3D/STEP를 보존했다. 외형 규격·재질·서랍 치수·인출량은 유지하고 문 위치/회전 클립을 보완했다. 공식 사진·연결 영상에 따른 시각화 재구성이며 실제 축·복합 경첩 법칙·미확인 최대각·레일 인출량과 설치 적합은 확인 필요다. 임시 표시각은 제조사 최대각이 아니다. 상세 근거와 검수: docs/modeling/motion-self-collision-20261208/geometry-v4/DEVELOPER-HANDOFF.md. 전체 최신 요약은 geometry-v4를 따른다.

P606 최신 편집 원본은 source/v4r2/P606GBB092-v4r2.blend다. 기존 v4도 보존했다. 상부2곳·냉동칸2곳 측벽 라이너에 표시용 내측1mm 차이를 줘 본체와 겹친 면의 줄무늬를 제거했다. 뒤판은 기존 위치를 유지했다. 실측 치수가 아니며 제품 외형·문/서랍 크기·동작은 바꾸지 않았다.
