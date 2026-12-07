# ⑧ 시스템 아키텍처 (초안) & API 명세 요약 — LG HouseTwin

| 항목 | 내용 |
| --- | --- |
| 프로젝트명 | LG HouseTwin |
| 작성자 / 버전 | jaegon / v0.1 (초안) |
| 근거 자료 | `docs/00_source/report.md` (p.13, p.18~20), `docs/jaegon/04_fr_nfr.md`, `docs/jaegon/07_screen_spec.md` |
| ID 체계 | `FR/NFR → API · AI · TBL` |

> 특강 ⑧ 안내에 따라 세부 프레임워크·인프라는 구현 기술 확정 시 업데이트합니다. 보고서에 없는 기술 스택은 `[확인 필요]`로 표기했습니다.

---

## 1. 시스템 아키텍처 개요도

```mermaid
flowchart LR
    subgraph Client["웹 클라이언트 (apps/web · Cloudflare Pages)"]
        UI["Vanilla JS UI\n(housetwin.pages.dev/#/new)"]
        VIEW3D["Three.js 3D 뷰어\n(웹 모델 m 단위)"]
    end

    subgraph Server["백엔드 서버 (Python 3.11+ · FastAPI · services/api)"]
        API["FastAPI REST API\n(services/api/api/main.py)"]
        RULE["규칙 기반 설치 판정 엔진\n(services/recommender/recommender/fit.py·install.py)"]
        BENEFIT["규칙 기반 최대 할인 계산기 (구현 완료)\n(services/recommender/recommender/benefits.py)"]
        AIGW["AI 스타일/도면 어댑터\n(Anthropic / OpenAI · 타임아웃·규칙 폴백)"]
        MCP["MCP 서버\n(services/mcp-server)"]
    end

    subgraph Data["데이터 및 외부 연동"]
        CAT[("카탈로그·스토리지\n(data/catalog/*.json · storage/)")]
        LLM["외부 LLM API\n(Claude / OpenAI)"]
        N8N["LG_benefits n8n 수집 파이프라인\n(GET /webhook/lgb-benefits?include=products,models)"]
    end

    UI <--> VIEW3D
    UI <-->|"HTTPS · CORS"| API
    API --> RULE
    API --> BENEFIT
    API --> AIGW
    MCP --> API
    AIGW -->|"서버 .env API 키"| LLM
    BENEFIT -->|"서버 .env X-LGB-Key"| N8N
    RULE --> CAT
    API --> CAT
```

---

## 2. 계층별 책임 및 기술 스택 현황 (`origin/jiye` 실제 코드베이스 기준)

| 계층 | 확정된 기술 스택 및 구현 위치 (`origin/jiye`) | 비고 |
| --- | --- | --- |
| **웹 클라이언트 / 3D 뷰어** | **Vanilla JS (ES Modules) + Three.js** (`apps/web/`), Cloudflare Pages 배포 (`https://housetwin.pages.dev/#/new`) | `apps/web/js/benefits.js` 및 `remodel.js`로 최대 할인 패널 연동 완료 |
| **백엔드 API / 설치 판정** | **Python 3.11+ (`uv`), FastAPI + Uvicorn + Pydantic** (`services/api/api/main.py`, `services/recommender/recommender/`) | `uv run pytest` 기반 테스트 |
| **할인 혜택 계산기 (연동 완료)** | **Python 규칙 기반 모듈** (`services/recommender/recommender/benefits.py`) + `LG_benefits` n8n API (`GET /webhook/lgb-benefits?include=products,models`) | LLM 추측 금지, `LGB_API_KEY` 서버 `.env` 전용 |
| **AI 스타일·도면 / MCP** | Anthropic / OpenAI API (키 미설정 시 키워드 규칙 폴백) + `services/mcp-server` (`lgb-mcp`) | 서버 `.env` 관리 (`NFR-007`) |
| **데이터 저장소** | 카탈로그 JSON (`data/catalog/products.json`, `install_rules.json`, `lineup.json`) + 프로젝트 스토리지 (`./storage`), `LG_benefits` 측은 `lgb-postgres` (Postgres 16) | 추후 영속 DB 확장 시 `09_erd.dbml` 적용 |

---

## 3. 핵심 API 목록 (`API`)

| API ID | 상위 `FR` / `SCR` | Method / Path (제안) | 설명 |
| --- | --- | --- | --- |
| `API-PROJ-01` | `FR-001` / `SCR-HOME-01` | `POST /api/projects` | 새 공간 프로젝트(또는 시연 사례 3종 복제) 생성 |
| `API-SPACE-01` | `FR-001`~`FR-004` / `SCR-SPACE-01` | `PUT /api/projects/:id/space` | 공간 치수(`mm`)·장애물·기존 타사 가전 등록 및 출처·확인 상태 저장 (입력 검증 포함) |
| `API-AI-01` | `FR-007`, `FR-010`, `NFR-006` / `SCR-SPACE-01` | `POST /api/ai/parse-query` | 자연어 요구 → JSON 검색·배치 조건 변환 (`AI-01`, 타임아웃 5초, 실패 시 대체 코드 반환) |
| `API-PROD-01` | `FR-005`, `FR-006`, `FR-008` / `SCR-SPACE-01` | `GET /api/products` | 등록 제품 카탈로그 조회(모델 코드·설치 방식·공식 규칙 지원 범위·규칙 엔진 요약 포함) |
| `API-ALT-01` | `FR-011`, `FR-012`, `FR-023` / `SCR-STUDIO-01` | `POST /api/projects/:id/alternatives` | 3D 조합 대안 저장·수정·비교 (변경 시 기존 확인 무효화 트리거) |
| `API-CHECK-01` | `FR-014`~`FR-020` / `SCR-STUDIO-01`, `SCR-CHECK-01` | `POST /api/projects/:id/check` | 공식 설치 조건 대조·3D 간섭 검사 실행 → `fit/unknown/no` + 공개자료 3단계 요약 + 항목별 근거·미검사 범위 반환 |
| `API-EVID-01` | `FR-021`, `FR-022` / `SCR-CHECK-01` | `POST /api/projects/:id/evidences` | 고객/인증된 기사(시연용) 실측값·완료 근거 등록 및 재판정 실행 |
| `API-SHARE-01` | `FR-023`, `FR-024` / `SCR-SHARE-01` | `POST /api/projects/:id/shares` / `GET /api/shares/:shareId` | 확정안 요약 리포트(읽기 전용 URL·JSON) 생성 및 조회 |
| `API-BENEFIT-01` | `FR-025`~`FR-029`, `NFR-009` / `SCR-STUDIO-01`, `SCR-SHARE-01` | `POST /api/projects/:id/benefits/estimate` · `GET /api/projects/:id/benefits/estimate` | 선택 모델·조합에 대해 `LG_benefits` n8n API 검증 혜택을 조회·매칭하고 기본가·최대 할인 예상가·`'확인 필요'` 목록 반환 |
