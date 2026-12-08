# 재개 지점

작업 브랜치: `laundry/phase1-20261203`. 원래 식기세척기·냉장고 작업 사본은 그대로 둔다. 운영 배포·병합·푸시하지 않는다.

마지막 완료 단계는 `progress.json`과 `appearance-r2-report.md`를 기준으로 한다. R2는 조작부·드럼·래치·재질 보완 후 세 SKU 닫힘·열림 외관과 실제 개발 편집기 회귀 검수를 다시 진행한 버전이다.

R2 외관 검수 작업의 제작 파일은 3 SKU/2 고유 형상이다. 외관 점수, 웹 적용, 실제 설치 완료를 합치지 않는다. 이전 미달 점수와 비교는 `history/r1/`에 남겼다.

R3 추가: 누적 시각화 자산5 SKU/형상4개. 추가 FG24EN/RG20GN은 구매 시연용 파생 형상이며 외관90점 승인은 미완료다. 실제 편집기의 KX 구매 버튼 없음 / KG 세트 버튼만 / RG20GN 단품 제외와 저장 복원은 `web-qa/commerce-results.json`을 읽는다. 다음 확대 작업에서 두 신규 형상의 공식 사진 외관 검수·기구/매뉴얼 근거 확인을 먼저 진행한다. 판매 재확인은 `README-commerce-R3.md`의 절차를 따르고 설치 미확인은 유지한다.

바로 다음 작업:

1. 정확 키트 장착 치수와 실제 문 기구 경로 근거를 확보한다. 공개 자료에서 현재 미확인이다. 임의 오프셋·본체 높이 합으로 설치를 통과시키지 않는다. 이번 외관 사진 추정 치수도 시각화 전용이다.
2. 현장 실측과 전원·급수·배수·서비스 접근 조건을 수집한다. 현재 합성 검수실의 통과 항목으로 실제 현장의 설치를 보증하지 않는다. 하우니 어댑터의 실제 대화 UI 연결은 미검수다.
3. 후속 후보는 `candidates.json` 순서를 읽고 개별 SKU의 주문 가능 상태를 재확인한다. 첫 후보는 R1 자료 기준 RD20KNTR.AKOR(2026-10, 공식 랭킹1). 아직 기존 형상 재사용 여부를 검토하지 않았다. 새 형상 수를 SKU 수로 계산하지 않는다.

검수 재실행(로컬 기존 Python/Node/Blender 환경 필요):

```powershell
python -X utf8 tools/laundry/test_installation.py
python -X utf8 tools/laundry/test_portable.py
python -X utf8 tools/laundry/apply_local.py --web-root tmp/housetwin-dev
& '..\housetwin-redesign\.venv-local\Scripts\python.exe' -X utf8 tools/laundry/test_service.py
node tools/laundry/browser_qa.cjs
node tools/laundry/browser_extended.cjs
node tools/laundry/browser_appearance.cjs
python -X utf8 tools/laundry/verify_appearance_freeze.py
```

웹 검수 서버는 localhost4194 전용이다. 정지했으면 `tmp/housetwin-dev/tools/serve_housetwin.py`를 기존 가상환경으로 실행한다. 도면은 합성이고 실제 사용자의 세탁실이 아니다.
