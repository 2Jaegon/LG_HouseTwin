최신 추가 설치 판정: REVISION4-KO.md 및 revision4-qa.json 참조. 전체 완료 기준은 아직 미충족입니다.

최신 변경 및 남은 완료기준은 [REVISION3-KO.md](REVISION3-KO.md)를 먼저 확인하세요. 전체 완료본이 아닙니다.

# HouseTwin LG 정수기 수정본 2 — 개발 검증본

2026-12-04. **완료기준 전체 충족본이 아닙니다.** 운영 배포와 실물 설치 검증은 하지 않았습니다. 외관 90/100 초과도 미검증입니다.

## 이번 수정

- WD522MC 고객지원에서 연결한 MFL05897501/00(WD522M*)과 WU923ACB 고객지원에서 연결한 MFL71729103/06(WU923A**, WU523A** 포함)의 HTML 설명서를 대조했습니다. 읽은 절과 적용 SKU를 각 contract.manual에 기록했습니다. 상세 설치도 전체 검토 완료를 뜻하지 않습니다.
- 세 SKU의 냉수 식수관 급수, 수압 147~780 kPa, 주변 온도 5~35°C를 기록하고 수치 규칙에 반영했습니다. WD522MC 벽 간격 100 mm도 검사합니다. 빌트인 설명서의 벽 10 mm와 측후면 100 mm는 기준점 혼동 가능성을 표시하고 임의 합격 처리하지 않습니다.
- 온수 안전밸브 배관의 대기 개방·하향·동결 방지 조건을 기록했습니다. 이 문구만으로 싱크 배수 연결 유무를 확정하지 않았습니다.
- 빌트인 출수부를 고정 기둥과 회전 팔로 수정했습니다. WU923ACB 음용/세척수 팔을 별도 노드로 만들고 개별 회전 상태를 저장합니다. 총 180° 제한은 공통 설명서 topic_25 근거입니다. 좌우 영점·피벗과 세척수 팔 세부 치수는 미확인이라 미리보기입니다.
- Fusion F3D·STEP·OBJ → Blender BLEND → GLB를 다시 생성했습니다. 빌트인 상부·하부·회전 렌더도 추가했습니다.
- 이동 후보가 아닌 이전 저장 위치로 판정하던 결함을 수정했습니다. 다른 정수기 인스턴스도 숨김과 무관하게 충돌 후보로 유지합니다.
- 급수·배수·전원 존재/접근/좌표, 수압·온도·벽 이격, 하부장 개구부·내부 유효치수, 호스 통과 방식, 실제 경유점 경로를 입력하는 일반 폼을 추가했습니다. 기존 식기세척기의 utilities.location_m/present/accessible 형식을 재사용합니다.
- 설비 보기에서 확인된 핀과 입력 경로를 표시합니다. 기존 편집기의 클릭식 핀 배치와 완전 통합한 상태는 아니며 좌표 입력 폼을 사용합니다. 핀 없음은 자동 추정하지 않습니다.
- 원본 개발 편집기 파일을 직접 덮어쓰지 않고 overlay와 patch로 연결했습니다. 다른 가전 카탈로그 키 보존 검사를 통과했습니다.

## 검수 결과와 미완료 범위

| 완료기준 | 이번 확인 | 남은 항목 |
|---|---|---|
| ① 상판에 맞아도 급수 미확인 시 통과 금지 | 규칙·서비스 테스트 통과 | 실제 브라우저 화면 |
| ② 필수 외장품·트랩 간섭 | 실측 트랩·장 폭 부족 차단 테스트 통과 | 정확한 SKU 외장품 크기·배치도, 전체 공간 모델 |
| ③ 옆장 연결 한계 | 구간별 경계값/초과 합산 금지/이동 후 경로 무효화 테스트 | ACB SKU별 공식 구간 조건. WU923AS 수치 복사 금지 유지 |
| ④ 중간각 수전 간섭 | 중간각 capsule/AABB 테스트 통과 | 정확한 피벗·회전 형상. 현재는 미리보기 경고 |
| ⑤ 숨김 판정 유지·선택 헤드만 동작 | 서비스·Three.js 복제 인스턴스 테스트 통과 | 실제 브라우저에서 장 닫기·선택 동작 |
| ⑥ 저장·새로고침 복원 | 저장 DB 재열기·JSON 복원 테스트 통과 | 실제 브라우저 새로고침 |
| 외관 90/100 초과 | 미검증 | 데스크 상세 형상, 제어부/포트/호스/색상, 공식 사진 비교 |
| 원본/GLB | 3종 재생성·BLEND 재열기·GLB 구조/단위 확인 | 제조사 CAD와의 외관 비교 |

규칙 12개, 서비스 11개 시나리오, Three.js 동작 5개 검사를 통과했습니다. 브라우저 검수로 대체하지 않습니다. 로컬 동기 HTTP 서버 기동은 확인했으나 내장 브라우저 localhost 연결은 ERR_CONNECTION_TIMED_OUT이었고 로컬 Edge 접근은 승인 시간 초과로 진행하지 못했습니다. 보안 설정 변경이나 운영 배포는 하지 않았습니다.

아직 없는 근거는 정확한 연결 포트/케이블/호스 규격, 고정 지지대·홀더·패킹의 외형과 필수성, 필터 정비 공간, 데스크 지지 풋프린트와 돌출 포함 여부, 회전 좌우 기준점·피벗입니다. 내장 필터를 외장 통으로 만들지 않았고, 공식 외형 미확인 부품을 확정 충돌 형상으로 쓰지 않았습니다. 대표 흐름 검수 미완료로 추가 SKU 확장도 보류합니다.

## 좌표·데이터 계약

Fusion API cm / OBJ mm → Blender 0.001 배율 → GLB m. CAD +X 우측, -Y 정면, +Z 위. 웹 +Y 위, +Z 정면. 웹 제품 회전은 PI/2-yaw입니다.

water_state: head_deg, wash_head_deg(듀얼만), equipment_visible, elevation_mm, lower_offset_mm, pose_revision. 하부 위치는 출수구 기준 웹 XYZ mm이며 기본 [0,-690,-100]과 상판 높이 850 mm는 화면 배치 예시입니다.

노드: FixedAssembly, WaterHeadPivot, LowerAssembly, 듀얼 WashHeadPivot. 각 배치 인스턴스를 clone하여 제어합니다. 숨김은 렌더링만 바꾸며 서버 충돌 판정에서는 제거하지 않습니다.

water_site: 핀 status(confirmed/absent/unknown), location_mm, utilities, internal_whd_mm/opening_whd_mm, cabinet_measured, lower_pose_measured, obstacles_mm, routes(points_mm/confirmed/pose_revision). 경유점 좌표는 세계 XYZ mm. 이동 후 기존 경로는 재확인이 필요합니다. 공급 길이 기준이 없는 실 SKU는 경로를 입력해도 적합이 되지 않습니다.

설비 공사나 추가 타공에 동의했다는 응답만으로 적합으로 변경하지 않습니다. 모델/옵션 근거가 없으면 확인 필요를 유지합니다. 외장품 합성 검수 데이터는 테스트에만 있고 실제 계약/카탈로그에는 없습니다.

## 적용과 실행

기존 housetwin-redesign과 그 .venv-local이 필요합니다. ZIP을 별도 폴더에 풀고 HOUSETWIN_BASE를 원본 개발 폴더로 지정합니다. patch를 검토하여 정수기 변경만 병합하세요. 전체 index.json 대신 index-delta.json을 제공합니다.

```powershell
$env:HOUSETWIN_BASE = 'C:\작업폴더\housetwin-redesign'
python -X utf8 tools/water/setup_editor.py
& "$env:HOUSETWIN_BASE\.venv-local\Scripts\python.exe" -X utf8 tools/water/serve_sync.py
```

개발 주소: http://127.0.0.1:4195/#/c/local-water-qa . 격리된 합성 방과 별도 DB를 사용합니다. 동기 서버는 local-water-qa와 명시된 개발 API만 제공하며 운영 서버가 아닙니다. 일반 ASGI 환경에서는 serve.py를 사용합니다.

```powershell
python -X utf8 tools/water/test_rules.py
& "$env:HOUSETWIN_BASE\.venv-local\Scripts\python.exe" -X utf8 tools/water/test_service.py
node tools/water/test_motion.mjs
```

데이터 재생성은 prepare.py 다음 manual_evidence.py 순서입니다. Fusion에서 fusion_build.py의 run을 실행한 뒤 Blender에서 blender_build.py, verify_assets.py를 실행하고 setup_editor.py로 GLB를 복사합니다. 모델 재생성은 외관 검증 상태를 자동 승인하지 않습니다.
