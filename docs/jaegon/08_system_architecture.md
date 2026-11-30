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
    subgraph Client["웹 클라이언트 (Browser)"]
        UI["UI / 상태 관리\n(SCR-HOME ~ SCR-SHARE)"]
        VIEW3D["3D 조합·간섭 뷰어\n(웹 모델 m 단위)"]
    end

    subgraph Server["애플리케이션 서버 (Backend)"]
        API["REST API Layer\n(API-PROJ / SPACE / PROD / CHECK / SHARE)"]
        RULE["규칙 기반 설치 판정 엔진 (TypeScript)\n- 공식 조건 대조·경계값·누락 차단\n- fit/unknown/no + 공개자료 3단계 요약"]
        AIGW["AI 자연어 변환 어댑터 (AI-01)\n- 타임아웃 5초 / JSON 스키마 검증\n- 실패 시 직접 필터 대체 안내"]
    end

    subgraph Data["데이터 및 외부 연동"]
        DB[("관계형 DB\n(TBL-* 테이블)")]
        ASSET[("3D 모델·공식 규칙 저장소\n(원본 mm / 웹 m)")]
        LLM["외부 LLM API\n([모델 확인 필요])"]
    end

    UI <--> VIEW3D
    UI <--> API
    API --> RULE
    API --> AIGW
    AIGW -->|"서버 환경변수 API 키"| LLM
    RULE --> DB
    RULE --> ASSET
    API --> DB
```

---

## 2. 계층별 책임 및 기술 스택 현황

| 계층 | 확정된 설계 원칙 (보고서 근거) | 세부 기술 스택 |
| --- | --- | --- |
| **웹 클라이언트 / 3D 뷰어** | 기준 치수 `mm` ↔ 웹 3D 모델 `m` 통일, 부품 분리 식별자 유지, 기존 타사 가전 회색 3D 모형 표시 (p.12, p.18) | 프론트엔드·3D 엔진 (예: React/Next.js + Three.js) `[확인 필요]` |
| **설치 판정 엔진** | TypeScript 기반 규칙 엔진 유지(기존 996개 테스트, 필수 미확인 차단, 고객·기사 분리) + 공개자료 기반 3단계 요약 별도 계층 추가 (p.19~20) | TypeScript (확정, p.20, p.22) |
| **AI 자연어 변환 (`AI-01`)** | 자연어 요구 → 제품 검색·배치 조건 JSON 변환만 담당. 설치 판정·가격 계산과 엄격 분리 (p.13). API 키 서버 `.env` 관리 (`NFR-007`) | LLM 공급자·모델 `[확인 필요]` |
| **데이터 저장소** | 값·단위·출처·확인 근거·오차·판정 연결 저장 (p.16), 확정안 공유 스냅샷 및 AI 호출 로그 저장 | DB 엔진 (예: PostgreSQL / SQLite) `[확인 필요]` |
| **배포·호스팅** | 4주 시연용 웹 배포 | 호스팅 플랫폼 (예: Vercel 등) `[확인 필요]` |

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
