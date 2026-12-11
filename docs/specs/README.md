# 구성요소 스펙 (docs/specs)

| 파일 | 대상 | 테스트 |
|------|------|--------|
| [doors.md](doors.md) | 기존 문·트인 곳에 문 8종 설치·미리보기·개폐 검사·저장 | `tests/unit/test_door_fit.py`, `tests/integration/test_doors.py`, `tests/web/door*.test.mjs` |
| [catalog-placement.md](catalog-placement.md) | 카탈로그 중앙 미리보기·명시 확정·설치면·드래그 가장자리 이동 | `tests/integration/test_catalog_strict.py`, `tests/web/placementdraft.test.mjs`, `tests/web/viewer-edgepan.test.mjs` |
| [room-json.md](room-json.md) | 내부 표준 방 데이터 `room.json` | `tests/unit/test_converter.py` |
| [usdz-converter.md](usdz-converter.md) | USDZ → room.json 변환기, USDZ 구조 분석 절차 | `tests/unit/test_converter.py` |
| [sim.md](sim.md) | 채광·와이파이·동선 근사 모델 | `tests/unit/test_solar.py` 외 |
| [usdz-analysis-2026-11-18.md](usdz-analysis-2026-11-18.md) | 실제 UGScan 내보내기 구조 분석 (첫 샘플) | `tests/unit/test_converter_real.py` |
| [fit-rules.md](fit-rules.md) | 빌트인 적합 판정 규칙 | `tests/unit/test_fit.py` |
| [plan-match.md](plan-match.md) | 치수가 적힌 도면에서 부분 스캔 자리 찾기: 후보·근거·판정, 짚어서 다시 찾기 | `tests/unit/test_plan_match.py`, `tests/integration/test_plan_match_flow.py` |
| [utility-pins.md](utility-pins.md) | 우리 집 정보·보유 가전 위치·설비 핀·연결 조건 판정 | `tests/unit/test_utility.py`, `tests/integration/test_home_utility.py` |
| [builtin-kitchen.md](builtin-kitchen.md) | 빌트인 주방: 가전 맞춤장·주방 모듈·마감·문 열림 근사 | `tests/unit/test_cabinet*.py`, `tests/integration/test_cabinet_api.py`, `tests/web/cabinet.test.mjs` |
| [appliance-bay.md](appliance-bay.md) | 놓은 가전을 감싸는 맞춤장: 공식 조건으로 가전 칸 먼저, 항목별 검토 카드 | `tests/unit/test_bay.py`, `tests/unit/test_fronts.py`, `tests/integration/test_bay_api.py`, `tests/e2e/appliance_bay.js` |
| [cmf.md](cmf.md) | 색상·재질 매칭 | `tests/unit/test_cmf.py` |
| [finishes.md](finishes.md) | 벽지·바닥재, 말로 꾸미기(AI 추천) | `tests/unit/test_finishes.py`, `tests/unit/test_ai_style.py`, `tests/integration/test_finish_api.py` |
| [catalog.md](catalog.md) | 제품 카탈로그 스키마·수집 규칙 | `core.models.Product` 검증 |
| [api.md](api.md) | REST API | `tests/integration/test_api_flow.py` |
| [mcp-tools.md](mcp-tools.md) | MCP 도구·전송·인증 | `tests/integration/test_mcp_*.py` |
| [web.md](web.md) | 기사·고객 웹 화면 | 수동 (manual-qa.md) |
| [scene.md](scene.md) | 3D 씬·Blender 워커 | `tests/unit/test_glb.py` + 수동 |
| [manual-qa.md](manual-qa.md) | 시연 전 수동 점검표 | — |
