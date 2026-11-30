# 다음 작업

- **지금 작업할 SKU:** BEI3AN-E v01 전달 완료 (BEI3ANHLE·BLE·PLE). 다음은 설치 구성이 다른 모델 1종 — 후보 BEF3ANHLE (와이드존, 같은 580x520 계열) 또는 BEI3AMB4E (575x515, 다른 설명서 항목)
- **열어야 할 파일:** `docs/modeling/induction/inventory.json` (다음 후보의 공식 URL), `tools/modeling/induction/` (BEI3AN-E 파이프라인을 복사해 시작)
- **이어서 할 첫 작업:** 웹개발자 피드백을 먼저 확인하고, 다음 후보의 사용설명서 목록을 `searchManualDriverList.lgajax?modelCode=<SKU>&type=manual` 로 찾아 설치 항목을 읽는다.

## 재개할 때 먼저 확인
1. `git log --oneline -5` (브랜치 `taeboshim`)와 `git status`
2. `docs/modeling/induction/progress.json`의 `last_completed_stage`
3. 로컬 원문은 `_local/lge/`에 있다. 없으면 `python tools/modeling/induction/lge_pdp.py _local/lge/pdp.json <slug>...`로 다시 받는다.
4. 설명서 원문: http://gscs-manual.lge.com/CVZ/MFL71922909/ko-kr/main.html (topic_9 설치, topic_34 규격, topic_11 프리스탠딩)

## 작업 환경
- Fusion 2706.1.17 + Autodesk 공식 Fusion MCP (`http://127.0.0.1:27182/mcp`, Fusion 기본 설정 > General > API에서 켬)
- Blender 5.3 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`, 백그라운드 실행)

## 정해진 방식
- 로컬 커밋은 단계마다, push는 매번 확인 후.
- LG 공식 PDF·사진은 `_local/`에만 두고 레포에는 링크와 위치(topic·그림 파일명)만 기록한다.
- 웹 검수는 jiye 브랜치를 임시 worktree로 받아 로컬에서만 띄운다. jiye에는 커밋하지 않는다.
- 설치 규칙은 해당 SKU 설명서(M1) 값만 쓴다. 공통 가이드(G1)는 모델 표기가 다르면 대조용으로만 남긴다.
