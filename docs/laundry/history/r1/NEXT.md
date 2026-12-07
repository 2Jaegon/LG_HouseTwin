# 재개 지점

작업 브랜치: `laundry/phase1-20261203`. 원래 식기세척기·냉장고 작업 사본은 그대로 둔다. 운영 배포·병합·푸시하지 않는다.

마지막 완료 단계: FX25EAR.AKOR2의 실제 편집기 SKU 교체/WMKITE 추천, 슬라이더 포커스 2300ms, 저장·새로고침 복원. 대표 FX25GAR + RD20ENER의 3가지 배치 모드 검수도 통과.

제작 파일은 3 SKU/2 고유 형상, 외관 승인 SKU는 0이다. QA 통과와 외관 목표·실제 설치 완료를 합치지 않는다.

바로 다음 작업:

1. `docs/laundry/visual/*-comparison.jpg`와 `visual-review.json`의 고정 배점을 읽고 공식 사진에 맞춘 카메라/조명, 상판·도장·유리, 다이얼/범례, 드럼 프레스·래치·필터를 개선한다. 닫힘·열림 각각90점 이상 전까지 외관 승인하지 않는다.
2. 정확 키트 장착 치수와 실제 문 기구 경로 근거를 확보한다. 공개 자료에서 현재 미확인이다. 임의 오프셋·본체 높이 합으로 설치를 통과시키지 않는다.
3. 후속 후보는 `candidates.json` 순서를 읽는다. 첫 후보는 현재 자료 기준 RD20KNTR.AKOR(2026-10, 공식 랭킹1). 아직 기존 형상 재사용 여부를 검토하지 않았다. 새 형상 수를 SKU 수로 계산하지 않는다.

검수 재실행(로컬 기존 Python/Node/Blender 환경 필요):

```powershell
python -X utf8 tools/laundry/test_installation.py
python -X utf8 tools/laundry/test_portable.py
python -X utf8 tools/laundry/apply_local.py --web-root tmp/housetwin-dev
& '..\housetwin-redesign\.venv-local\Scripts\python.exe' -X utf8 tools/laundry/test_service.py
node tools/laundry/browser_qa.cjs
node tools/laundry/browser_extended.cjs
```

웹 검수 서버는 localhost4194 전용이다. 정지했으면 `tmp/housetwin-dev/tools/serve_housetwin.py`를 기존 가상환경으로 실행한다. 도면은 합성이고 실제 사용자의 세탁실이 아니다.
