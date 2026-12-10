# 이중 커튼 편집기 검수 기록 (2026-12-09)

설계: `docs/curtain-double-2026-12-09.design.md` · 계획: `docs/curtain-double-2026-12-09.plan.md` (Task 10)

## 어떻게 봤나

- 실제 HouseTwin 편집기에서 봤다. 워크트리 코드로 `uv run lgb-api`(포트 8031)를 켜고 내장 브라우저(1440×900)로 열었다.
- 집: `data/samples/apt_living_kitchen.usdz`로 만든 p_001. 스캔 창은 win1 2.8 m(동쪽 벽 x=7.8)와 win2 1.0 m(북쪽 벽)이고 문은 d1이다. 직접 넣은 창 pl_002는 꾸미기에서 넣었다.
- 화면을 보면서 디버그 훅으로 저장 값과 GLB 노드 위치를 같이 읽었다.
  - `__lgbCurtains()`: 저장된 커튼 기록
  - `__lgbCurtainInfo(id)`: 그려진 열림 정도와 겉 색
  - `__lgbCurtainNode(id, 노드 이름)`: 실제 노드의 위치, 보임 여부, 모임(morph) 정도
- 스크린샷은 저장소 밖 `HouseTwinCurtainRef/out/qa/`에 있다. 아래 표의 파일 이름이 그 폴더 기준이다.
- 한계: 검수하는 동안 브라우저 창이 가려져 있어서 화면이 1초에 한 번쯤만 다시 그려졌다(requestAnimationFrame 감속).
  - 그래서 움직임은 프레임마다 값이 한 방향으로만 가는지, 노드가 숨지 않는지로 판단했다.
  - 60 fps에서 눈으로 매끄러운지는 보지 못했다.
  - 한 프레임에 0.25초까지만 진행하므로, 기록된 한 걸음(최대 0.276 m)은 이 감속 때문에 커진 값이다.

## 결과

| 항목 | 결과 | 확인한 내용 | 스크린샷 |
|---|---|---|---|
| ① 창에만 설치 | 통과 | '커튼 달기'를 누른 뒤 벽·바닥·문을 누르면 "창문을 골라 주세요"만 나오고 커튼은 생기지 않았다. 2.8 m 창을 누르면 그 창에 달렸다(천장형, 레일 높이 2400 mm, 레일 3920 mm, 속 14칸·겉 13칸씩). 패널에 '시공 확인 전'이 뜬다. | qa1-armed-pick-window.jpg, qa1-placed-on-2.8m-window.jpg |
| ② 속·겉·모두 여닫기 | 통과 | 아래 표 참고. | qa2-inner-open.png, qa2-both-open.png, qa2-outer-half.png |
| ③ 폭이 다른 창 | 통과 | 아래 표 참고. 창 목록에 "(커튼 있음)"과 "직접 넣은 창 1.2 m"가 뜬다. | qa3-three-windows-panel.jpg, qa3-user-window-1.2m-relinked.png |
| ④ 옆 장과 간섭 | 통과(문장은 판정 바꿈) | 아래 표 참고. 물건을 놓자마자 다시 계산됐다. | qa4-tall-cabinet-both-states.jpg, qa4-upper-cabinet-user-window.jpg |
| ⑤ A창 겉 색만 | 통과 | 2.8 m 창 겉을 차콜로 바꾸면 그 커튼만 #4b4946으로 그려진다. 나머지 두 커튼 겉은 #e8dcc3(크림), 속은 모두 아이보리 그대로다. 저장 값도 win1만 charcoal이고 나머지는 cream이다. | qa5-window-A-charcoal-only.jpg |
| ⑥ 새로 고침 뒤 복원 | 통과 | 아래 표 참고. | (값 비교) |

② 속·겉·모두 여닫기 (2.8 m 창 커튼)

| 누른 버튼 | 확인한 내용 |
|---|---|
| 속만 열기 | 저장 값이 속 1·겉 0이고, 겉 노드는 움직이지 않았다. |
| 겉만 열기 | `Outer_L_M00` x가 −0.140 → −1.465 m로 한 방향으로만 움직였다. 모임 정도는 1까지 갔고, 높이(y)·깊이(z)는 그대로, 모든 노드가 보였다. 속 노드는 그대로였다. |
| 모두 닫기 | 속·겉 둘 다 0까지 한 방향으로 줄었다. |
| 겉 반 | 0.5, x −0.803 m |
| 연달아 누르기 | 0.3초 안에 겉 닫기 → 열기 → 닫기를 누르면 마지막 닫힘으로 끝났다. 되돌아간 프레임도 숨은 노드도 없었고, 서버 저장 값은 0이었다. |

패널의 % 표시도 같이 바뀐다.

③ 폭이 다른 창

| 창 | 레일 | 칸 수 |
|---|---|---|
| 스캔 창 1.0 m (3D에서 눌러 닮) | 1400 mm | 5칸씩 |
| 직접 넣은 창 1.2 m | 1680 mm, 옆 여유 240 mm씩 | 6칸씩 |

직접 넣은 창 커튼은 스캔 벽 안쪽 면(z 0.05)에 붙었고, 정면 방향은 (0, 1)이었다.

④ 옆 장과 간섭

| 놓은 물건 | 뜬 문장 |
|---|---|
| 키큰장 pl_003 (직접 넣은 창 오른쪽 벽, 꾸미기에서 배치) | "닫아도 열어도 오른쪽 키큰장에 닿아요" |
| 상부장 pl_004 (800×700×350, 밑면 1.45 m, 창 왼쪽 벽) | "닫아도 열어도 왼쪽 상부장에 닿아요" |

계획은 이 경우에 "열면 … 걸려요"가 나온다고 적었지만, 문장을 바꿨다(아래 '판정' 참고).

⑥ 새로 고침 뒤 복원

- 새로 고침 전후의 저장 상태가 같았다: 대상 창, 속·겉 열림, 겉 색, 상태, 레일 길이.
- 첫 프레임부터 저장된 값(겉 0.5, 차콜)으로 그렸다. 닫혔다가 다시 열리는 재생은 없었다.

추가 항목

| 항목 | 결과 | 확인한 내용 | 스크린샷 |
|---|---|---|---|
| 창 크기 바꾸기 | 통과 | 직접 넣은 창을 1.2 → 1.6 m로 늘리면 레일이 1680 → 2240 mm, 옆 여유가 240 → 320 mm, 칸이 6 → 8개로 바뀐다(`Outer_L_M06`이 새로 보임). 원단을 늘리는 배율은 쓰지 않았다. | — |
| 창 지우기 → 다시 연결 | 통과 | 직접 넣은 창(pl_001)을 지우면 그 커튼은 3D에서 숨고 "연결한 창이 없어졌어요. 다시 연결해 주세요"가 뜬다. 패널의 '손볼 커튼' 목록에서 골라 '다시 연결'로 pl_002에 옮겼다. | qa3-user-window-1.2m-relinked.png |
| 완전 개방 어려움 | 통과 | 방 모서리에서 0.1 m 떨어진 1.0 m 창(시험용, 확인 뒤 지움)에 달았다. 왼쪽 여유가 80 mm로 줄고 "완전 개방 어려움: 열어도 왼쪽 80 mm·오른쪽 0 mm를 가려요"가 떴다. 같은 화면에서 같은 문장은 "… (2곳)"으로 묶였다. | open-limited-corner-window.jpg |
| 벽 상단형 레일 | 통과 | 1.0 m 창을 '벽 상단형'으로 바꾸면 레일 높이가 2400 → 1950 mm(창 위 1800 + 150), 원단 길이가 1910 mm가 된다. 브래킷 3개(`Rail_Bracket_01` 보임)가 생긴다. | mount-wall-top-1.0m.png |
| 속커튼 비침 (정면) | 통과 | 속 닫힘·겉 열림에서 속커튼 너머로 창틀이 보인다. | sheer-front.jpg |
| 속커튼 비침 (사선 0~40°, 10° 간격) | 통과 | 각도마다 6초 기다린 뒤 1.5초 간격으로 두 번 찍었고, 다섯 각도 모두 두 장이 화소까지 같았다(평균 차이 0.0). 카메라를 옮긴 직후 첫 장만 평균 9~12(255 기준) 달랐다. 그림자·조명이 자리 잡는 한 번의 변화이고, 오가며 깜빡이지는 않는다. | sheer-oblique-00.png ~ sheer-oblique-40.png |

## 판정

- **④ 문장:** 계획은 창 옆 상부장에 "열면 … 걸려요"를 기대했다. 하지만 닫힌 천은 레일 전체 길이(창 옆 여유 포함)를 벽에서 264 mm 깊이로 덮고, 모인 천은 레일 양 끝을 284 mm 깊이로 덮는다. 그래서 창 옆 벽에 붙인 장은 닫힘·열림 둘 다에 닿는다.
  - 이때는 "닫아도 열어도 …에 닿아요"로 쓴다.
  - "열면 … 걸려요"는 앞면이 벽에서 264~284 mm인 물건에만 나온다. 이 경우는 단위 테스트(`cab_right`)로 확인했고 편집기에서는 보지 못했다.

## 못 한 것

- **`tests/e2e/curtain_flow.js` 미실행.** 이 PC에 Playwright가 없다(전역·로컬 모두). 설치·브라우저 다운로드는 허락 없이 하지 않았다. 문법 검사(`node --check`)만 통과했다. Playwright가 있는 PC에서 `node tests/e2e/curtain_flow.js http://localhost:<포트>`로 돌린다.
- **천장 높이를 모르는 집(need_ceiling): 편집기 미검수.** 샘플 집은 스캔 천장 높이가 있어 이 길을 탈 수 없었다. 서비스 테스트(`tests/integration/test_curtain_service.py`)로만 확인했다. 편집기에서는 숨은 커튼이 '손볼 커튼' 목록에 뜨는 것까지만 봤다(다시 연결 경우).
- **외형 점수(속 70/72, 겉 74/76, 세트 71/72): GLB 검수 완료 / HouseTwin 편집기 미검수.** 점수는 Blender 비교 렌더로 매겼다. 편집기에서는 같은 GLB가 그려지는 것과 비침만 봤다.
- 60 fps에서 눈으로 본 움직임: 위 '한계' 참고.

## Fusion 레일 간격 (2026-12-10)

Fusion 2706.1.17에서 HouseTwinCab 애드인을 켜고 `fusion_job.py`를 돌렸다. **통과.**

- 보낸 것: 기준 레일 3,000 mm·윗면 2,300 mm에서 벽, 속·겉 레일, 양쪽 속·겉 모인 천 뭉치. 바디 7개.
- Fusion이 다시 잰 치수: 7개 모두 코드 상자와 차이 0 mm.
- 겹침: 없음. 전체 크기 x −1,700 ~ 1,700, 높이 0 ~ 2,300, 깊이 −100(벽 뒤) ~ 283.9 mm.
- 원본 f3d·STEP·PNG는 원본 ZIP의 `fusion/`에 넣었다.
- 설계에 적은 브래킷과 닫힌 물결 외곽은 이 작업에 없다. 레일·모인 천의 간격만 Fusion으로 확인했다.

돌리다 고친 것 (애드인 `tools/fusion/HouseTwinCab/builder.py`, 맞춤장 작업도 같이 쓴다):

| 문제 | 고친 내용 | 확인 |
|---|---|---|
| 이 Fusion 버전은 루트 부품 이름을 바꿀 수 없어 작업이 "root component name cannot be changed"로 실패했다. | 이름은 표시용이라 못 바꾸면 그대로 둔다. | Fusion에서 실패 2번 본 뒤 고쳐 다시 돌려 통과 |
| 결과의 전체 크기 최댓값이 각 바디의 최솟값 모서리로 계산됐다(x 1,085처럼 작게 나옴). 판정에는 안 쓰는 값이다. | 최댓값 모서리로 계산한다. | 다시 돌려 x 1,700·높이 2,300 확인 |
| 애드인이 켜져 성공해도 앞선 "미검수(애드인 꺼짐)" 파일이 남았고, 전달 ZIP의 QA.md는 없는 `result.json`을 찾았다. | 실행마다 앞선 상태 파일을 지우고, QA.md는 `result-summary.json`을 넣는다. | `test_fusion_run_replaces_the_stale_addin_off_status`, `test_addin_off_run_drops_an_old_result`, `test_qa_uses_fusion_result_when_fusion_ran` |

## 전달 ZIP

`tools/furniture/curtain_ref/package.py`로 만들었고, 저장소 밖 `HouseTwinCurtainRef/zip/`에 있다.

- 참고 사진·비교 시트·다른 렌더는 넣지 않았다.
- `--refs`로 참고 사진 세 장의 내용(sha256)도 대조했고, 같은 파일은 없었다.

`HouseTwin_Curtain_DoubleWave_web_20261209.zip` (약 1.1 MB)

| 파일 | 크기 | 내용 |
|---|---|---|
| double_wave.glb | 952,836 B | 커튼 GLB (저장소 `apps/web/models/curtains/`와 같은 파일) |
| double_wave.png | 271,594 B | 썸네일 (Blender 렌더) |
| colors.json | 632 B | 겉 색 6가지와 기본색 |
| mount-spec.json | 약 2.6 KB | 장착 기준: 원점, 레일 깊이, 높이 규칙, 확장 규칙, 노드 이름, 모양 키 순서 |
| catalog-entry.json | 3,044 B | 사양 파일 `data/curtains/double_wave.json` 그대로 |
| README.md | 약 5 KB | 적용 안내 (`tools/furniture/curtain_ref/README.md`) |
| QA.md | 약 15 KB | GLB 검수, Fusion 상태, 점수, 이 기록 |

`HouseTwin_Curtain_DoubleWave_source_20261209.zip` (약 1.2 MB)

| 파일 | 크기 | 내용 |
|---|---|---|
| double_wave.blend | 143,706 B | Blender 원본 |
| fusion/curtain_double_wave.f3d, .step, .png | 108,702 B, 43,617 B, 282,237 B | Fusion 원본, STEP, 등각 그림 |
| fusion/job.json, fusion/result-summary.json | 1,564 B, 515 B | Fusion에 보낸 상자 작업과 결과(문제 0건) |
| textures/inner_weave.png, outer_weave.png, outer_normal.png | 212,273 B, 135,796 B, 402,119 B | 노이즈로 만든 직조 텍스처 (사진 픽셀 안 씀) |
| REBUILD.md | 약 1.5 KB | 다시 만드는 순서와 명령 (README의 '다시 만들기') |

## 검수하다 고친 것

| 문제 | 고친 내용 | 테스트 |
|---|---|---|
| 꾸미기로 넣은 창은 `wall_id` 없이 저장된다. 그래서 옆 여유가 0으로 계산돼 '완전 개방 어려움'이 잘못 떴다. | 창이 놓인 스캔 벽을 위치·방향으로 찾아 쓴다(`_wall_under`). 숨긴 벽이나 벽에서 떨어진 창은 찾지 않는다. | `test_user_window_saved_without_wall_id_still_uses_the_scan_wall_it_sits_on` |
| 벽에 붙인 옆 장은 닫힌 천과 모인 천에 다 닿는데, "닫으면 …"만 떴다. | 둘 다 닿으면 한 줄 "닫아도 열어도 {왼쪽·오른쪽} {이름}에 닿아요"로 쓴다. | `test_cabinet_against_wall_beside_window_says_it_blocks_both_closed_and_open` |
| 같은 문장(다른 물건)이 여러 줄 떴다. | 한 줄로 묶고 "(n곳)"을 붙인다. | `tests/web/curtain.test.mjs` |
| 숨은 커튼(다시 연결·천장 입력 필요)을 화면에서 고를 길이 없었다. | 커튼을 고르지 않은 패널에 '손볼 커튼' 목록을 둔다. | `tests/web/curtain.test.mjs` |
| 편집기가 2초마다 다시 읽은 뒤에도 창 목록의 "(커튼 있음)"과 열림 %가 그대로였다. | 다시 읽을 때 커튼 패널도 새로 그린다. | 편집기에서 확인 |
| 검수용 읽기 훅이 없었다. | 커튼 레이어에 `node(id, name)`(읽기 전용)를 두고 `__lgbCurtainNode`로 연다. | `tests/web/curtain3d.test.mjs` |

## 최종 검토 뒤 고친 것

브랜치 전체를 새 눈으로 한 번 더 검토했다. 쓰는 사람이 바로 겪는 문제 네 가지를 테스트 먼저(실패 확인 → 고침 → 통과)로 고쳤다. 모두 서버 계산만 바뀌어 웹 파일과 서비스 워커 버전은 그대로다.

| 문제 | 고친 내용 | 테스트 |
|---|---|---|
| 옆 여유가 넉넉한 약 4.3 m 넘는 창은 확장까지 붙이면 레일이 6 m를 넘어 "6 m 넘는 레일은 아직 지원하지 않아요"로 막혔다. 여유가 없는 같은 창은 놓였다. | 양쪽 확장을 같이 줄여 6,000 mm에 맞추고, 모자란 만큼은 완전 개방 어려움으로 알린다. 창 폭만으로 6 m를 넘을 때만 막는다. 4.5 m 창: 레일 6,000 mm, 확장 750·750, 겉 가림 90·90 mm. | `test_wide_window_with_side_room_shortens_extensions_instead_of_blocking` |
| 문 열림 공간을 간섭 검사에 넣지 않았다(설계에는 있음). | `_light_env`의 `door_sweeps`(스캔 문 열림·출입 공간, 가전 문 앞 공간)를 가구 상자와 같이 검사한다. | `test_door_swing_beside_window_is_checked` |
| 직접 단 문이 창 옆에 있어도 레일과 모인 천이 문 앞까지 나갔다. | 같은 벽 줄의 직접 단 문·창도 스캔 문·창처럼 레일 끝 멈춤 자리로 본다. | `test_user_door_beside_window_stops_the_rail` |
| 커튼 단 스캔 창 자리에 벽·문·창을 새로 달아도 커튼이 그대로 그려졌다. 새 창을 덮어 단 경우에는 창 목록에 둘 다 떠 한 창에 두 세트를 달 수 있었다. | 웹·3D와 같은 규칙(`replaced_openings`)으로 바뀐 스캔 창을 없어진 창으로 본다. 커튼은 다시 연결로, 창 목록에서는 뺀다. | `test_wall_built_over_curtained_window_needs_relink`, `test_user_window_over_scan_window_is_listed_once` |

샘플 집(p_001)의 커튼 세 개는 다시 계산해도 상태·문장이 그대로였다(창 옆에 문이 없고, 바뀐 창도 없다).
