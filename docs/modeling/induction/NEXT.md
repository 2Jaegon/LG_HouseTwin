# 다음 작업

- **지금 작업할 SKU:** BEI3ANHLE · BEI3ANBLE · BEI3ANPLE (형상 그룹 후보 `BEI3AN-E`, 대표 1종)
- **열어야 할 파일:** `docs/modeling/induction/inventory.json` (세 SKU의 공식 URL·사양표 값)
- **이어서 할 첫 작업:** LG 고객지원에서 BEI3ANHLE 설치 설명서·제품 치수 도면을 찾아 링크·페이지를 `models/lg/induction/BEI3AN-E/references/sources.json`에 기록한다.

## 재개할 때 먼저 확인
1. `git log --oneline -5` (브랜치 `taeboshim`)와 `git status`
2. `docs/modeling/induction/progress.json`의 `last_completed_stage`
3. 로컬 원문은 `_local/lge/`에 있다. 없으면 `python tools/modeling/induction/lge_pdp.py _local/lge/pdp.json <slug>...`로 다시 받는다.

## 작업 환경
- Fusion 2706.1.17 + Autodesk 공식 Fusion MCP (`http://127.0.0.1:27182/mcp`, Fusion 기본 설정 > General > API에서 켬)
- Blender 5.3 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`, 백그라운드 실행)

## 정해진 방식
- 로컬 커밋은 단계마다, push는 매번 확인 후.
- LG 공식 PDF·사진은 `_local/`에만 두고 레포에는 링크와 페이지만 기록한다.
- 웹 검수는 jiye 브랜치를 임시 worktree로 받아 로컬에서만 띄운다. jiye에는 커밋하지 않는다.
