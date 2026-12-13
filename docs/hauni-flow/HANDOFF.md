# 인수인계: 레퍼런스 → 하우니 색·마감 연결 (2026-12-13)

아래 상자를 새 세션에 그대로 붙여 넣으면 된다. 자세한 배경은 [REFERENCE_PLAN.md](REFERENCE_PLAN.md) 7·9·10장.

```text
LG HouseTwin(2Jaegon/LG_HouseTwin)의 레퍼런스 작업을 이어받아 끝내 줘.
CLAUDE.md, docs/hauni-flow/REFERENCE_PLAN.md(7·9·10장), docs/hauni-flow/HANDOFF.md를 먼저 읽어.

[지금 상태]
- 끝남: 사진 묶음을 DB에 넣는 기능(PR #162), 몰딩 도어(PR #164), 문 없는 선반장(원래 있음, parts.style=open)
- PR #163은 열려 있음(초안): 장·마감 목록 CSV, 디자인 프로필 15개와 고르는 계산, 팀원 CSV 작업표 들여오기
- 주방 40장 부위 분석이 든 새 묶음: Hauni_internal_design_library_342_L2_40_20261213.zip
  #163 코드로 읽히는 것은 확인함(부위 170줄, 연결 170줄). 아직 어느 DB에도 넣지 않음

[할 일: 이 순서대로]
1. PR #163 머지
   - origin/jaegon(#164 포함)까지 합쳐 두었고 관련 테스트 90개만 통과. 전체 테스트는 합친 뒤 안 돌렸음
   - uv run pytest --all 과 node --test --test-concurrency=4 tests/web/*.test.mjs 가 통과하면 gh pr merge 163 --merge
   - squash 금지, 브랜치 삭제 금지. 머지하면 API가 몇 초 재시작되니 시연 중에는 하지 않기
2. 새 묶음을 서버 DB에 넣기 (반드시 1번 다음. #163 전 코드는 CSV를 말없이 무시함)
   - cd ~/apps/lg-ax-builtin && uv run python -m core.reference_library <ZIP 경로>
   - 결과에 "annotated": 38 이 나오면 정상
3. 프로필 근거 잇기
   - data/finishes/design_profiles.json에서 새로 만든 5개(dp_white_walnut, dp_white_lightoak, dp_sage_oak, dp_navy_white, dp_beige_oak)를 분석 결과와 견주고, 맞는 사진 id를 잇거나 조합을 고치기
   - annotation_status가 visually_reviewed인 줄만 근거로 쓰기. 이것도 AI가 본 값이고 사람 검수는 0건임
   - 사진 id는 내부 기록용. API 응답에 나가지 않게 테스트로 막기
4. 하우니 '색·마감'에 연결 (L4, 핵심 작업)
   - 고객이 "화이트랑 우드 톤"이라고 하면 프로필 2~3개를 보여 주고, 고르면 설계안 장에 입히고, 되돌리기 한 번으로 복구
   - 배치안과 프로필은 따로 고르게 하기 (섞으면 3×3=9개가 됨)
   - 맞는 것이 하나면 하나만, 없으면 없다고 하기. 개수를 억지로 채우지 않기

[L4에서 쓸 것]
- 고르기: recommender/design_profile.py 의 rank(낱말 목록). 이미 있음. 새로 만들지 않기
- 입히기: core/service_asm_edit.py 의 assembly_palette, _asm_apply_palette
  지금은 kitchen_palettes.json의 palette_id만 받음. 새 프로필 5개는 palette_id가 없고 groups만 있어서 받을 길을 더해야 함
- 화면: apps/web/js/planflow.js, areadesign.js('색·마감' 단계), palettepicker.js(마감 카드가 이미 있음)
- 고객 낱말은 설계 초안의 finish 배열에 들어 있음

[L4에서 걸리는 것]
- 몰딩 도어(door_profile=shaker) 장은 손잡이가 steel·black·brass일 때만 허용됨. 프로필 대부분은 push나 groove_*라서 그대로 입히면 거절됨. 몰딩 도어 장은 손잡이를 지금 것으로 유지하는 식으로 처리하고 테스트하기
- 손잡이가 push에서 brass·black·steel로 바뀌면 앞으로 튀어나옴. 입힌 뒤 통로·문 열림 검사를 다시 돌리기

[지킬 것]
- 테스트 먼저 쓰기. 점수와 판정은 코드가 하고 LLM에 맡기지 않기
- 레퍼런스 사진과 출처 주소를 git, apps/web, API 응답에 넣지 않기 (342장 중 256장은 사용 허락 미확인)
- 웹 JS·CSS를 바꾸면 apps/web/sw.js VERSION 올리기 (지금 v301)
- 장이나 마감을 바꾸면 uv run python scripts/export_design_assets.py 를 돌려 CSV도 같이 커밋
- 새 작업은 #163 머지 뒤 최신 jaegon을 합친 본인 브랜치에서. taeboshim-layout-engine에는 push하지 않기

[끝난 기준]
- 주방 영역에서 "화이트랑 우드 톤" 입력 → 프로필 카드 → 적용 → 되돌리기 → 새로고침 뒤 유지까지 브라우저로 확인
- 몰딩 도어 장이 섞인 집에서도 적용됨
- 고객 화면에서 레퍼런스 사진 요청 0건
- 전체 테스트 통과, REFERENCE_PLAN.md와 STATUS.md 갱신, PR 올리기
```

## 나중에 해도 되는 것

- 주방 남은 128장 부위 분석, 거실 174장(L5).
- 사진 2장(`nr_96e1440f5a6a`, `fl_14434110104`)의 "몰딩 도어" 태그가 실제 사진과 다르다. 묶음의 `06_quality/L2_tag_correction_notes.csv`.
- OpenAI 키: 개발 PC 키는 잔액이 없고(429), 코드 기본 모델 `gpt-5-mini`는 종료됐다(`ai_style.py`, `ai_reference.py`, `photoreal_check.py`). 잔액을 채운 뒤 대체 모델을 시험하고 바꾼다. 서버 키는 확인하지 못했다.
- Gemini가 혼잡하면(503) 하우니가 규칙으로 읽는데, "배관은 안 건드렸으면 해요"를 공사 범위로 읽지 못한다(`core/hauni_draft.py` `read_patch`).
