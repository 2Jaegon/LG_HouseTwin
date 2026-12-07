# Astryx 기반 시맨틱 디자인 토큰 · UI/UX 개선 가이드

- 참고 자료: [Astryx — 에이전트가 CLI로 문서를 찾아 읽고 템플릿에서 화면을 짜게 한 Meta의 디자인 시스템](https://iteasy-system.tistory.com/504) (`meta/astryx`, `astryx.atmeta.com`)
- 적용 원칙: 본 프로젝트(`AGENTS.md`)는 **빌드 없는 정적 SPA (`apps/web/`, Vanilla JS + CSS)** 구조를 유지하므로 React 19 패키지를 직접 번들링하지 않고, Astryx의 핵심 설계 철학 4가지를 순수 CSS 토큰과 접근성(a11y) UI 프리미티브로 내재화한다.

## 1. 핵심 적용 원칙

| Astryx 설계 개념 | LG HouseTwin (`apps/web/`) 적용 내용 |
|---|---|
| **Token-Driven Surface & Elevation** | `:root`에 `--ax-surface-primary`, `--ax-surface-subtle`, `--ax-surface-elevated`, `--ax-border-subtle`, `--ax-border-strong`, `--ax-radius-md/lg`, `--ax-shadow-card`, `--ax-space-2/3/4` 시맨틱 토큰 정의 (`style.css`) |
| **Keyboard-First & Focus Ring** | 모든 인터랙티브 리스트/카드(`#lib li.prod`, `#pls li[data-sel]`)에 `tabindex="0"`, `role="button"`, `Enter`/`Space` 핸들러와 통일된 `:focus-visible` 포커스 링(`--ax-focus-ring`) 적용 (`remodel.js`, `studio.css`) |
| **Accessible Dialog & Live Region Contract** | `#pdModal`, `#orderSheet`에 `aria-modal="true"` 적용 및 열기 전 트리거 요소 포커스 복원; `#orderBenefits`에 `aria-live="polite"` 및 비동기 조회 중 `aria-busy="true"` 상태 피드백 추가 |
| **Tabular Numeric & Scannable Cards** | 가격·할인 금액 비교(`font-variant-numeric: tabular-nums`), `LGE.COM 판매가 · 확인일(price_checked_at)` 표기, `<details>` 토글 인디케이터 정돈으로 주문/혜택 시트 가독성 향상 |

## 2. 에이전트 친화 스펙 유지
- 신규 UI 컴포넌트·시트·배지를 추가할 때는 `style.css`의 `--ax-*` 토큰만 사용하고 임의 색상/그림자 하드코딩을 피한다.
- 순수 HTML 렌더링 함수(`apps/web/js/benefits.js`, `guide.js`, `energy.js`)는 DOM 전역에 의존하지 않아 Node(`node --test`)와 브라우저에서 동일하게 검증 가능하다.
