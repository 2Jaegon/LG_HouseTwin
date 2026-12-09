<!-- junction-v5-current -->
# 현재 전달본 v5 — r160 화면 재검수 대기

현재 활성 GLB: web/M876GBB582-inspection-v5.glb. 편집 원본: models/lg/refrigerators/M876GBB582.AKOR/source/v5/M876GBB582-v5.blend. 기존 integration/motion-v4-controller.mjs 이름은 유지하며 새 parts-motion.json·공통 reference-pose.mjs와 함께 사용한다. 기존 v3/v4 원본·GLB는 보존했다. Fusion CAD는 이번에 수정하지 않았으며, Blender에서 접합부 메시·부모 계층·문/중앙 플랩 클립을 보완했다. 실제 GLB의 수치 표면 검사와 BLEND/GLB 재열기는 통과했다. **현재 v5의 실제 r160 화면 검수는 브라우저 조작 중단으로 미완료다.** 이전 QA 이미지/점수/브라우저 기록은 이전 버전의 이력이다. 내부 치수·가상 축·미확인 최대각/인출량은 추정/임시이며 실제 설치는 확인 필요다. 상세: docs/modeling/motion-self-collision-20261208/junction-v5-20261209/DEVELOPER-HANDOFF.md.

<!-- previous-junction-delivery -->
<!-- current-motion-v4 -->
# 현재 문·서랍 동작 전달본 v4

web/M876GBB582-inspection-v4.glb + integration/motion-v4-controller.mjs + metadata/parts-motion.json을 함께 사용한다. 편집 원본은 source/v4/M876GBB582-v4.blend이며 닫힌 CAD 고정 형상은 source/v3 F3D/STEP를 보존했다. 외형 규격·재질·서랍 치수·인출량은 유지하고 문 위치/회전 클립을 보완했다. 공식 사진·연결 영상에 따른 시각화 재구성이며 실제 축·복합 경첩 법칙·미확인 최대각·레일 인출량과 설치 적합은 확인 필요다. 임시 표시각은 제조사 최대각이 아니다. 상세 근거와 검수: docs/modeling/motion-self-collision-20261208/geometry-v4/DEVELOPER-HANDOFF.md. 전체 최신 요약은 geometry-v4를 따른다.

<!-- previous-motion-delivery -->
# M876GBB582.AKOR 전달본

공식 LG 제품 사진·설명서를 대조해 기존 b125 원본을 수정했습니다.
닫힘91.25/100, 열림90.625/100은 고정32항목 재현 검수 점수입니다.
실물 계측 정확도 백분율이 아닙니다.

- 개발 연결: [integration/README-KO.md](integration/README-KO.md)
- 파일·SHA 기준: [metadata/delivery-manifest.json](metadata/delivery-manifest.json)
- 각도·부품·계층: [metadata/parts-motion.json](metadata/parts-motion.json)
- 미확인 사항: [metadata/unconfirmed.json](metadata/unconfirmed.json)
- 검수표: [qa/checklist.json](qa/checklist.json)
- 실제 r160 검수: [qa/viewer-review.json](qa/viewer-review.json)
- 공식 출처: [references/sources.json](references/sources.json)

`web/`의 개폐형·닫힘·열림·오른쪽 매직 열림 GLB는 외부 텍스처 없이
사용합니다. GLB 단위m, Y-up, +Z전면, 바닥 중앙, 배율1입니다.
CAD는mm Z-up/-Y전면, BLEND는m Z-up/-Y전면입니다.

냉장문 최대135°만 공식값입니다. 냉동문135°와 매직문110°는 임시 제한이며
숨은 축·경첩 경로·서랍 인출량·감속은 사진 재현용 추정입니다.
프리스탠딩 제품이며 G646 Fit&Max 경로를 사용하지 않았습니다.

편집 원본은 `source/v2/`의 F3D·STEP·BLEND입니다. 427개 공통 부품의
CAD/BLEND/GLB 경계를 대조했고, BLEND의 글자6개·재질·작은 시각용
모서리 bevel·가동 계층은 CAD와 구분해 기록했습니다.

저장소 또는 별도 전달 ZIP의 루트에서 아래 명령으로 독립 검수 화면을 엽니다.

```powershell
python tools/modeling/serve_viewer.py --port 8767
```

`http://127.0.0.1:8767/tools/modeling/viewer/m876.html`에서 여섯 문,
두 매직문, 서랍, 제품 회전과 마우스 자유회전을 확인할 수 있습니다.
기존 서비스에는 배포하지 않았습니다.

## 최신 추가 공간 검수 — inspection-v1

최신 원본은 source/v3, 최신 가동 파일과 설치/공간 검사 계약은 metadata/delivery-manifest.json 및 integration/INSPECTION-KO.md를 읽는다. 이전 버전은 보존했다. 이번 추가 검수와 실물 설치/운영 연결을 구분한다.
