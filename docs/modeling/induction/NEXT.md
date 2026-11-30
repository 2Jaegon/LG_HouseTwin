# 다음 작업

- **지금 작업할 SKU:** BEI3ANHLE · BEI3ANBLE · BEI3ANPLE (형상 그룹 후보 `BEI3AN-E`, 대표 1종)
- **열어야 할 파일:** `models/lg/induction/BEI3AN-E/metadata/installation/BEI3ANHLE.json` (공식 치수·설치 규칙), `_local/lge/gallery_urls.json` (공식 사진 주소)
- **이어서 할 첫 작업:** 사용자 허락을 받은 뒤 공식 갤러리 사진 15장(약 240KB)을 `_local/lge/gallery/`에 받고, 세 색상의 조리부·조작부·테두리 모양이 같은지 대조한다. 같으면 Fusion 형상 제작으로 간다.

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
