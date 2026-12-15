# 편집기 저장·계정 헤더 겹침 검수

2026-12-15 · 개발 전용 집 `p_001` · PR #213 · 운영 배포 없음

## 원인과 수정

기존 `.studio-head`는 공용 헤더 밖에서 `position: fixed; left: 212px; right: 220px`로 배치됐다. 계정·앱 설치 그룹의 실제 너비를 220px로 가정하고, 저장 상태도 `flex: 0 0 200px`로 고정해서 두 그룹이 서로 공간을 양보할 수 없었다. Ego Lite의 958px 창에서 저장 오른쪽은 738px, 계정 왼쪽은 727.64px로 **10.36px 겹침**을 재현했다. 실패하는 실제 DOM 기하 검사부터 커밋했다(`3704889e`).

편집기에 들어갈 때 기존 파일·저장 노드를 공용 헤더의 실제 grid 슬롯으로 옮긴다. 같은 버튼과 리스너를 유지하고, 편집기를 떠나면 원위치와 공용 헤더 스타일을 복원한다. 겹침을 z-index로 가리지 않는다.

- 파일·저장 / 계정 / 앱 설치 그룹은 각자 열을 사용하고 **12px 간격**을 갖는다. 저장·계정 버튼 높이는 44px다.
- 저장 상태는 가용 너비에 맞춰 줄인다. 1100px 이하에서는 긴 저장본 이름부터 감추고 저장 중·완료 상태를 남긴다.
- 900px 이하에서는 프로필 이름·배지를 시각적으로 접고 44px 아바타 계정 버튼을 유지한다. 접근성 이름은 남긴다.
- 699px 이하에서는 헤더를 56px씩 두 줄로 나누고, 파일 메뉴가 화면 밖으로 나가지 않도록 오른쪽 정렬한다.
- 편집기 전용 `.editor-top` 범위에서만 적용한다. 저장 API·프로젝트 데이터·하우니 흐름은 변경하지 않았다.

## 수정 전후

동일한 로컬 합성 집과 `연2 고객` 테스트 계정, 하우니가 열린 958px 창이다.

수정 전:

![저장 버튼이 아바타와 겹치는 수정 전](editor-header-20261215/before-narrow.png)

수정 후(계정 키보드 포커스 표시 포함):

![12px 간격을 확보한 수정 후](editor-header-20261215/after-narrow.png)

실제 브라우저 확대 125%(설정에서 변경, 검수 후 100%로 복원):

![125%에서 아바타와 저장이 분리되는 화면](editor-header-20261215/after-125.png)

## 실제 브라우저 검수

Ego Lite, 격리된 SQLite와 개발 서버 `http://127.0.0.1:8067`을 사용했다. 운영 집이나 사용자 원본을 수정하지 않았다.

| 확인 | 결과 |
|---|---|
| 너비 1440 / 958 / 901 / 900 / 800 / 700 / 699 / 390 / 320px | 저장·계정·아바타 최소 8px 분리, 버튼과 포커스 여백이 헤더/뷰포트 안에 있음 |
| 넓은 창·좁은 창, 하우니 열기/닫기 | 한 줄에서는 12px 간격 유지 |
| 실제 125% 확대, 하우니 열기/닫기 | CSS 뷰포트 766 / 1440px, DPR 1.25 확인. 겹침·잘림 없음 |
| 프로필 포인터 클릭 | 계정 메뉴만 열림, 저장 클릭/수동 저장 요청 0건 |
| Tab 이동 | 파일 메뉴 → 저장 → 계정 순서로 각각 접근 |
| 포커스 표시 | 저장·계정의 4px 외곽 표시가 서로 버튼을 침범하지 않음 |
| 저장 클릭 / Ctrl+S | 각각 수동 저장 HTTP 201, `저장 중…` → `저장됨` 상태 확인 |
| 긴 저장본 이름 | 상태 문구 가시성 유지. 9개 너비에서 DOM Range로 확인 |
| 모바일 파일·계정 메뉴 | 320px에서도 화면 안에 열림, 기존 메뉴 동작 유지 |
| 편집기 이탈 후 재진입 | 시작 화면 헤더의 원래 flex/64px 복원, 동일 계정 노드/메뉴 유지, 재진입 후 헤더 정상 |
| 프로젝트 상태 | 저장·키보드 검수 전후 `scene_state` 동일 |

125% 화면은 기본 스크린샷 API의 확대 시 캡처 잘림을 피하려고 Ego의 CDP `Page.captureScreenshot`으로 전체 실제 뷰포트를 캡처했다. 이미지 편집은 하지 않았다.

## 테스트

- `tests/e2e/editor_header.mjs`: 실제 Ego DOM에서 겹침·클릭 대상·버튼 크기·헤더/포커스 경계를 검사. 수정 전 실패, 수정 후 통과.
- `node --check apps/web/js/editorheader.js` / `remodel.js`: 통과.
- `node --test --test-concurrency=4 tests/web/*.test.mjs`: **1536 통과, 4 skip, 실패 0**.
- 전체 Python `pytest --all -n2`: **6127 통과, 12 skip, 3 xfail**, Windows WSL `bash.exe` 경로 문제 7건 실패. 저장소 지침대로 Git Bash를 PATH 앞에 놓아 실패 7건을 포함한 배포·팀 스크립트와 헤더 관련 검사를 재실행했다.
- 최종 `pytest --all -n0 tests/integration/test_deploy.py tests/integration/test_team_setup.py tests/unit/test_web_guide.py`: **57 통과, 실패 0**. 헤더 태그를 `div`로 바꾼 데 따른 기존 정적 검사 4건의 추출 경계도 갱신했으며, 검사 내용은 유지했다.
- `git diff --check`: 통과. `GRAPHIFY_BACKEND=none graphify update .`: 완료.

전체 Python 최초 실행의 환경 실패를 단일 실행 전체 통과로 표기하지 않는다. 최종 재검사에서는 남은 실패가 없다.

## 변경 파일과 로컬 증거

- `apps/web/js/editorheader.js`: 기존 헤더 노드 이동·정리.
- `apps/web/js/remodel.js`: 편집기 진입/이탈 연결, 중첩 header를 피하는 컨테이너.
- `apps/web/redesign.css`: 편집기 전용 grid·반응형·클릭/포커스 공간.
- `apps/web/sw.js`: 최초 shell v336, 최종 jaegon 통합 후 v345. 새 모듈 캐시 목록 유지.
- `tests/e2e/editor_header.mjs`, `tests/unit/test_web_guide.py`: 기하 회귀 검사 및 기존 헤더 검사 유지.
- 이 문서와 `editor-header-20261215/`의 수정 전후 화면.

원시 기하·입력·상태 전환·실제 125% 증거와 실행 로그는 로컬 `C:/Users/aicam/Documents/Codex/2026-12-07/https-github-com-2jaegon-lg-housetwin-2/work/editor-header-qa-20261215/`에 남겼다. 인증 세션과 개발 DB는 git에 넣지 않았다.

사용 스킬: ECC `tdd-workflow`, `verification-loop`, `git-workflow`, `ego-browser`. 운영 머지·배포는 실행하지 않았다.

## 머지 요청 후 재검증

- 사용자 머지 승인 후 `650fc115`와 통합하고 전체 Python `--all -n2`를 다시 실행했다. **6143 통과, 12 skip, 3 xfail, 실패 0**(24분 37초). 이번 실행은 처음부터 Git Bash 경로를 적용했다.
- 실행 중 추가된 `68817c2f`(PR #218)도 보존해 통합했다. 헤더 자체의 변경은 없고 계정 저장본 목록, 맞춤장 API 입력, 문 패널 등 기존 변경을 유지한다. 서비스워커 버전 충돌만 v343으로 정리했다.
- 최신 전체 웹: **1543 통과, 4 skip, 실패 0**.
- Ego Lite에서 통합 후 320–1440px 9개 너비, 계정 메뉴·Tab 순서, 실제 125% 확대의 넓은/좁은 창과 하우니 열기/닫기를 다시 확인했다. 확대 설정은 100%로 복원했다.
- 추가된 PR #218의 계정·맞춤장 API와 저장 헤더·배포 관련 Python 검사는 **83 통과, 실패 0**. 전체 Python 실행 이후의 변경은 이 추가 검사와 최신 전체 웹으로 확인했으며, 두 실행의 기준을 구분해 기록한다.
- 원시 로그: `python-merge-all.log`, `python-latest-delta-final.log`, `web-latest.log`, `merge-header-smoke.json`, `merge-125-smoke.json`.
- 이후 추가된 `a253a15f`(PR #217·#220)의 벽 실측·화면 정리도 보존했다. CSS 끝에 추가된 두 블록은 각각의 미디어 규칙을 닫아 모두 유지했고, 서비스워커는 v345로 정리했다. 관련 Python **137 통과**, 최종 웹 **1546 통과 / 4 skip / 실패 0**. 최종 Ego 9개 너비·계정 메뉴·Tab과 실제 125%(757/1440px, 하우니 개폐)도 통과했다. 로그는 `python-final-delta-345.log`, `web-final-345.log`에 남겼다.
