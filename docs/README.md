# LG_HouseTwin 문서(`docs/`) 안내

특강(개발 산출물 특강) 기준에 맞춘 프로젝트 문서 구조입니다. 세부 작성 규칙은 루트의 [AGENTS.md](../AGENTS.md)를 따릅니다.

## 폴더 구조

```text
docs/
├── 00_source/                # CX 보고서 원본(PDF/PPTX) 및 report.md (GitHub 제외, README.md만 포함)
├── members/                  # 팀원별 자기소개 (예: docs/members/jiye.md)
├── templates/                # 공통 템플릿
│   └── ai-spec-template.md   # AI 기능 구현 명세서 템플릿 (Part 3)
└── <작업자 영문 이름>/         # 팀원별 DX 산출물 초안 폴더 (예: docs/jaegon/)
```

## DX 산출물 작성 순서 (Part 2)

`docs/00_source/`에 CX 보고서 원본을 넣고 `docs/00_source/report.md`로 변환한 뒤, 아래 순서대로 `docs/<작업자 영문 이름>/`에 작성합니다.

1. **① PRD·MVP**
2. **② 요구사항 정의서**
3. **③ 유스케이스** (핵심 버전 `.puml` 다이어그램 + 유스케이스 명세서)
4. **④ 기능·비기능 요구사항**
5. **⑤ 서비스 흐름도** (핵심 유스케이스 기준)
6. **⑥ 메뉴 구조도** (depth 3 수준)
7. **⑦ 화면 설계서** (① 화면 정보 → ② 화면 → ③ 번호별 설명 + 예외 `※`)
8. **⑧ 시스템 아키텍처** (구현 기술 확정 후 작성)
9. **⑨ ERD·테이블 정의서** (`erd.dbml` 포함)

## ID 규칙 한눈에 보기

> 순서: `PP → REQ → UC → FR/NFR → SCR·API·TBL·AI → KPI` (`PP`에는 보고서 페이지 번호 표기)

| 접두어 | 의미 | 예시 |
| --- | --- | --- |
| `PP` | CX 보고서의 Pain Point | `PP-01` |
| `REQ` | 요구사항 | `REQ-01` |
| `UC` | 유스케이스 | `UC-01` |
| `FR` / `NFR` | 기능 / 비기능 요구사항 | `FR-001`, `NFR-001` |
| `SCR` | 화면 | `SCR-HOME-01` |
| `API` | 백엔드 API | `API-ALERT-01` |
| `TBL` | 테이블 | `TBL-ALERT` |
| `AI` | AI 기능 | `AI-01` |
| `KPI` | 지표 | `KPI-CX-01` |
