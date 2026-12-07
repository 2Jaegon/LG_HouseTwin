# ⑨ ERD · 테이블 정의서 — LG HouseTwin

| 항목 | 내용 |
| --- | --- |
| 프로젝트명 | LG HouseTwin |
| 작성자 / 버전 | jaegon / v0.1 |
| 근거 자료 | `docs/00_source/report.md` (p.15~20), `docs/jaegon/04_fr_nfr.md`, `docs/jaegon/08_system_architecture.md` |
| ERD DBML 파일 | `docs/jaegon/09_erd.dbml` (`dbdiagram.io`에 붙여 넣어 바로 시각화 가능) |
| ID 체계 | `FR/NFR → TBL` |

---

## 1. 테이블 목록 요약 (`TBL`)

| TBL ID | 테이블명 | 상위 `FR` / 근거 | 역할 |
| --- | --- | --- | --- |
| `TBL-PROJECT` | `projects` | `FR-001`, `FR-012` | 고객 시나리오(P1·P2·P3)·시연 사례별 프로젝트 세션 |
| `TBL-SPACE` | `spaces` | `FR-001`~`FR-003` | 공간 기본 정보, 합성 샘플 여부, 장애물 목록 |
| `TBL-MEASURE` | `measurements` | `FR-003`, `FR-022` (p.16) | 치수·값·단위·출처·확인 근거·오차·고객/기사 구분 저장 |
| `TBL-PRODUCT` | `products` | `FR-005`, `FR-006` (p.15, p.18) | LG 공식 제품 카탈로그(전체 모델 코드, 외관·규칙 코드 일치 관리) |
| `TBL-RULE` | `install_rules` | `FR-014`~`FR-016` (p.15~19) | 모델·설치 방식별 공식 요구조건(개구·이격·타공·문열림·출처·지원 범위) |
| `TBL-ALT` | `alternatives` | `FR-011`, `FR-012`, `FR-023` | 3D 조합 대안(최대 3개), 배치 JSON, 기존 확인 유효성 플래그 |
| `TBL-ITEM` | `placed_appliances` | `FR-004`, `FR-005`, `FR-011` | 공간에 배치된 LG 신규 가전 및 기존 타사 가전(회색 모형) |
| `TBL-CHECK` | `check_results` | `FR-017`~`FR-021` (p.17, p.20) | 전체 판정(`fit/unknown/no`), 공개자료 3단계 요약, 항목별 근거·미검사 범위 |
| `TBL-SHARE` | `share_reports` | `FR-024` (p.14) | 확정안 읽기 전용 공유 스냅샷 및 JSON 내보내기 데이터 |
| `TBL-AILOG` | `ai_call_logs` | `FR-007`, `NFR-006` | AI 자연어 변환 호출 로그(프롬프트 버전, 응답 시간, 토큰, 오류·대체 여부) |
| `TBL-BENEFIT-CACHE` | `benefit_snapshots` | `FR-025`, `FR-029` | `LG_benefits` n8n API(`schema_version 2`) 응답 캐시 및 `health` 상태 저장 |
| `TBL-ESTIMATE` | `discount_estimates` | `FR-026`~`FR-028` | 조합 대안별 기본가·최대 할인 예상가·적용 혜택·`'확인 필요'` 목록 계산 결과 저장 |

---

## 2. 주요 테이블 상세 정의

### 2.1 `TBL-PROJECT` (`projects`)
| 컬럼명 | 타입 | NULL | 키 | 설명 |
| --- | --- | --- | --- | --- |
| `project_id` | `uuid` | N | PK | 프로젝트 고유 ID |
| `persona_type` | `varchar(10)` | N | | `P1` / `P2` / `P3` |
| `title` | `varchar(120)` | N | | 프로젝트명 |
| `is_demo_sample` | `boolean` | N | | 시연용 합성 사례 여부 (p.17, p.20) |
| `created_at` | `timestamp` | N | | 생성 일시 |
| `updated_at` | `timestamp` | N | | 수정 일시 |

### 2.2 `TBL-MEASURE` (`measurements`) — 보고서 6.4 ③ 값·출처·근거 구조 반영
| 컬럼명 | 타입 | NULL | 키 | 설명 |
| --- | --- | --- | --- | --- |
| `measurement_id` | `uuid` | N | PK | 측정값 고유 ID |
| `space_id` | `uuid` | N | FK | `spaces.space_id` 참조 |
| `target_key` | `varchar(64)` | N | | 측정 항목 키(예: `opening_width`, `baseboard_height`) |
| `value_mm` | `decimal(10,2)` | N | | 측정값 (`mm` 기준, p.18) |
| `reference_point` | `varchar(100)` | Y | | 기준 위치 설명 |
| `source_type` | `varchar(30)` | N | | `official_doc` / `customer_measure` / `tech_measure` / `scan_estimate` / `photo_estimate` / `demo_sample` |
| `actor_role` | `varchar(20)` | N | | `customer` / `certified_tech` / `system` (고객·기사 구분, p.19) |
| `evidence_ref` | `text` | Y | | 문서 URL·페이지 또는 측정 방법·사진 경로 |
| `tolerance_mm` | `decimal(10,2)` | Y | | 오차·공차 값 (미확보 시 NULL = 미확인, p.16) |
| `is_valid` | `boolean` | N | | 조건 변경 시 무효화 여부 (`false` 시 재검사 필요, p.19) |
| `measured_at` | `timestamp` | N | | 측정/등록 일시 |

### 2.3 `TBL-PRODUCT` (`products`) & `TBL-RULE` (`install_rules`)
| 테이블 | 컬럼명 | 타입 | NULL | 키 | 설명 |
| --- | --- | --- | --- | --- | --- |
| `products` | `model_code` | `varchar(64)` | N | PK | 전체 모델 코드 (예: `DUE6BGE.AKOR`, 외관·규칙 코드 일치) |
| `products` | `category` | `varchar(30)` | N | | `refrigerator` / `washer_dryer` / `dishwasher` / `induction_oven` / `purifier` |
| `products` | `width_mm` / `height_mm` / `depth_mm` | `decimal(10,2)` | N | | 공식 외형 치수 (`mm`) |
| `products` | `model_3d_url` | `text` | Y | | 웹 표시용 3D 모델 경로 (`m` 단위) |
| `products` | `collision_mesh_url` | `text` | Y | | 근거 확보 검사용 3D 형상 경로 |
| `install_rules` | `rule_id` | `uuid` | N | PK | 설치 규칙 고유 ID |
| `install_rules` | `model_code` | `varchar(64)` | N | FK | `products.model_code` 참조 |
| `install_rules` | `install_type` | `varchar(30)` | N | | `freestanding_in_cabinet` / `built_in_insert` / `panel_ready` / `stacked_linked` (p.15) |
| `install_rules` | `requirements_json` | `jsonb` | N | | 공식 개구·이격·타공·환기·연결·문열림 조건 |
| `install_rules` | `supported_checks_json` | `jsonb` | N | | 구현한 검사 항목 목록 (p.18) |
| `install_rules` | `unsupported_checks_json` | `jsonb` | N | | 자료 부족·제외한 미검사 항목 목록 (p.18) |
| `install_rules` | `doc_source_url` | `text` | N | | 공식 설명서·도면 출처 URL 및 페이지·개정일 |

### 2.4 `TBL-CHECK` (`check_results`) & `TBL-SHARE` (`share_reports`)
| 테이블 | 컬럼명 | 타입 | NULL | 키 | 설명 |
| --- | --- | --- | --- | --- | --- |
| `check_results` | `check_id` | `uuid` | N | PK | 검사 결과 고유 ID |
| `check_results` | `alternative_id` | `uuid` | N | FK | `alternatives.alternative_id` 참조 |
| `check_results` | `overall_status` | `varchar(16)` | N | | 기존 안전 기준 전체 판정: `fit` / `unknown` / `no` (p.20) |
| `check_results` | `public_summary_status` | `varchar(24)` | N | | 공개자료 기반 3단계 요약: `official_met` / `official_unmet` / `insufficient_info` (p.17) |
| `check_results` | `item_details_json` | `jsonb` | N | | 항목별 `요구조건→입력값→출처→결과→필요 행동` 배열 |
| `check_results` | `unchecked_items_json` | `jsonb` | N | | 미검사·검사 범위 밖 항목 배열 (숨김 불가) |
| `check_results` | `checked_at` | `timestamp` | N | | 검사 실행 일시 |
| `share_reports` | `share_id` | `uuid` | N | PK | 공유 리포트 고유 ID |
| `share_reports` | `alternative_id` | `uuid` | N | FK | `alternatives.alternative_id` 참조 |
| `share_reports` | `check_id` | `uuid` | N | FK | `check_results.check_id` 참조 |
| `share_reports` | `has_unverified_items` | `boolean` | N | | 필수 미확인 존재 여부 (상단 경고 배너 제어) |
| `share_reports` | `snapshot_json` | `jsonb` | N | | 최종 모델·배치·근거·미확인·조정 현황 불변 스냅샷 |
| `share_reports` | `created_at` | `timestamp` | N | | 생성 일시 |

### 2.5 `TBL-AILOG` (`ai_call_logs`)
| 컬럼명 | 타입 | NULL | 키 | 설명 |
| --- | --- | --- | --- | --- |
| `log_id` | `uuid` | N | PK | AI 호출 로그 ID |
| `project_id` | `uuid` | Y | FK | `projects.project_id` 참조 |
| `ai_feature_id` | `varchar(20)` | N | | `AI-01` |
| `model_name` | `varchar(64)` | N | | 사용 LLM 모델명 |
| `prompt_version` | `varchar(20)` | N | | 프롬프트 버전 (예: `v1`) |
| `latency_ms` | `integer` | N | | 응답 소요 시간 (`ms`) |
| `token_usage` | `integer` | Y | | 총 사용 토큰 수 |
| `status` | `varchar(20)` | N | | `success` / `timeout` / `schema_error` / `api_error` |
| `fallback_triggered` | `boolean` | N | | 직접 필터 대체 전환 여부 |
| `created_at` | `timestamp` | N | | 호출 일시 |
