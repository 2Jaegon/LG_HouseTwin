<!-- junction-v5-current -->
# 현재 전달본 v5 — r160 화면 재검수 대기

현재 활성 GLB: web/P606GBB092-inspection-v5.glb. 편집 원본: models/lg/refrigerators/P606GBB092.CKOR/source/v5/P606GBB092-v5.blend. 기존 integration/motion-v4-controller.mjs 이름은 유지하며 새 parts-motion.json·공통 reference-pose.mjs와 함께 사용한다. 기존 v3/v4 원본·GLB는 보존했다. Fusion CAD는 이번에 수정하지 않았으며, Blender에서 접합부 메시·부모 계층·문/중앙 플랩 클립을 보완했다. 실제 GLB의 수치 표면 검사와 BLEND/GLB 재열기는 통과했다. **현재 v5의 실제 r160 화면 검수는 브라우저 조작 중단으로 미완료다.** 이전 QA 이미지/점수/브라우저 기록은 이전 버전의 이력이다. 내부 치수·가상 축·미확인 최대각/인출량은 추정/임시이며 실제 설치는 확인 필요다. 상세: docs/modeling/motion-self-collision-20261208/junction-v5-20261209/DEVELOPER-HANDOFF.md.

<!-- previous-junction-delivery -->
<!-- current-motion-v4 -->
# 현재 문·서랍 동작 전달본 v4

web/P606GBB092-inspection-v4r2.glb + integration/motion-v4-controller.mjs + metadata/parts-motion.json을 함께 사용한다. 편집 원본은 source/v4r2/P606GBB092-v4r2.blend이며 닫힌 CAD 고정 형상은 source/v3 F3D/STEP를 보존했다. 외형 규격·재질·서랍 치수·인출량은 유지하고 문 위치/회전 클립을 보완했다. 공식 사진·연결 영상에 따른 시각화 재구성이며 실제 축·복합 경첩 법칙·미확인 최대각·레일 인출량과 설치 적합은 확인 필요다. 임시 표시각은 제조사 최대각이 아니다. 상세 근거와 검수: docs/modeling/motion-self-collision-20261208/geometry-v4/DEVELOPER-HANDOFF.md. 전체 최신 요약은 geometry-v4를 따른다.

P606 최신 편집 원본은 source/v4r2/P606GBB092-v4r2.blend다. 기존 v4도 보존했다. 상부2곳·냉동칸2곳 측벽 라이너에 표시용 내측1mm 차이를 줘 본체와 겹친 면의 줄무늬를 제거했다. 뒤판은 기존 위치를 유지했다. 실측 치수가 아니며 제품 외형·문/서랍 크기·동작은 바꾸지 않았다.

<!-- previous-motion-delivery -->
# P606GBB092.CKOR 추가 공간·개폐 검수 전달

최신 편집 원본은 source/v3, 최신 가동 GLB는 web/P606GBB092-inspection.glb다. 기존 v2와 이전 GLB는 저장소에서 보존했다.
닫힘·열림 정적 GLB는 같은 형상을 유지한다. 이번 추가 검수의 기준은 metadata/delivery-manifest.json과 inspection-contract.json이다.
이전 전달 문서의 경로나 점수와 충돌하면 이 최신 개정과 qa/inspection-v1 기록을 읽는다.

GLB는 m/Y-up/+Z 전면/바닥 중앙/배율1이다. CAD는mm/Z-up/-Y 전면, BLEND는m/Z-up/-Y 전면이다.
본체 앞면·닫힌 문 앞면·손잡이 끝은 inspection-contract.datums에 분리했다. 이 면들은 실제 재현 메시의 기준면이며 실물 계측면이 아니다.
장 뒤 기준·안쪽 유효 치수·측판 앞끝·마감 앞선·인접 벽 앞끝은 inspection-scenes.json에서 독립 입력이다.
돌출은 현재 제품 전면 방향으로 계산하며 양수=앞으로, 손잡이 끝과 문 앞면 돌출은 별도다.
공식914/도면911 등의 기준 차이를 맞추려고 모델을 줄이지 않았다. 기준면 대응 미확정은 계속 확인 필요다.

기존 제어기 p606-controller.mjs의 createP606Controller를 그대로 사용한다. source/runtime의 경로를 배포 루트에 맞게 옮기되 모듈 의존성을 함께 보존한다.
tools/modeling/viewer/inspection-adapter.mjs는 기존 모델별 제어기를 공통 검사 인터페이스에 연결한다.
검사는 화면과 동일한 노드/부모/닫힘 변환을 움직인다. 문은 절대각이고 외측 매직문은 부모 기준 상대각이다.
원본 템플릿을 두 번 clone(true)하고 각 인스턴스에 별도 제어기를 연결한다. 애니메이션 Mixer와 제어기를 같은 노드에 동시에 쓰지 않는다.
제거 시 controller.dispose()를 호출하고, 두 인스턴스가 모두 해제된 뒤 공유 geometry/texture의 호스트 수명을 정리한다.

inspection-shapes.json은 실제 GLB 각 메시의 로컬 경계 상자다. 메시 생략은 없지만 곡면·속 빈 부분은 상자가 과포함한다.
inspection-engine.mjs는 기존 시각화 법칙의 변위 상한으로 구간 전체를 감싸는 보수적 검사를 수행한다.
중간점 상자를 L×구간길이/2만큼 확장한다. 기본2mm는 수치 세분화 목표이며 제조/집 공차가 아니다.
독립 문, 본체 문 동시, 본체+외측 동시, 서랍, 적용 선반/트레이 및 두 제품 동시 경로를 별도로 다룬다.
검사 상자 중첩은 근사 후보이며 실물 설치 불가가 아니다. 미검출도 재현 경로/명시 장애물 범위의 결과다.
모든 독립 관절의 무한한 조합이나 실물 숨은 경로를 증명하지 않는다. 모델별 결과의 scope/limitations를 그대로 표시한다.

assessSpatial(contract,policy,input,preview)는 공개 조건 비교와 근사 검사를 실물 설치 승인에서 분리한다.
충족/met · 미충족/not_met · 미확인/needs_verification · 해당 없음/not_applicable를 사용한다.
필수 미확인은 최종 적합으로 바뀌지 않으며, 임의 factoryVerified 플래그로 승인하지 않는다.
같은 SKU·설치 프로필·기준면과 출처 있는 입력 구간이 있어야 공식 간격을 비교한다. 다른 프로필을 합쳐 작은 값을 고르지 않는다.
공차는 근거가 없으면 null이다. 전원·급수·방열·반입·수평·관리·키트·현장 확인은 독립 항목이며 자료/실측이 없으면 확인 필요다.
공간 입력 계약은 docs/modeling/space-input.schema.json과 space-input-topics.json이다. 샘플 장면을 고객 실측/기사 확인으로 표시하지 않는다.
플러그·걸레받이·보강재는 위치가 있는 장애물이며, 제품 깊이/후면 여유와 무조건 합산하지 않는다.

위치·방향·제품/SKU·장/벽/이웃·키트·규칙·GLB/동작/검사 형상 버전이 바뀌면 이전 결과를 폐기하고 재계산한다.
requestKey는 현재 계약·프로필·전체 공간 입력을 묶는다. 파일 해시 검증과 갱신 책임도 호스트에 연결해야 한다.
새 PC의 줄바꿈 차이는 JSON 의미 해시와 제어기 LF 정규화 해시로 검증한다. GLB와 원본은 실제 바이너리 해시를 사용한다.
로컬 검수: python tools/modeling/serve_viewer.py --port 8769
http://127.0.0.1:8769/tools/modeling/viewer/inspection.html?sku=P606GBB092.CKOR

기존 형상 검수 점수: 닫힘90.625/열림90.625. 실물 정확도 백분율이 아니다.
이번 실제 r160 화면 검수27단계와 두 복제본 독립 동작,12개 수치 회귀는 QA에 구분해 기록했다.
공식 미확인 문 한계각·축·경로·문 두께·서랍 인출/분리·최대 돌출 및 기준면 차이는 확인 필요로 남긴다.
운영 HouseTwin 추천/구매/카탈로그/서버 판정은 수정하지 않았다. 운영 연결·웹 등록·배포·현장 검증은 별도이며 완료로 표시하지 않는다.
