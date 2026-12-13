# 실제 주방 설계 종단간 개선

기준: b519ea5. 사용자 요청(2026-12-07)의 일곱 요구사항을 구현한다. 원본 클론의 환경 파일·집 데이터·미커밋 변경은 그대로 두고, 독립 작업트리에서 개발한 뒤 jiyeonson-app에 통합한다. 원격 PR #6/#28/#8과 겹치는 파일은 이번 로컬 변경 범위로 기록하고 원격 게시·배포는 별도 작업으로 둔다.

## 불변 조건

- UI → FastAPI → Service → 순수 규칙 계산 → 실제 scene_state 미리보기 → 최신 조건 재검증 후 적용을 연결한다.
- 판단·점수·배치·모델 수량은 코드가 계산한다. 모델의 실제 크기와 원본 Room의 벽·문·창은 변형하지 않는다.
- 선택한 한 주방 영역만 사용한다. 실제 벽과 열린 영역 경계는 구분한다. 영역 밖·문·창·기둥·유지 가구 침범을 거절한다.
- 설치불가가 미관·수납·공사 의향으로 통과하지 않는다. 미확인 조건은 확인 필요로 남긴다.
- 공식 SKU별 제조사 기준, HouseTwin의 설계 기본값, 디자인 참고 자료를 별도로 표시한다.
- 실제 키는 테스트 프로세스에서 빈 값으로 시작한다. 환경 파일을 출력·커밋·작업트리로 복사하지 않는다.

## 인터페이스 계약

`POST /api/projects/{pid}/assembly/plans`

- `scope=kitchen`: `zone_id`로 한 영역을 고르며 `wall_id`는 생략할 수 있다. 영역 선택 후 빈 `skus`는 벽/기존 가구/설비 선택 문맥을 반환한다. 여러 영역을 암묵적으로 합치지 않는다.
- `scope=wall`: `wall_id`, `wall_range_mm:[start,end]`를 사용한다. 범위는 정규 벽면의 사용 가능한 s 좌표(mm)이며 해당 구간을 넘지 않는다.
- `skus`는 중복을 보존하는 배열이다. 정상 후보는 선택한 모델의 다중집합과 일치해야 한다. 지원할 수 없는 수량/종류는 사유·부족 길이를 명시하고 전체 선택 안으로 적용하지 않는다.
- `island_functions`: `storage|sink|cooktop|mixed` 목록(생략하면 모두 검토). `island_seating`: 0..6.
- 후보 spec에 `zone_id`, `requested_skus`, `wall_range_mm`, `island_function`, `island_seating`을 보존한다. `island` 기존 boolean은 유지한다. 배치 치수와 판정은 서버가 다시 계산한다.
- 응답은 기존 필드와 함께 `assessment:{installation,movement,aesthetics,rank_key,construction_review}`, `can_preview`, `can_apply`, `rejected`를 제공한다. 설치 상태는 `pass|check|blocked`이며 설치 승인이 아닌 계산 상태다.
- 문맥 응답은 `selected_zone:{zone_id,name,polygon_m,width_mm,depth_mm}`, `wall_options:[{wall_id,length_mm,ranges_mm}]`, `items`를 제공한다. 기존 가구는 기본 유지하며 clear에 명시한 스캔 가구만 숨긴다.
- 후보 spec의 `conditions_revision`은 선택 영역·Room 구조·가구/가전·현장 문맥·천장·선택 모델 조건의 서버 fingerprint다. 미리보기·적용에서 최신 fingerprint가 달라지면 저장 없이 다시 계산하도록 거절한다. 클라이언트가 보낸 과거 polygon/site 상태로 덮어쓰지 않는다.
- 설치불가 후보는 정상 추천에서 제외하되 이유는 반환한다. 확인 필요·공사 검토를 구분하고 저장해도 상태를 적합으로 승격하지 않는다.

`GET/PATCH /api/projects/{pid}/assembly/context`

- Service를 통해 `scene_state.kitchen.planning_site`를 읽고 변경한다. `site_checks`의 각 현장 답은 `{state:ok|bad|unknown,origin:measured|reported|scan,source?:str}`다.
- 알려진 키: `hood_support,beam_clearance,exhaust_route,exhaust_exit,hood_power,cooktop_power,compatibility,sink_supply,sink_drain,dishwasher_connections`. 추가 정보: `hood_model`, `hood_mount`(ceiling/wall/unknown), `hood_height_mm`, `hood_height_origin`.
- 사용자 현장 답이나 후드 도형을 공식 모델 규칙으로 인정하지 않는다. 클라이언트 후보에 담긴 과거 현장 답은 적용 시 믿지 않고 저장된 최신 문맥을 읽는다.
- UI에서 공사 의향과 현장 충족 상태를 별도로 편집한다. 설치 판정 함수는 공사 의향으로 bad/unknown을 뒤집지 않는다.

설치 모듈 연결: `CooktopMixin._kitchen_install_review(room, project, spec, placements=None)` → `{status:pass|check|blocked,checks,blocked_reasons,construction_review}`. 검사할 대상은 전달된 후보 소유 배치이며, `planning_role`와 `island` 표식 또는 실제 제품 category를 사용한다. `spec.island_function`은 기능 분배를 나타낼 뿐 설치 증거가 아니다.

## 단계와 소유권

1. **ROOT — 계약·영역·수량·실제 벽 선택**: API schema, service_plans/layouts, kitchen_area. 오목 다각형을 가로지르는 선분·면 포함 검사를 추가하고 한 zone만 재검증한다. 벽 구간에 모든 선택 가전을 넣지 못하면 적용 가능한 부분안으로 승격하지 않는다.
2. **설치 작업트리 — 공식 자료·설치 평가**: cooktop_install 및 새 kitchen_install, service_cooktop, 관련 규칙·출처 문서·테스트. in_cab 인덕션을 포함하고 미상/실패를 분리한다. 아일랜드 인덕션 후드는 프로젝트 필수 조건이다. 루트의 API·계획 파일은 수정하지 않는다.
3. **천장 작업트리 — 공통 부재·높이 변경**: runs/cabinet, service_runs/service_asm_edit의 천장 경로, cabinet.js, worker glb/Blender. 실측→스캔 출처를 재사용하고 상부·키큰·냉장고장·후드 마감의 통풍·정비 여유를 보존한다. 가전·아일랜드 높이는 키우지 않는다.
4. **ROOT — 기능형 아일랜드와 실제 경로 평가**: 새 helper 모듈과 service_layouts. 저장/싱크+DW/인덕션/복합형에 역할을 배분하고 필요한 가구 치수를 산출한다. 실제 A* 경로로 입구·작업 지점 연결을 평가한다. 설치 → 이동·편의 → 미관의 사전식 순위를 사용한다.
5. **웹 작업트리 — 실제 시작 흐름·문맥·후보·적용**: planflow/kitchenarea/wallrun/planclient 및 관련 웹 테스트. 범위→한 영역 또는 벽 구간→기존 가구/설비·가전 수량→후보→실제 미리보기→적용. 오목한 영역을 묵시적으로 사각형으로 바꾸지 않는다. 루트가 API를 구현한다.
6. **ROOT — 통합·회귀·현장 확인 인계**: 작업트리 커밋을 순서대로 통합, 서비스워커 버전 갱신, 실제 브라우저 흐름과 전체 테스트. 원본 환경 파일·로컬 변경을 보존한 채 기존 클론으로 통합하고 서버를 갱신한다.

2·3·5는 서로 소유 파일을 분리해 병렬로 진행한다. 4는 1의 계약과 2의 설치 adapter를 사용한다. 6은 모든 단계에 의존한다. 공통 API/서비스 파일 변경은 ROOT에게 요청한다.

## TDD 증거와 검증

각 작업트리에서 새 테스트를 실행해 의도한 실패를 확인한 뒤 RED checkpoint commit을 만든다. 최소 구현 후 같은 테스트를 GREEN으로 만들고 checkpoint commit을 남긴다. 불필요한 재작성·squash·원격 push는 하지 않는다.

검증 명령은 프로젝트의 pytest와 node --test로 한정한다. 비밀 파일 없는 작업트리에서 기존 가상환경 Python을 쓰고 작업트리의 패키지 경로를 우선한다. 브라우저 실제 조작은 CUA로 수행한다. 전체 회귀는 통합 후 한 번, CPU 부하를 고려해 병렬 worker 6개를 사용한다.

| 보장할 결과 | 검증 층 |
|---|---|
| 전체 설계 영역 우선·벽 강제 없음, 둘째 영역 선택 보존 | 웹 단위 + API + 실제 브라우저 |
| 선택한 한 영역과 실제 벽 구간, 오목한 영역·장애물 침범 금지 | 순수 geometry + API |
| 같은 면적의 다른 비율/벽 구조에 다른 후보 | 서비스 통합 |
| 모델/수량 보존, 벽 한 면 미배치 사유 | 서비스 통합 |
| 아일랜드 네 기능과 싱크·DW·조리기기·설비 동시 이동 | 서비스 + API + 3D 장면 |
| 확인된 후드 불가 제외, 미상은 check, 공사 의향 우회 금지 | 설치 단위 + 후보/적용 API |
| 실제 보행 경로·문 열림·작업대가 미관보다 먼저 | 경로 단위 + 순위 반례 |
| 천장 변경/해제/재맞춤 후 부재 일치·환기와 가전 치수 보존 | 부재 단위 + JS/Python + 서비스 |
| 미리보기/적용 장면 동등·최신 영역/현장 조건 재검증 | API + 실제 브라우저 |

새 순수 모듈은 가용한 coverage 도구로 80% 이상을 목표로 측정하고, 측정 범위·실제 실행 결과·남은 현장 확인 항목을 별도 TDD evidence에 기록한다. 원격 기준이 바뀌면 다시 합쳐 관련 검증 후 완료한다.

## 현재 기준과 해석

- 기존 legacy 호출은 벽 ID가 있는 경우 호환하되, 새 전체 설계 UI는 명시 zone_id를 사용한다. 복수 영역에서 zone_id가 없으면 선택 오류로 거절한다.
- 검증된 국내 후드 catalog가 현재 없으므로 임의 모델을 만들지 않는다. 미확인 모델·높이 범위는 check이며, 확인된 지지·배기·전원·간섭 불가는 blocked다.
- 디자인 참고 링크는 제조사 설치값에 복사하지 않는다. 공식 인덕션 PDP와 기존 exact-SKU manual 규칙의 서로 다른 기준면 값은 합쳐 쓰지 않는다.

## 완료 기록 · 2026-12-07

1~6 구현·검증 완료. 최신 jaegon12c25994를 합쳤고, 원본 로컬 jiyeonson-app에 fast-forward 통합한다. 원격 push·배포는 하지 않는다. 전체 회귀3902통과 이후 두 순수 판정을 추가 보정하고 최종 관련315통과·웹417통과를 확인했다. 실제 브라우저·Blender 메시와 출처별 미확인 설치 조건을 [검증 기록](../docs/builtin-layout/kitchen-design-verification-2026-12-07.md)에 남겼다. 현장 확인 필요 상태는 완료와 별도로 보존한다.
