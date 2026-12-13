# 다음 작업

- **대상 20개 모두 완료 (2026-12-03):** 사용자가 정한 순수 인덕션 20개 SKU를 10개 모델로 v01 까지 만들었다(전부 치수 최대 편차 0.05 mm·설치 시험 통과·외관 90). 새 그룹 작업은 없다. 아래 '남은 일'은 모두 사용자 결정이 필요해 시작하지 않았다.
- **상태 (2026-12-02):** BEI3AN-E v01(BEI3ANHLE·BLE·PLE) 전달 완료. 웹개발자가 등록해 정상 표시를 확인함(사용자 전달). 공용 파이프라인(`run_family.py`)으로 바꾸고 BEI3AN-E로 다시 만들어 같은 결과임을 확인함.
- **그룹 1 완료 (2026-12-02):** BEI3HK-E v01(BEI3HKHLE·BLE·SLE). 외관 각 90, 치수 최대 편차 0.05 mm, 설치 시험 통과, 브라우저 검수는 생략(GLB 검사로 대신). ZIP은 `_local/dist/HouseTwin-LG-Induction-BEI3HK-E-{web,source}-v01.zip`. 웹개발자 전달·등록은 사용자 확인 대기.
- **그룹 2 완료 (2026-12-02):** BEI3QK-OE v01(BEI3QKBLOE·QKHLOE). AN-E 형상·화구 표시선 그대로, 인쇄에서 끓음 알림 블록만 뺌. 외관 각 90, 치수 최대 편차 0.05 mm, 설치 시험 통과, 브라우저 검수 생략(GLB 검사로 대신). ZIP은 `_local/dist/HouseTwin-LG-Induction-BEI3QK-OE-{web,source}-v01.zip`. 웹 카탈로그 기존 임시 GLB `BEI3QK-team-r1-335922.glb` 교체용. 웹개발자 전달·등록은 사용자 확인 대기.
- **그룹 3 완료 (2026-12-02):** BEF3ANHL-E v01(BEF3ANHLE·ANHLOE). AN-E 형상 그대로, 인쇄만 와이드존 화구 표시(경계선 3줄 + 전·후면 + 표시 + 우측 18 cm)와 조작부 WIDE 아이콘. 같은 색 variant 2개도 그대로 처리됨(재질 2개로 따로 매핑). 외관 각 90, 치수 최대 편차 0.05 mm, 설치 시험 통과, 설치 구성이 BEI3AN-E와 같아(M910·M909 설치 글 비교, 설치 그림 바이트 동일) 브라우저 검수 생략. ZIP은 `_local/dist/HouseTwin-LG-Induction-BEF3ANHL-E-{web,source}-v01.zip`. 기존 임시 GLB가 SKU마다 달라(HLE `BEF3AN-b23-c113df.glb`는 BLE·PLE·SLE와 공유라 남김, HLOE `BEF3AN-O-b24-f144bd.glb`) `package_family.py`가 `replaces_file`을 SKU별 dict로도 받게 고침(앞 3개 그룹 결과 같음 확인). 웹개발자 전달·등록은 사용자 확인 대기.
- **그룹 4 완료 (2026-12-02):** BEI3QH-E v01(BEI3QEBLOE·QMBLOE·HRBLE·HSBLE). 검정 575×515 첫 형상: 이음선 없는 검은 유리 한 장(모서리 R6.5 사진 추정), 본체·타공·환기구는 AN-E 값. 유리 전체가 variant(세라믹 블랙 3·미라듀어 1, metal 0.5로 QM 보랏빛 반사). 유리 제작사 마크만 SKU별이라 인쇄에서 빼고 그룹은 나누지 않음. 외관 각 90, 치수 최대 편차 0.05 mm, 설치 시험 통과, 브라우저 검수 생략(설치 구성 같음, viewer.js loadVariant 가 부위 무관함을 코드로 확인). ZIP은 `_local/dist/HouseTwin-LG-Induction-BEI3QH-E-{web,source}-v01.zip`. 기존 임시 GLB: QE·QM `BEI3QE-QM-b25-5d7e14.glb`, HR·HS 각 batch08 파일(variant 새로 넣음). 공용 스크립트: 한 장 유리·모서리 둥글기(fusion_build), variant 부위 자동(blender_render_qa), SKU별 비교 사진 `photos.per_sku`(run_family·qa_family), 프리스탠딩 '다른 모델' 시험 AA↔AD(qa_family). 앞 4개 그룹 다시 만들어 결과 같음. 웹개발자 전달·등록은 사용자 확인 대기.
- **그룹 5 완료 (2026-12-02):** BEI3A-LOE 를 두 모델로 나눔: BEI3AMBL-OE v01(BEI3AMBLOE, 미라듀어)·BEI3ASML-OE v01(BEI3ASMLOE, 매트라인). BEI3QH-E 형상 그대로 + 인쇄에 끓음 알림 블록. 공용 GLB로 먼저 만들어 보니 ASMLOE 88점(매트라인 사진은 모서리가 약 1.4배 둥글고 인쇄 대비가 절반쯤인데 variant는 유리 재질만 바꿈)이라 나눔(geometry-spec `derived_from.group_split`). AMBL-OE 모서리 R6.5·인쇄 회색 120, ASML-OE 모서리 R9.0·인쇄 회색 60·거칠기 0.45. 외관 각 90, 치수 최대 편차 0.05 mm, 설치 시험 통과, 브라우저 검수 생략(설치 구성 BEI3AN-E와 같음, M909 같은 그림). ZIP은 `_local/dist/HouseTwin-LG-Induction-{BEI3AMBL-OE,BEI3ASML-OE}-{web,source}-v01.zip`. 기존 임시 GLB: AMBLOE `BEI3AMBLO-b20-9fb68f.glb`, ASMLOE `BEI3ASML-O-b22-039a3c.glb`(둘 다 variant 새로 넣음). 공용 스크립트 변경 없음(SKU별 재질 per_sku 를 넣었다가 나눈 뒤 되돌림, 넣은 상태로 앞 5개 그룹 결과 같음 확인). 웹개발자 전달·등록은 사용자 확인 대기.
- **그룹 6 완료 (2026-12-03):** BEF3ASML-E v01(BEF3ASMLE·ASMLOE, 매트라인 와이드존). BEI3ASML-OE 형상·재질·인쇄 회색 60 그대로, 모서리만 R9.5(같은 구도 사진 비교로 BEI3ASMLOE 의 약 1.07배), 인쇄는 와이드존 표시(경계선 3줄 + 전·후면 + 표시 + 우측 18 cm)·WIDE 아이콘을 이 SKU 사진으로 새로 잼(나머지 인쇄는 BEI3ASMLOE 사진과 이동 0.25 mm 이하). 두 SKU 공식 사진이 바이트 동일·재질 같음이라 나누지 않고 공용 GLB 하나(variant 2개). ASMLOE 갤러리는 m02 치수 그림 때문에 번호가 하나씩 밀려 `photos.per_sku` 로 사선 m04·옆 m05. 외관 각 90, 치수 최대 편차 0.05 mm, 설치 시험 통과, 브라우저 검수 생략(설치 구성 같음, M910 그림 = M909 그림). ZIP은 `_local/dist/HouseTwin-LG-Induction-BEF3ASML-E-{web,source}-v01.zip`. 기존 임시 GLB(jiye e0b686b): ASMLE `BEF3A-team-r1-5f524b.glb`(BEF3AMB4E 와 공유라 남김), ASMLOE `BEF3ASML-O-b24-67edf4.glb`(variant 새로 넣음). 공용 스크립트 변경 없음. 웹개발자 전달·등록은 사용자 확인 대기.
- **그룹 7 완료 (2026-12-03):** BEI3AMB4-E v01(BEI3AMB4E, 미라듀어 + 금속 프레임). 제품 외형 575×515 가 프레임 바깥(사진 외곽 비 1.117)이고 유리는 552×492. 프레임 폭 11.5·안쪽 4 mm → 바깥 2 mm 비탈·바깥 R8.5·안쪽 각짐, 모두 사진 추정(설명서·사양표에 프레임 치수 없음, 재질은 PDP 이미지 설명 '금속성 테두리'). 유리·본체는 BEI3AMBL-OE 값, 인쇄는 BEI3AMBL-OE 구성을 이 SKU 사진에 1차 맞춤(0.99배, AMBLOE 사진도 같음) + 제작사 마크. 인쇄 회색·선 폭은 렌더와 사진을 **같은 축척(1.06 px/mm)**으로 줄여 맞췄다(원본 해상도 비교는 인쇄를 2배 넘게 밝게 만듦, `print_lib` 테두리 회색 150 문제는 `prints/BEI3AMB4-E.py` 에서 처리). 외관 90(28/24/18/12/8), 치수 최대 편차 0.05 mm, 설치 시험 통과, 브라우저 검수 생략(프레임이 외형 안·유리 윗면 아래라 설치 구성 같음). ZIP은 `_local/dist/HouseTwin-LG-Induction-BEI3AMB4-E-{web,source}-v01.zip`. 기존 임시 GLB `BEI3A-framed-b19-5720fd.glb` 는 BEI3ASB4E 와 공유라 남김. 공용 스크립트: `fusion_build.py` 선택 부품 `glass_frame`, `qa_family.py` 제품 외형 = 유리 ∪ 프레임(앞 8개 모델 회귀 같음). 웹개발자 전달·등록은 사용자 확인 대기.
- **그룹 8 완료 (2026-12-03, 마지막):** BEF3AMB4-E v01(BEF3AMB4E, 미라듀어 + 금속 프레임 + 와이드존). 형상은 BEI3AMB4-E 그대로(유리 552×492 + 프레임 폭 11.5·4→2 비탈·R8.5). BEF3AMB4E m01 을 같은 방법·같은 코드로 재 프레임 폭 11.3~12.1(BEI3AMB4E 11.0~12.1)·바깥 모서리 0.98배라 값을 바꾸지 않음, 프레임·유리 색도 RGB 1 이내 같음. 인쇄는 BEF3ASML-E 와이드존 구성(경계선 3줄 + 전·후면 + 표시 + 우측 18 cm, WIDE 아이콘, 끓음 알림)을 이 SKU 사진에 1차 맞춤(x 0.9901·+2.80, y 0.9913·+2.10, 잔차 0.53 mm 이하) + BEI3AMB4-E 회색·선 폭 0.4·제작사 마크(같은 축척 사진 대비가 BEI3AMB4E 와 같음). 외관 90(28/24/18/12/8, 첫 렌더), 치수 최대 편차 0.05 mm, 설치 시험 25건 통과, 브라우저 검수 생략(형상 BEI3AMB4-E 와 같고 설치 값이 BEF3ASMLE 와 같은 M910 칸). ZIP은 `_local/dist/HouseTwin-LG-Induction-BEF3AMB4-E-{web,source}-v01.zip`. 기존 임시 GLB `BEF3A-team-r1-5f524b.glb` 는 BEF3ASMLE 와 공유(둘 다 교체하면 쓰는 키 없음, 삭제는 웹개발자 판단). 공용 스크립트: `package_family.py` 가 원본 ZIP 에 인쇄 배치가 불러 쓰는 prints 파일도 넣음(모델 결과와 무관, 다른 8개 모델 ZIP 목록 같음). 웹개발자 전달·등록은 사용자 확인 대기.
- **이번 대상 (2026-12-02 사용자 지정):** 순수 인덕션 20개만 만든다. 하이라이트·하이브리드·포터블은 빼고, 이 목록 밖 SKU는 만들지 않는다.
  - 2026년 출시 3개: BEI3HKHLE, BEI3HKBLE, BEI3HKSLE
  - 기존 전달본 3개: BEI3ANHLE, BEI3ANBLE, BEI3ANPLE (BEI3AN-E, 공용 GLB 1개, 완료)
  - 인기 보완 14개: BEF3AMB4E, BEF3ASMLE, BEI3QKBLOE, BEI3AMBLOE, BEI3QEBLOE, BEI3ASMLOE, BEF3ANHLE, BEF3ANHLOE, BEI3QMBLOE, BEI3HRBLE, BEF3ASMLOE, BEI3AMB4E, BEI3HSBLE, BEI3QKHLOE
- **진행 순서:**
  1. ✅ (2026-12-02 완료) 남은 17개를 공식 근거로 형상 그룹 8개로 묶어 `docs/modeling/induction/targets.json`에 기록했다(그룹·SKU·근거·순서·상태).
  2. 그룹 하나를 새 세션 하나에서 `run_family.py`로 만든다. 그룹 순서와 진행 상태는 targets.json의 `order`·`status`를 따른다. Fusion이 한 대라 동시에 돌리지 않는다.
- **다음 그룹:** 없음(20개 완료). 아래는 그룹 8 시작 때 적은 안내(기록용): `BEF3AMB4-E` (BEF3AMB4E, 마지막 order 8, 프레임 + 와이드존, **사진 대조 필요**). 형상은 `models/lg/induction/BEI3AMB4-E/metadata/geometry-spec.json` 을 복사해 `parts.glass_frame`(폭·높이·모서리, fusion_build 가 그대로 만듦)과 build-config `materials.base.frame_metal`·`parts.GlassFrame` 을 그대로 쓰고, BEF3AMB4E m01 에서 같은 방법(`glass_frame.w_src`·`outer_corner_r_src`)으로 폭·모서리만 다시 확인한다. 인쇄는 `prints/BEF3ASML-E.py` 와이드존·WIDE 아이콘 방식에 `prints/BEI3AMB4-E.py` 의 회색·선 폭·테두리 색 처리·제작사 마크를 쓴다(대비는 같은 축척 비교). 설명서는 M910, 설치 스크립트는 `bef3asml_e_install.py` 가 가깝다. jiye e0b686b: BEF3AMB4E 는 `BEF3A-team-r1-5f524b.glb` 를 BEF3ASMLE 와 같이 쓰므로(variant BEF3AMB4E.AKOR) 교체 안내에 함께 적는다.
- **첫 작업(그룹 제작 세션):** 해당 그룹의 사용설명서 설치·규격 항목만 읽는다. 설명서 HTML은 위처럼 `_local/lge/manuals/`에 있다(없을 때만 `https://www.lge.co.kr/support/manuals/searchManualDriverList.lgajax?modelCode=<SKU>&type=manual` 로 찾는다).
- **그룹 표** (한 줄에 한 그룹). 자기 그룹의 근거·차이점은 targets.json에서 그 그룹만 읽는다: `python -X utf8 -c "import json;t=json.load(open('docs/modeling/induction/targets.json',encoding='utf-8'));print(json.dumps(t['groups'][0],ensure_ascii=False,indent=1))"` (괄호 안 숫자는 순서-1)

| 순서 | family_id | SKU(수) | BEI3AN-E 형상 재사용 | 사진 대조 필요 | 상태 | 한 줄 요약 |
|---|---|---|---|---|---|---|
| 1 | BEI3HK-E | BEI3HKHLE·HKBLE·HKSLE (3) | 재사용 | 불필요 | **완료 v01** | 흰색 580×520, 끓음 알림 블록 없음, 우측 표시선 위치 다름 |
| 2 | BEI3QK-OE | BEI3QKBLOE·QKHLOE (2) | 재사용 | 불필요 | **완료 v01** | AN-E와 같고 끓음 알림 블록만 없음 |
| 3 | BEF3ANHL-E | BEF3ANHLE·ANHLOE (2) | 재사용 | 불필요 | **완료 v01** | 흰색 580×520 와이드존, WIDE 아이콘 |
| 4 | BEI3QH-E | BEI3QEBLOE·QMBLOE·HRBLE·HSBLE (4) | 새 geometry | 불필요 | **완료 v01** | 검정 575×515 표준 3구(검정 계열 첫 그룹), 끓음 알림 없음 |
| 5 | BEI3A-LOE → BEI3AMBL-OE·BEI3ASML-OE | BEI3AMBLOE·ASMLOE (2) | 새 geometry(4번 공유) | 불필요 | **완료 v01** (두 모델로 나눔) | 4번과 같은 형상, 끓음 알림 블록 있음. 매트라인은 모서리 R9·인쇄 회색 60 |
| 6 | BEF3ASML-E | BEF3ASMLE·ASMLOE (2) | 새 geometry(5번 BEI3ASML-OE 공유) | 불필요 | **완료 v01** | 검정 575×515 와이드존, 매트라인, 모서리 R9.5 |
| 7 | BEI3AMB4-E | BEI3AMB4E (1) | 새 geometry | **필요** | **완료 v01** | 검정 575×515 + 금속 프레임(폭 11.5·비탈·R8.5, 사진 추정) |
| 8 | BEF3AMB4-E | BEF3AMB4E (1) | 새 geometry(7번 프레임) | **필요** | **완료 v01** | 프레임 + 와이드존 (형상 7번 그대로, 인쇄 6번 와이드존을 사진에 맞춤) |

- 그룹을 가르는 기준: 치수·화구 배치·조작부·설치 구성이 같으면 한 그룹. 다만 `run_family`는 가족 하나에 인쇄 하나만 쓰므로 인쇄(끓음 알림 블록·WIDE 아이콘·표시선)가 다르면 나눴다(5번은 오히려 매트라인 모서리·인쇄 밝기 차이로 두 모델로 나눴다, targets.json `split_into`). 설치 구성(빌트인 + 케이스 별도 판매)은 BEI·BEF 모두 같아 기준이 되지 않았다.
- 설명서·도면·사진은 이미 `_local/`에 받아 두었다: 설명서 `_local/lge/manuals/MFL71922909·910·911/`(HTML·도면 SVG), 사진 `_local/lge/gallery/<SKU>_large-mNN.jpg`(사용자 승인 후 91장). 새 세션은 다시 받지 않는다. 비교에 쓸 사진 번호는 targets.json `photo_needs`.

## 남은 일 (모두 사용자 결정 필요 — 시작하지 않음)
1. **push:** 브랜치 `taeboshim` 의 로컬 커밋(그룹 1~8)을 원격에 올릴지.
2. **웹 전달·등록과 브라우저 확인:** 그룹 1~8 ZIP(`_local/dist/`)을 웹개발자에게 넘기고 jiye `apps/web/models/products/index.json` 에 등록할지. 브라우저 검수는 모든 그룹에서 생략(GLB 검사로 대신)했으므로 등록 뒤 화면 로딩·색 전환·검은 유리/금속 프레임 밝기 확인이 필요하다. 옛 임시 GLB 정리(예: `BEF3A-team-r1-5f524b.glb` 는 BEF3ASMLE·BEF3AMB4E 둘 다 교체하면 쓰는 키 없음)도 웹개발자 판단.
3. **외관 사람 검토:** 외관 점수는 모두 AI 채점(90). 각 모델 `qa/compare/`(ZIP 안)와 `_local/work/<FAM>/contact-sheet.jpg` 를 사람이 한 번 봐야 한다. 특히 프레임 모델 2개(BEI3AMB4-E·BEF3AMB4-E)의 프레임 폭·비탈·색은 사진 추정이다.
4. **ZIP 묶음·공유 위치:** 모델별 ZIP 20개(웹·원본 각 10)를 하나로 묶을지, 어디(팀 공유 위치)에 둘지 정하지 않았다.
5. **매트라인 모서리 R9.0/R9.5:** BEI3ASML-OE 는 R9.0, BEF3ASML-E 는 R9.5(같은 구도 사진 비교로 1.07배)로 둘 다 사진 추정이다. 실제로 같은 유리라면 하나로 맞출지 정해야 한다(공식 치수 없음).
6. **BEI3AMB4-E 원본 ZIP 다시 묶기:** v01 원본 ZIP 에 `prints/BEI3AMBL-OE.py`(인쇄 배치가 불러 씀)가 빠져 ZIP 만으로는 인쇄 텍스처를 다시 못 만든다. `package_family.py` 는 고쳤으니 `run_family.py BEI3AMB4-E package` 로 다시 묶으면 되지만(파일 1개 추가, 모델 결과 같음) 전달본이 바뀌므로 사용자 확인 후.

## 토큰 절약 방식 (2026-12-02 합의)
1. **모델(형상) 하나 = 새 세션 하나.** 이 파일과 `progress.json`만 읽고 시작한다. 대화가 길어지면 다시 읽는 비용이 가장 크다.
2. **스크립트는 새로 쓰지 않는다.** 새 모델에서 쓰는 파일은 아래 4개뿐이다.
   - `models/lg/induction/<FAM>/metadata/geometry-spec.json`: 치수와 근거
   - `models/lg/induction/<FAM>/metadata/build-config.json`: SKU·색·재질·문구·검수 설정 (BEI3AN-E 파일을 복사해서 고친다)
   - `tools/modeling/induction/prints/<FAM>.py`: 유리 인쇄 배치 `draw(c)` (`print_lib.py` 도구 사용)
   - 설치 규칙 `metadata/installation/<SKU>.json` 과 `references/sources.json`: `bei3an_e_install.py` 를 `<fam>_install.py` 로 복사해 값만 바꾼다 (M911 그룹은 `bei3qk_oe_install.py`, M910(BEF) 그룹은 `bef3anhl_e_install.py` 가 더 가깝다)
   - `package` 단계 전에 손으로 쓰는 파일 4개가 있어야 한다: `integration/README.md`, `integration/WEB-DEVELOPER-KO.md`, `qa/web-check.json`, `source/README-SOURCE.md`. 앞 그룹 것을 복사해 SKU·파일명·검수 방식만 고친다
   - 조작부 색은 공식 사진 m01 조작부 띠(뒤 끝 기준 455~475 mm·x 60~120 mm) 중앙값 sRGB로 잰다(`build-config.json` `color_measure`, 같은 방법으로 AN-E 값 재현됨)
   - M911 설치 그림(t_00184035_r2)은 `_local`에 없고 글자가 윤곽선이다. M909 그림과 같은 그림으로 확인해 판독값을 옮겼다(`bei3hk_e_install.py` FIG_NOTE). M910 설치 그림(t_00152692_r11)은 웹에서 메모리로만 읽어 M909 그림과 바이트까지 같음을 확인했다(`bef3anhl_e_install.py` FIG_NOTE)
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
