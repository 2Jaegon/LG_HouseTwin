# 다음 작업

- **상태 (2026-12-02):** BEI3AN-E v01(BEI3ANHLE·BLE·PLE) 전달 완료. 웹개발자가 등록해 정상 표시를 확인함(사용자 전달). 공용 파이프라인(`run_family.py`)으로 바꾸고 BEI3AN-E로 다시 만들어 같은 결과임을 확인함.
- **이번 대상 (2026-12-02 사용자 지정):** 순수 인덕션 20개만 만든다. 하이라이트·하이브리드·포터블은 빼고, 이 목록 밖 SKU는 만들지 않는다.
  - 2026년 출시 3개: BEI3HKHLE, BEI3HKBLE, BEI3HKSLE
  - 기존 전달본 3개: BEI3ANHLE, BEI3ANBLE, BEI3ANPLE (BEI3AN-E, 공용 GLB 1개, 완료)
  - 인기 보완 14개: BEF3AMB4E, BEF3ASMLE, BEI3QKBLOE, BEI3AMBLOE, BEI3QEBLOE, BEI3ASMLOE, BEF3ANHLE, BEF3ANHLOE, BEI3QMBLOE, BEI3HRBLE, BEF3ASMLOE, BEI3AMB4E, BEI3HSBLE, BEI3QKHLOE
- **진행 순서:**
  1. 남은 17개를 공식 근거로 형상 그룹으로 묶어 `docs/modeling/induction/targets.json`에 기록한다(그룹·SKU·근거·순서·상태).
  2. 그룹 하나를 새 세션 하나에서 `run_family.py`로 만든다. 그룹 순서와 진행 상태는 targets.json을 따른다.
- **첫 작업:** 해당 그룹의 사용설명서를 `https://www.lge.co.kr/support/manuals/searchManualDriverList.lgajax?modelCode=<SKU>&type=manual` 로 찾고, 설치·규격 항목만 읽는다.

## 토큰 절약 방식 (2026-12-02 합의)
1. **모델(형상) 하나 = 새 세션 하나.** 이 파일과 `progress.json`만 읽고 시작한다. 대화가 길어지면 다시 읽는 비용이 가장 크다.
2. **스크립트는 새로 쓰지 않는다.** 새 모델에서 쓰는 파일은 아래 4개뿐이다.
   - `models/lg/induction/<FAM>/metadata/geometry-spec.json`: 치수와 근거
   - `models/lg/induction/<FAM>/metadata/build-config.json`: SKU·색·재질·문구·검수 설정 (BEI3AN-E 파일을 복사해서 고친다)
   - `tools/modeling/induction/prints/<FAM>.py`: 유리 인쇄 배치 `draw(c)` (`print_lib.py` 도구 사용)
   - 설치 규칙 `metadata/installation/<SKU>.json` 과 `references/sources.json`: `bei3an_e_install.py` 를 `<fam>_install.py` 로 복사해 값만 바꾼다
3. **실행은 한 줄로 한다.** 각 단계는 결과를 파일에 쓰고 한 줄 요약만 출력한다.
   - `python tools/modeling/induction/run_family.py <FAM>` (전부)
   - 단계만 골라서: `python tools/modeling/induction/run_family.py <FAM> print,blender,inspect`
   - 실패 로그는 `_local/work/<FAM>/<단계>.log`. 필요한 줄만 `grep` 해서 본다
4. **이미지는 한 장만 본다.** 외관 확인은 `_local/work/<FAM>/contact-sheet.jpg`(비교 9장을 합친 것) 한 장으로 하고, 문제가 있는 구도만 따로 연다.
5. **웹 검수는 설치 방식이 새로울 때만 브라우저로 한다.** 나머지는 `inspect` 단계의 variant·크기 검사로 대신한다.
6. **공식 사양 수집처럼 단순 반복은 저렴한 모델의 서브에이전트에 맡긴다.** 결과는 JSON 파일로 받는다.
7. 이번 작업과 관계없는 커넥터·플러그인은 꺼 두면 매 답변 고정 비용이 준다 (앱 설정, 사용자 선택).

## 전체 카탈로그 SKU 묶음 (참고용. 사양표 기준 어림, 사진 대조 전. 이번 대상은 위 20개뿐)
| 크기 | 화구 | 유리 | SKU 수 | 예 |
|---|---|---|---|---|
| 580×520 | 3구 | 세라믹+강화 | 15 | BEF3ANBL, BEF3ANHL, BEF3ANPL, BEF3WBQT, BEI3ANBL, BEI3ANBLO … |
| 575×515 | 3구 | 세라믹 | 7 | BEI3ASB2OE, BEI3ASB4E, BEI3GQK, BEI3HRBLE, BEI3HSBLE, BEI3QEBLOE … |
| 575×515 | 3구 | 미라듀어 | 6 | BEF3AMB4, BEF3MQ1, BEI3AMB4, BEI3AMB4E, BEI3AMBLOE, BEI3QMBLOE |
| 580×520 | 3구 와이드존 | 세라믹+강화 | 5 | BEF3ANBLE, BEF3ANHLE, BEF3ANHLOE, BEF3ANPLE, BEF3ANSLE |
| 575×515 | 3구 | 모노라인 | 4 | BEF3ABBLE, BEF3ABWLE, BEI3ABBLE, BEI3ABWLE |
| 575×515 | 3구 | 매트라인 | 3 | BEI3ASML, BEI3ASMLE, BEI3ASMLOE |
| 580×520 | 3구 | 세라믹 | 3 | BEI3HKBLE, BEI3HKHLE, BEI3HKSLE |
| 575×515 | 3구 와이드존 | 매트라인 | 2 | BEF3ASMLE, BEF3ASMLOE |
| 575×515 | 3구 | 클리어트랜스 | 2 | BEI3ASS4E, BEI3CSQE |
| 575×515 | 3구 와이드존 | 미라듀어 | 1 | BEF3AMB4E |
| 300×410×40 | 1구 포터블 | 세라믹 | 1 | HEI1V9E (제작 여부 사용자 결정 필요) |

조작부 배치가 다르면 같은 묶음 안에서도 형상(인쇄)을 나눈다. 실제 모델 수는 12~20개로 본다.

## 재개할 때 먼저 확인
1. `git log --oneline -5` (브랜치 `taeboshim`)와 `git status`
2. `docs/modeling/induction/progress.json`
3. 로컬 원문은 `_local/lge/`에 있다. 없으면 `python tools/modeling/induction/lge_pdp.py _local/lge/pdp.json <slug>...`로 다시 받는다. 사진 다운로드는 사용자에게 먼저 묻는다
4. BEI3AN 설명서: http://gscs-manual.lge.com/CVZ/MFL71922909/ko-kr/main.html (topic_9 설치, topic_34 규격, topic_11 프리스탠딩)

## 작업 환경
- Fusion 2706.1.17 + Autodesk 공식 Fusion MCP (`http://127.0.0.1:27182/mcp`, Fusion 기본 설정 > General > API에서 켬). `fusion`·`reopen` 단계 전에 Fusion이 켜져 있어야 한다
- Blender 5.3 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`, 다른 경로면 환경 변수 `BLENDER`)

## 정해진 방식
- 로컬 커밋은 단계마다, push는 매번 확인 후.
- LG 공식 PDF·사진은 `_local/`에만 두고 레포에는 링크와 위치(topic·그림 파일명)만 기록한다.
- 웹 검수는 jiye 브랜치를 임시 worktree로 받아 로컬에서만 띄운다. jiye에는 커밋하지 않는다.
- 설치 규칙은 해당 SKU 설명서(M1) 값만 쓴다. 공통 가이드(G1)는 모델 표기가 다르면 대조용으로만 남긴다.
- ZIP 이름: build-config.json `package.web_zip`·`source_zip`. 여러 모델을 한 ZIP으로 묶을지, 공유 위치를 어디로 할지는 아직 정하지 않았다.
