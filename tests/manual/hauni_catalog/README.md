# 하우니 카탈로그 대화: 준비 단계 재현

PR #250의 `needs` 계약에서 이미 개선된 부분과 남은 결함을 구분했던 준비 단계 도구다. 아래 숫자와 예상 실패는 수정 전 `b85ee771`의 기록이다. PR #253 구현 후의 최신 결과는 [통합 검수표](../../../docs/qa/2026-12-16-hauni-catalog-conversation.md), 정규 검증은 `tests/unit/test_hauni_catalog_*.py`, `tests/integration/test_hauni_catalog_conversation.py`, `tests/web/hauni-catalog-conversation.test.mjs`를 사용한다.

## 실행

프로젝트 루트에서 개발 의존성으로 실행한다. 기존 앱·DB는 읽기만 하고 폐기할 합성 집과 임시 SQLite를 만든다. 외부 AI와 운영 서버는 호출하지 않는다.

```powershell
$env:PYTHONUTF8='1'
uv run --no-sync python tests/manual/hauni_catalog/backend_baseline.py .
$env:HOUSE_TWIN_REPO=(Get-Location).Path
node --test tests/manual/hauni_catalog/red-web-needs.test.mjs
```

`backend_baseline.py`가 같은 폴더에 `backend-baseline.json`을 만든다. 이어지는 웹 검사는 이 실제 API 응답을 읽고 현재 웹 초안 처리에 연결한다. 결과 JSON은 커밋하지 않는다. 설치된 개발 환경 없이 의존성 오류가 나면 결함 재현 성공으로 세지 않는다.

## 검사하는 범위

- 실제 카탈로그 전체/공개 가전의 모집단, 파일 해시, 정확 SKU 검색 첫 결과.
- 새 `design.needs`를 보내는 실제 `/assist` 요청 8개 모두 HTTP 200. 구형 최상위 예산 필드와 미지원 품목 스키마 검사 2개는 별도 422다. 상태 코드와 추천의 의미상 정확성을 구분한다.
- 요청마다 저장본을 비교한다. 실제 배치와 `home` 이외 장면 상태는 모두 유지된다. 명시적 가족 정보 요청만 합성 집의 `home.profile`을 바꾼다.
- 예산/품목 변경 시 추천 캐시 키, 정수기·유지 품목·색 선호 조건, 구형 벽 초안 복원, 가정 비교 응답이 현재 웹 예산에 미치는 영향.

준비 당시 기준: 전체 등록 1,258 SKU/24품목, 공개·판매 중 468 SKU/21품목. 정확 SKU 우선 실패는 전체 26개/공개 16개였다. 가구·별칭을 제품 수에 더하지 않는다. 파일 해시·기준 커밋·실패 모델은 JSON에 기록한다.

준비 당시 웹 6개 중 **2개 통과·4개 예상 실패**: 새 예산/지원 품목의 캐시 갱신은 통과. 정수기 조건, 유지 품목·색 선호만 있는 조건, 구형 벽 초안의 needs 복원, 가정 비교의 현재 예산 보존은 실패했다. API 반환 패치를 실제 프런트 함수에 연결한 RED 기록이며, 이후 구현·GREEN·Ego 검수 결과와 구분한다.

이 도구는 실제 Ego 화면 검수, 모든 요구사항의 회귀 테스트, Gemini 품질 평가를 대신하지 않는다. 이후 구현에서는 검증 가능한 계약을 정규 unit/integration/web 테스트에 옮기고 RED→GREEN을 기록한다. 이 수동 진단은 기본 전체 테스트에 자동 포함되지 않는다.
