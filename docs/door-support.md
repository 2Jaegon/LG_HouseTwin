# 가전 3D 모델 문 열림 지원 표

`tools/catalog/door_support.py`가 만든다. 모델·컨트롤러가 바뀌면 `uv run python tools/catalog/door_support.py`로 다시 쓴다.

편집기에서 가전을 고르고 3D 위 메뉴의 **문 열기**를 누르면 문·서랍마다 닫힘 · 중간 · 완전 열림(식기세척기는 자동문열림도)을 고를 수 있다.
'웹 개폐 확인'이 아닌 문 달린 모델은 '이 모델은 문 열림 미리보기 준비 중'만 보이고 버튼은 없다. 문 없는 제품군은 문 열기 메뉴가 아예 없다.
각도는 전달받은 모델의 화면 재현값이다. LGE.COM 공식 최대 각도가 있는 문만 °를 적고 나머지는 '미리보기'로 적는다. 문 열림 상태는 설치 판정에 쓰지 않는다.

## 요약

| 구분 | 모델 수 | 뜻 |
|---|---:|---|
| 웹 개폐 확인 | 48 | rigs/<SKU>.json(경첩·서랍) + 웹 컨트롤러(handoff.js) 있음. 편집기에 놓고 문마다 열고 닫아 봤다 (`tests/e2e/door_all.js`) |
| 애니메이션 재연결 | 0 | GLB 안에 열림 클립이 있어 문 부위에 잇기만 하면 된다 |
| GLB 재내보내기 필요 | 183 | 문짝 이름의 노드는 있는데 경첩 원점·축·각도가 없다. 노드 이름만 본 것이라 문짝만 떨어져 있는지는 원본으로 확인 |
| 자료 부족 | 79 | 문이 몸통과 한 덩어리(또는 문짝 노드를 못 찾음). 문을 뗀 원본과 경첩 자료가 있어야 한다 |
| 해당 없음 | 118 | 문 없는 제품군 |

카탈로그에는 있지만 3D 모델이 아직 없는 제품은 이 표에 없다 (3D 모델이 오면 다시 만든다).

## 문 달린 제품 (모델별)

| 제품군 | 모델명 | 상태 | GLB | 문짝으로 보이는 노드 | 필요한 것 |
|---|---|---|---|---|---|
| 식기세척기 | DEE6BGE | 웹 개폐 확인 | `DEE6BGE-interactive-6225ad.glb` | rigs/DEE6BGE.json | — |
| 식기세척기 | DEE6EWE | 웹 개폐 확인 | `DEE6EWE-interactive-02fc61.glb` | rigs/DEE6EWE.json | — |
| 식기세척기 | DFE5BGE | 자료 부족 | `DFE5-b33-56f3f0.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/DFE5BGE.json |
| 식기세척기 | DFE6BGE | 자료 부족 | `DFE6-b33-ccc931.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/DFE6BGE.json |
| 식기세척기 | DFE6BGHE | 자료 부족 | `DFE6-b33-ccc931.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/DFE6BGHE.json |
| 식기세척기 | DUB61TBE | 웹 개폐 확인 | `DUB61TBE-interactive-7e061d.glb` | rigs/DUB61TBE.json | — |
| 식기세척기 | DUE1BGL1E | 웹 개폐 확인 | `DUE1BGL1E-interactive-6c9fc2.glb` | rigs/DUE1BGL1E.json | — |
| 식기세척기 | DUE1BGLE | 웹 개폐 확인 | `DUE1BGLE-interactive-4634e8.glb` | rigs/DUE1BGLE.json | — |
| 식기세척기 | DUE2BGE | 자료 부족 | `DUE2-b46-552e5a.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/DUE2BGE.json |
| 식기세척기 | DUE4BGE | 웹 개폐 확인 | `DUE4BGE-interactive-8cfefd.glb` | rigs/DUE4BGE.json | — |
| 식기세척기 | DUE4BGL1E | 웹 개폐 확인 | `DUE4BGL1E-interactive-caa52c.glb` | rigs/DUE4BGL1E.json | — |
| 식기세척기 | DUE5BGE | 웹 개폐 확인 | `DUE5BGE-interactive-49d9df.glb` | rigs/DUE5BGE.json | — |
| 식기세척기 | DUE5BGHE | 웹 개폐 확인 | `DUE5BGHE-interactive-66643f.glb` | rigs/DUE5BGHE.json | — |
| 식기세척기 | DUE5BGL1E | 웹 개폐 확인 | `DUE5BGL1E-interactive-835dcf.glb` | rigs/DUE5BGL1E.json | — |
| 식기세척기 | DUE5BGL2E | 웹 개폐 확인 | `DUE5BGL2E-interactive-676e1f.glb` | rigs/DUE5BGL2E.json | — |
| 식기세척기 | DUE5MBL2E | 웹 개폐 확인 | `DUE5MBL2E-interactive-150fb7.glb` | rigs/DUE5MBL2E.json | — |
| 식기세척기 | DUE6BG | 자료 부족 | `DUE6Legacy-batch12-439c3b.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/DUE6BG.json |
| 식기세척기 | DUE6BGE | 웹 개폐 확인 | `DUE6BGE-interactive-0fe0e0.glb` | rigs/DUE6BGE.json | — |
| 식기세척기 | DUE6BGL1E | 웹 개폐 확인 | `DUE6BGL1E-interactive-43410a.glb` | rigs/DUE6BGL1E.json | — |
| 식기세척기 | DUE6BGL2E | 웹 개폐 확인 | `DUE6BGL2E-interactive-0d5fa7.glb` | rigs/DUE6BGL2E.json | — |
| 식기세척기 | DUE6BGL3E | 웹 개폐 확인 | `DUE6BGL3E-interactive-7bb69d.glb` | rigs/DUE6BGL3E.json | — |
| 식기세척기 | DUE6BGLE | 웹 개폐 확인 | `DUE6BGLE-interactive-049164.glb` | rigs/DUE6BGLE.json | — |
| 식기세척기 | DUE6EWL2E | 웹 개폐 확인 | `DUE6EWL2E-interactive-0ed4a5.glb` | rigs/DUE6EWL2E.json | — |
| 식기세척기 | DUE6GLE | 웹 개폐 확인 | `DUE6GLE-interactive-8e1a69.glb` | rigs/DUE6GLE.json | — |
| 식기세척기 | DUE6GLHE | 웹 개폐 확인 | `DUE6GLHE-interactive-33a2e9.glb` | rigs/DUE6GLHE.json | — |
| 식기세척기 | DUE6PFL3E | 웹 개폐 확인 | `DUE6PFL3E-interactive-3edaf4.glb` | rigs/DUE6PFL3E.json | — |
| 건조기 | RD20ENER | GLB 재내보내기 필요 | `RD20-b26-fc524b.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/RD20ENER.json(최대 각도, 공식 값이면 출처) |
| 건조기 | RD20GNGR | GLB 재내보내기 필요 | `RD20-b26-fc524b.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/RD20GNGR.json(최대 각도, 공식 값이면 출처) |
| 건조기 | RD20KNTR | GLB 재내보내기 필요 | `RD20KNTR-reuse-r1-f1994f.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/RD20KNTR.json(최대 각도, 공식 값이면 출처) |
| 건조기 | RD20WNR | GLB 재내보내기 필요 | `RD20-b26-fc524b.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/RD20WNR.json(최대 각도, 공식 값이면 출처) |
| 건조기 | RD21ENR | GLB 재내보내기 필요 | `RD21ENR-b23-d21ac5.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/RD21ENR.json(최대 각도, 공식 값이면 출처) |
| 건조기 | RD21ESER | GLB 재내보내기 필요 | `RD21ESER-reuse-r1-5abe7e.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/RD21ESER.json(최대 각도, 공식 값이면 출처) |
| 건조기 | RD21GSGR | GLB 재내보내기 필요 | `RD21ESER-reuse-r1-5abe7e.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/RD21GSGR.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | A202S | 웹 개폐 확인 | `A202S-interactive-e50598.glb` | rigs/A202S.json | — |
| 냉동고 | A202W | 웹 개폐 확인 | `A202W-interactive-76d5cf.glb` | rigs/A202W.json | — |
| 냉동고 | DF165ME | GLB 재내보내기 필요 | `DF165-b46-26f729.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/DF165ME.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | DF165MH | GLB 재내보내기 필요 | `DF165-b46-26f729.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/DF165MH.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y321GB3S | GLB 재내보내기 필요 | `Y321-b40-d8b828.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y321GB3S.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y321MW3S | GLB 재내보내기 필요 | `Y321-b40-d8b828.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y321MW3S.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y321SS3S | GLB 재내보내기 필요 | `Y321-b40-d8b828.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y321SS3S.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y323MEF | GLB 재내보내기 필요 | `Y323MEF-reuse-r1-14f64e.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y323MEF.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y324GB3 | GLB 재내보내기 필요 | `Y324-b41-2f49e1.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y324GB3.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y324GB5 | GLB 재내보내기 필요 | `Y324-b41-692534.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y324GB5.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y324GB7 | GLB 재내보내기 필요 | `Y324GB7-reuse-r1-e55c23.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y324GB7.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y326GB3 | GLB 재내보내기 필요 | `Y326-b41-342f9c.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y326GB3.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y326GB7 | GLB 재내보내기 필요 | `Y326-b41-342f9c.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y326GB7.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y326GG3 | GLB 재내보내기 필요 | `Y326-b41-63bd9f.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y326GG3.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y326GG7 | GLB 재내보내기 필요 | `Y326-b41-63bd9f.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y326GG7.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y326GQ3 | GLB 재내보내기 필요 | `Y326-b41-63bd9f.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y326GQ3.json(최대 각도, 공식 값이면 출처) |
| 냉동고 | Y326GQ7 | GLB 재내보내기 필요 | `Y326-b41-63bd9f.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Y326GQ7.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z321GC3CS | GLB 재내보내기 필요 | `Z321-b40-24e995.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z321GC3CS.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z321SG3CS | GLB 재내보내기 필요 | `Z321-b40-24e995.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z321SG3CS.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z323MEF | GLB 재내보내기 필요 | `Z323MEF-reuse-r1-779380.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z323MEF.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z324GB5 | GLB 재내보내기 필요 | `Z324-b41-84af80.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z324GB5.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z324GB7 | GLB 재내보내기 필요 | `Z324-b41-832708.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z324GB7.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z326GB3 | GLB 재내보내기 필요 | `Z326-b41-863bc7.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z326GB3.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z326GB7 | GLB 재내보내기 필요 | `Z326-b41-863bc7.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z326GB7.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z326GG3 | GLB 재내보내기 필요 | `Z326-b41-a67c93.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z326GG3.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z326GG7 | GLB 재내보내기 필요 | `Z326-b41-a67c93.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z326GG7.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z326GQ3 | GLB 재내보내기 필요 | `Z326-b41-a67c93.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z326GQ3.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z326GQ7 | GLB 재내보내기 필요 | `Z326-b41-a67c93.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/Z326GQ7.json(최대 각도, 공식 값이면 출처) |
| 김치냉장고 | Z330MEEF11 | 자료 부족 | `Z330-b38-9b0608.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z330MEEF11.json |
| 김치냉장고 | Z330MQQF21 | 자료 부족 | `Z330-b38-9b0608.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z330MQQF21.json |
| 김치냉장고 | Z330MRRF21 | 자료 부족 | `Z330-b38-9b0608.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z330MRRF21.json |
| 김치냉장고 | Z334SGS171 | 자료 부족 | `Z334-b39-23b888.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z334SGS171.json |
| 김치냉장고 | Z386GBB221 | 자료 부족 | `Z386-b35-52ce76.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386GBB221.json |
| 김치냉장고 | Z386GBB281 | 자료 부족 | `Z386-team-r1-81e399.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386GBB281.json |
| 김치냉장고 | Z386GQQ261 | 자료 부족 | `Z386-b35-52ce76.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386GQQ261.json |
| 김치냉장고 | Z386GQQ281 | 자료 부족 | `Z386-team-r1-81e399.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386GQQ281.json |
| 김치냉장고 | Z386MEE221 | 자료 부족 | `Z386-team-r1-81e399.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386MEE221.json |
| 김치냉장고 | Z386MEE241 | 자료 부족 | `Z386-b35-52ce76.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386MEE241.json |
| 김치냉장고 | Z386MQQ221 | 자료 부족 | `Z386-b35-52ce76.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386MQQ221.json |
| 김치냉장고 | Z386SLL261 | 자료 부족 | `Z386-b35-52ce76.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386SLL261.json |
| 김치냉장고 | Z386SLL281 | 자료 부족 | `Z386-team-r1-81e399.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386SLL281.json |
| 김치냉장고 | Z386SVV261 | 자료 부족 | `Z386-b35-52ce76.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386SVV261.json |
| 김치냉장고 | Z386SVV281 | 자료 부족 | `Z386-team-r1-81e399.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z386SVV281.json |
| 김치냉장고 | Z484GAG172S | 자료 부족 | `Z484-team-r1-c534f3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z484GAG172S.json |
| 김치냉장고 | Z484GBB123 | 자료 부족 | `Z484-b35-57735b.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z484GBB123.json |
| 김치냉장고 | Z484GBB152 | 자료 부족 | `Z484-b35-57735b.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z484GBB152.json |
| 김치냉장고 | Z484GBB172 | 자료 부족 | `Z484-team-r1-c534f3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z484GBB172.json |
| 김치냉장고 | Z484GBB173 | 자료 부족 | `Z484-b35-57735b.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z484GBB173.json |
| 김치냉장고 | Z484GGA172S | 자료 부족 | `Z484-team-r1-c534f3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z484GGA172S.json |
| 김치냉장고 | Z484GGG172S | 자료 부족 | `Z484-team-r1-c534f3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z484GGG172S.json |
| 김치냉장고 | Z484GQQ123S | 자료 부족 | `Z484-b35-57735b.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z484GQQ123S.json |
| 김치냉장고 | Z484GQQ172S | 자료 부족 | `Z484-team-r1-c534f3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z484GQQ172S.json |
| 김치냉장고 | Z484SVV123S | 자료 부족 | `Z484-b35-57735b.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z484SVV123S.json |
| 김치냉장고 | Z495GBB212 | 자료 부족 | `Z495-b37-31bc04.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z495GBB212.json |
| 김치냉장고 | Z495GBB261 | 자료 부족 | `Z495-b37-31bc04.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z495GBB261.json |
| 김치냉장고 | Z495GBB271 | 자료 부족 | `Z495-b37-31bc04.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z495GBB271.json |
| 김치냉장고 | Z495GQQ251 | 자료 부족 | `Z495-b37-31bc04.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z495GQQ251.json |
| 김치냉장고 | Z495MQQ212 | 자료 부족 | `Z495-b37-31bc04.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z495MQQ212.json |
| 김치냉장고 | Z495MQQ261 | 자료 부족 | `Z495-b37-31bc04.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z495MQQ261.json |
| 김치냉장고 | Z495SVV271 | 자료 부족 | `Z495-b37-31bc04.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z495SVV271.json |
| 김치냉장고 | Z509MEEF33 | 자료 부족 | `Z509-b39-512790.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z509MEEF33.json |
| 김치냉장고 | Z509MHHF23 | 자료 부족 | `Z509-b39-512790.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z509MHHF23.json |
| 김치냉장고 | Z509MPSF13 | 자료 부족 | `Z509-b39-512790.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/Z509MPSF13.json |
| 전자레인지 | MW20CDN | GLB 재내보내기 필요 | `MW20-batch06-a04bc5.glb` | DoorBody, FullDoorGlass | 문 노드 DoorBody, FullDoorGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW20CDN.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW20GDN | GLB 재내보내기 필요 | `MW20-batch06-a04bc5.glb` | DoorBody, FullDoorGlass | 문 노드 DoorBody, FullDoorGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW20GDN.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW22CA | GLB 재내보내기 필요 | `MW22-batch10-314eec.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW22CA.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW23BD | GLB 재내보내기 필요 | `MW23Mirror-b48-449012.glb` | DoorBody, FullDoorGlass | 문 노드 DoorBody, FullDoorGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW23BD.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW23BDI | GLB 재내보내기 필요 | `MW23-mirror-1ef5c2.glb` | DoorBody, FullDoorGlass | 문 노드 DoorBody, FullDoorGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW23BDI.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW23BP | GLB 재내보내기 필요 | `MW23Window-b48-7dd26e.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW23BP.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW23BPI | GLB 재내보내기 필요 | `MW23-b34-1b6758.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW23BPI.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW23FD | GLB 재내보내기 필요 | `MW23FD-b48-74e321.glb` | DoorBody, FullDoorGlass | 문 노드 DoorBody, FullDoorGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW23FD.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW23FDI | GLB 재내보내기 필요 | `MW23-mirror-1ef5c2.glb` | DoorBody, FullDoorGlass | 문 노드 DoorBody, FullDoorGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW23FDI.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW23GD | GLB 재내보내기 필요 | `MW23Mirror-b48-449012.glb` | DoorBody, FullDoorGlass | 문 노드 DoorBody, FullDoorGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW23GD.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW23GDI | GLB 재내보내기 필요 | `MW23-mirror-1ef5c2.glb` | DoorBody, FullDoorGlass | 문 노드 DoorBody, FullDoorGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW23GDI.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW23WD | GLB 재내보내기 필요 | `MW23Window-b48-7dd26e.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW23WD.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW23WDI | GLB 재내보내기 필요 | `MW23-window-9f48a3.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW23WDI.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW25B | GLB 재내보내기 필요 | `MW25-batch09-21e0b3.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW25B.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW30BDN | GLB 재내보내기 필요 | `MW30-batch06-9d482e.glb` | DoorBody, FullDoorGlass | 문 노드 DoorBody, FullDoorGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW30BDN.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MW30EDN | GLB 재내보내기 필요 | `MW30-batch06-9d482e.glb` | DoorBody, FullDoorGlass | 문 노드 DoorBody, FullDoorGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MW30EDN.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MWE25HD | GLB 재내보내기 필요 | `MWE25-b34-83c169.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MWE25HD.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MWJ20EDN | GLB 재내보내기 필요 | `MWJ20-batch07-c50d1c.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MWJ20EDN.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MWJ23EI | GLB 재내보내기 필요 | `MWJ23I-batch07-d042ef.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MWJ23EI.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MWJ23PI | GLB 재내보내기 필요 | `MWJ23I-batch07-d042ef.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MWJ23PI.json(최대 각도, 공식 값이면 출처) |
| 전자레인지 | MWJ25E | GLB 재내보내기 필요 | `MWJ25-batch08-325b15.glb` | DoorBody | 문 노드 DoorBody의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MWJ25E.json(최대 각도, 공식 값이면 출처) |
| 오븐 | ML39BW | 자료 부족 | `ML39-Classic-b34-ad45fa.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/ML39BW.json |
| 오븐 | MLJ28ERN | 자료 부족 | `MLJ28-b34-429a60.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/MLJ28ERN.json |
| 오븐 | MLJ32ERS | GLB 재내보내기 필요 | `MLJ32ERS-reuse-r1-b244f5.glb` | door_0_lower_panel | 문 노드 door_0_lower_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MLJ32ERS.json(최대 각도, 공식 값이면 출처) |
| 오븐 | MLJ32EWSO | GLB 재내보내기 필요 | `MLJ32-b34-086fb3.glb` | door_0_lower_panel | 문 노드 door_0_lower_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MLJ32EWSO.json(최대 각도, 공식 값이면 출처) |
| 오븐 | MLJ32HRS | GLB 재내보내기 필요 | `MLJ32ERS-reuse-r1-b244f5.glb` | door_0_lower_panel | 문 노드 door_0_lower_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MLJ32HRS.json(최대 각도, 공식 값이면 출처) |
| 오븐 | MLJ32HWS | GLB 재내보내기 필요 | `MLJ32ERS-reuse-r1-b244f5.glb` | door_0_lower_panel | 문 노드 door_0_lower_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MLJ32HWS.json(최대 각도, 공식 값이면 출처) |
| 오븐 | MLJ32MRS | GLB 재내보내기 필요 | `MLJ32ERS-reuse-r1-b244f5.glb` | door_0_lower_panel | 문 노드 door_0_lower_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MLJ32MRS.json(최대 각도, 공식 값이면 출처) |
| 오븐 | MLJ32PRS | GLB 재내보내기 필요 | `MLJ32ERS-reuse-r1-b244f5.glb` | door_0_lower_panel | 문 노드 door_0_lower_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MLJ32PRS.json(최대 각도, 공식 값이면 출처) |
| 오븐 | MLJ39ER | GLB 재내보내기 필요 | `MLJ39ER-reuse-r1-b96727.glb` | door_0_lower_panel | 문 노드 door_0_lower_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MLJ39ER.json(최대 각도, 공식 값이면 출처) |
| 오븐 | MLJ39EW | 자료 부족 | `MLJ39-c2f00c.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/MLJ39EW.json |
| 오븐 | MLJ39EWO | 자료 부족 | `ML39-Classic-b34-ad45fa.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/MLJ39EWO.json |
| 오븐 | MLJ39HW | GLB 재내보내기 필요 | `MLJ39-HW-b34-fa4c27.glb` | door_0_lower_panel | 문 노드 door_0_lower_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MLJ39HW.json(최대 각도, 공식 값이면 출처) |
| 오븐 | MLJ39KR | GLB 재내보내기 필요 | `MLJ39ER-reuse-r1-b96727.glb` | door_0_lower_panel | 문 노드 door_0_lower_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MLJ39KR.json(최대 각도, 공식 값이면 출처) |
| 오븐 | MLJ39PR | GLB 재내보내기 필요 | `MLJ39ER-reuse-r1-b96727.glb` | door_0_lower_panel | 문 노드 door_0_lower_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/MLJ39PR.json(최대 각도, 공식 값이면 출처) |
| 오븐 | MLJ39WW | 자료 부족 | `ML39-Classic-b34-ad45fa.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/MLJ39WW.json |
| 냉장고 | B053S14 | 웹 개폐 확인 | `B053S14-interactive-a48cb3.glb` | rigs/B053S14.json | — |
| 냉장고 | B053W14 | 웹 개폐 확인 | `B053W14-interactive-a86b14.glb` | rigs/B053W14.json | — |
| 냉장고 | B103S14 | 웹 개폐 확인 | `B103S14-interactive-a443a0.glb` | rigs/B103S14.json | — |
| 냉장고 | B103W14 | GLB 재내보내기 필요 | `B103-batch13-d361fd.glb` | DoorPanel | 문 노드 DoorPanel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B103W14.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B124W14 | GLB 재내보내기 필요 | `B124W-batch06-da9ef6.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B124W14.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B182DS13 | GLB 재내보내기 필요 | `B182-batch03-12f19e.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B182DS13.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B182W13 | GLB 재내보내기 필요 | `B182-batch03-12f19e.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B182W13.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B245DS22 | GLB 재내보내기 필요 | `B245-batch09-9b3491.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B245DS22.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B245W22 | GLB 재내보내기 필요 | `B245-batch09-9b3491.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B245W22.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B312DS31 | GLB 재내보내기 필요 | `B312-batch11-02f1a7.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B312DS31.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B312S31 | GLB 재내보내기 필요 | `B312-batch11-02f1a7.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B312S31.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B312W31 | GLB 재내보내기 필요 | `B312-batch11-02f1a7.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B312W31.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B315DS11 | GLB 재내보내기 필요 | `B315-batch14-eac942.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B315DS11.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B315W11 | GLB 재내보내기 필요 | `B315-batch14-eac942.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B315W11.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B332S34 | GLB 재내보내기 필요 | `B332-batch12-bd6664.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B332S34.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | B332W34 | GLB 재내보내기 필요 | `B332-batch12-bd6664.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/B332W34.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D215MEE13 | GLB 재내보내기 필요 | `D215-b44-a7e3c0.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D215MEE13.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D215MHH13 | GLB 재내보내기 필요 | `D215-b44-a7e3c0.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D215MHH13.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D265MEE22 | GLB 재내보내기 필요 | `D265-b44-19ae09.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D265MEE22.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D312MBE31 | GLB 재내보내기 필요 | `D312-b44-03f3eb.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D312MBE31.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D315MHH31 | GLB 재내보내기 필요 | `D315-b44-64e255.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D315MHH31.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D315MPS31 | GLB 재내보내기 필요 | `D315-b44-64e255.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D315MPS31.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D332MBE34 | GLB 재내보내기 필요 | `D332-b44-860dc6.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D332MBE34.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D463MEE33 | GLB 재내보내기 필요 | `D463-b45-d75a6b.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D463MEE33.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D463MHH33 | GLB 재내보내기 필요 | `D463-b45-d75a6b.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D463MHH33.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D463MRR33 | GLB 재내보내기 필요 | `D463-b45-d75a6b.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D463MRR33.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D502MEE33 | GLB 재내보내기 필요 | `D502-33-b45-914d4d.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D502MEE33.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D502MEE53 | GLB 재내보내기 필요 | `D502-53-b45-419b6d.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D502MEE53.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D604MEE33 | GLB 재내보내기 필요 | `D604-33-b45-96d0e1.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D604MEE33.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D604MEE52 | GLB 재내보내기 필요 | `D604-52-b45-526651.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D604MEE52.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D604MPS33 | GLB 재내보내기 필요 | `D604-33-b45-96d0e1.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D604MPS33.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D604MPS52 | GLB 재내보내기 필요 | `D604-52-b45-526651.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D604MPS52.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D604MQQ33 | GLB 재내보내기 필요 | `D604-33-b45-96d0e1.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D604MQQ33.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D604MQQ52 | GLB 재내보내기 필요 | `D604-52-b45-526651.glb` | FreezerDoor | 문 노드 FreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/D604MQQ52.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | D646GBB021 | 자료 부족 | `D646-b35-45fe9d.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/D646GBB021.json |
| 냉장고 | D646GBB041 | 웹 개폐 확인 | `D646GBB041-interactive-a142f1.glb` | rigs/D646GBB041.json | — |
| 냉장고 | D646GBB091 | 자료 부족 | `D646-b35-45fe9d.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/D646GBB091.json |
| 냉장고 | D646MEE021 | 웹 개폐 확인 | `D646MEE021-interactive-be24dc.glb` | rigs/D646MEE021.json | — |
| 냉장고 | D646SLL041 | 웹 개폐 확인 | `D646SLL041-interactive-f7360f.glb` | rigs/D646SLL041.json | — |
| 냉장고 | D646SLL091 | 자료 부족 | `D646-b35-45fe9d.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/D646SLL091.json |
| 냉장고 | DL195ME | GLB 재내보내기 필요 | `DL195-b46-1c79aa.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/DL195ME.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | DL195MH | GLB 재내보내기 필요 | `DL195-b46-1c79aa.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/DL195MH.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | G646GBB021 | 웹 개폐 확인 | `G646GBB021-interactive-7fb6e5.glb` | rigs/G646GBB021.json | — |
| 냉장고 | G646GBB031 | 웹 개폐 확인 | `G646GBB031-interactive-021a93.glb` | rigs/G646GBB031.json | — |
| 냉장고 | G646GBB032 | 자료 부족 | `G646-b36-f9a2d3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/G646GBB032.json |
| 냉장고 | G646GBB071 | 자료 부족 | `G646-b36-f9a2d3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/G646GBB071.json |
| 냉장고 | G646GBB081 | 자료 부족 | `G646-b36-f9a2d3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/G646GBB081.json |
| 냉장고 | G646GBB091 | 자료 부족 | `G646-b36-f9a2d3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/G646GBB091.json |
| 냉장고 | G646GBB341 | 웹 개폐 확인 | `G646GBB341-interactive-58b97a.glb` | rigs/G646GBB341.json | — |
| 냉장고 | G646GQQ031 | 자료 부족 | `G646-team-r1-54b4c2.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/G646GQQ031.json |
| 냉장고 | G646MEE021 | 웹 개폐 확인 | `G646MEE021-interactive-6b5929.glb` | rigs/G646MEE021.json | — |
| 냉장고 | G646MEE032 | 자료 부족 | `G646-b36-f9a2d3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/G646MEE032.json |
| 냉장고 | G646SLL031 | 자료 부족 | `G646-b36-f9a2d3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/G646SLL031.json |
| 냉장고 | G646SLL091 | 자료 부족 | `G646-b36-f9a2d3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/G646SLL091.json |
| 냉장고 | G646SVV031 | 자료 부족 | `G646-team-r1-54b4c2.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/G646SVV031.json |
| 냉장고 | G646SVV091 | 자료 부족 | `G646-b36-f9a2d3.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/G646SVV091.json |
| 냉장고 | H876GBB011 | 웹 개폐 확인 | `H876GBB011-interactive-30e2ca.glb` | rigs/H876GBB011.json | — |
| 냉장고 | H876GBB111 | 웹 개폐 확인 | `H876GBB111-interactive-10821f.glb` | rigs/H876GBB111.json | — |
| 냉장고 | M301S31 | GLB 재내보내기 필요 | `M301-b49-c6add9.glb` | LowerFreezerDoor | 문 노드 LowerFreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/M301S31.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | M336DS123 | GLB 재내보내기 필요 | `M336-b49-34ae22.glb` | LowerFreezerDoor | 문 노드 LowerFreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/M336DS123.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | M336MB122 | GLB 재내보내기 필요 | `M336-b49-34ae22.glb` | LowerFreezerDoor | 문 노드 LowerFreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/M336MB122.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | M344MB14 | GLB 재내보내기 필요 | `M344-b49-fe194a.glb` | LowerFreezerDoor | 문 노드 LowerFreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/M344MB14.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | M451MC53 | GLB 재내보내기 필요 | `M451-b49-75af02.glb` | LowerFreezerDoor | 문 노드 LowerFreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/M451MC53.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | M451PS53 | GLB 재내보내기 필요 | `M451-b49-75af02.glb` | LowerFreezerDoor | 문 노드 LowerFreezerDoor의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/M451PS53.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | M516GAG012S | 자료 부족 | `M516-b36-2577a8.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516GAG012S.json |
| 냉장고 | M516GBB012S | 자료 부족 | `M516-b36-a2dd6a.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516GBB012S.json |
| 냉장고 | M516GCB012S | 자료 부족 | `M516-b36-2577a8.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516GCB012S.json |
| 냉장고 | M516GGA012S | 자료 부족 | `M516-b36-2577a8.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516GGA012S.json |
| 냉장고 | M516GGG012S | 자료 부족 | `M516-b36-2577a8.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516GGG012S.json |
| 냉장고 | M516GQQ012S | 자료 부족 | `M516-b36-2577a8.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516GQQ012S.json |
| 냉장고 | M516MNQ012S | 자료 부족 | `M516-b36-2577a8.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516MNQ012S.json |
| 냉장고 | M516MQQ012S | 자료 부족 | `M516-b36-a2dd6a.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516MQQ012S.json |
| 냉장고 | M516MRQ012S | 자료 부족 | `M516-b36-2577a8.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516MRQ012S.json |
| 냉장고 | M516SGS012S | 자료 부족 | `M516-b36-2577a8.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516SGS012S.json |
| 냉장고 | M516SVV012S | 자료 부족 | `M516-b36-a2dd6a.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/M516SVV012S.json |
| 냉장고 | M616GBB0M1 | 웹 개폐 확인 | `M616GBB0M1-interactive-36f7aa.glb` | rigs/M616GBB0M1.json | — |
| 냉장고 | M876GBB231 | 웹 개폐 확인 | `M876GBB231-interactive-f7fcec.glb` | rigs/M876GBB231.json | — |
| 냉장고 | M876GBB582 | 웹 개폐 확인 | `M876GBB582-interactive-c8842d.glb` | rigs/M876GBB582.json | — |
| 냉장고 | P606GBB092 | 웹 개폐 확인 | `P606GBB092-interactive-90e226.glb` | rigs/P606GBB092.json | — |
| 냉장고 | Q405MEE131 | 웹 개폐 확인 | `Q405MEE131-interactive-677ee4.glb` | rigs/Q405MEE131.json | — |
| 냉장고 | Q405MEE133 | 웹 개폐 확인 | `Q405MEE133-interactive-0959db.glb` | rigs/Q405MEE133.json | — |
| 냉장고 | S834MEE111 | 웹 개폐 확인 | `S834MEE111-interactive-22a81d.glb` | rigs/S834MEE111.json | — |
| 냉장고 | S836MDS002 | 웹 개폐 확인 | `S836MDS002-interactive-56a2fe.glb` | rigs/S836MDS002.json | — |
| 냉장고 | S836MEE022 | 웹 개폐 확인 | `S836MEE022-interactive-efeb40.glb` | rigs/S836MEE022.json | — |
| 냉장고 | T873MEE111 | 웹 개폐 확인 | `T873MEE111-interactive-50bf5a.glb` | rigs/T873MEE111.json | — |
| 냉장고 | T876MEE012 | 웹 개폐 확인 | `T876MEE012-interactive-c93b59.glb` | rigs/T876MEE012.json | — |
| 냉장고 | T876MEE1H1 | 웹 개폐 확인 | `T876MEE1H1-interactive-a6de33.glb` | rigs/T876MEE1H1.json | — |
| 냉장고 | T876MQQ1H1 | 웹 개폐 확인 | `T876MQQ1H1-interactive-9a009f.glb` | rigs/T876MQQ1H1.json | — |
| 냉장고 | X321GB3S | GLB 재내보내기 필요 | `X321-b40-031ac6.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X321GB3S.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X321MB3S | GLB 재내보내기 필요 | `X321-b40-031ac6.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X321MB3S.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X321SG3S | GLB 재내보내기 필요 | `X321-b40-031ac6.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X321SG3S.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X323MEF | GLB 재내보내기 필요 | `X323MEF-reuse-r1-4bb9b7.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X323MEF.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X324GB3 | GLB 재내보내기 필요 | `X324-b41-fa86b4.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X324GB3.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X324GB5 | GLB 재내보내기 필요 | `X324-b41-e290cc.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X324GB5.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X324GB7 | GLB 재내보내기 필요 | `X324GB7-reuse-r1-a6fb3a.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X324GB7.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X326GB3 | GLB 재내보내기 필요 | `X326-b41-0a818b.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X326GB3.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X326GB7 | GLB 재내보내기 필요 | `X326-b41-0a818b.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X326GB7.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X326GG3 | GLB 재내보내기 필요 | `X326-b41-d0701e.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X326GG3.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X326GG7 | GLB 재내보내기 필요 | `X326-b41-d0701e.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X326GG7.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X326GQ3 | GLB 재내보내기 필요 | `X326-b41-d0701e.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X326GQ3.json(최대 각도, 공식 값이면 출처) |
| 냉장고 | X326GQ7 | GLB 재내보내기 필요 | `X326-b41-d0701e.glb` | door_0 | 문 노드 door_0의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/X326GQ7.json(최대 각도, 공식 값이면 출처) |
| 슈케어 | SS4RHS60E | GLB 재내보내기 필요 | `SS4R-reuse-r1-dd6d0b.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SS4RHS60E.json(최대 각도, 공식 값이면 출처) |
| 슈케어 | SS4RWS60E | GLB 재내보내기 필요 | `SS4R-reuse-r1-dd6d0b.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SS4RWS60E.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5GMR4ES | GLB 재내보내기 필요 | `SC5-R4-b27-bc72b4.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5GMR4ES.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5GMR60S | GLB 재내보내기 필요 | `SC5-60-b24-b969f7.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5GMR60S.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5GMR80S | GLB 재내보내기 필요 | `SC5-reuse-r1-b6d2fd.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5GMR80S.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MBR42S | GLB 재내보내기 필요 | `SC5-R4-b27-bc72b4.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MBR42S.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MBR4ES | GLB 재내보내기 필요 | `SC5-R4-b27-bc72b4.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MBR4ES.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MBR60S | GLB 재내보내기 필요 | `SC5-60-b24-b969f7.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MBR60S.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MBR80S | GLB 재내보내기 필요 | `SC5-reuse-r1-b6d2fd.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MBR80S.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MFR60S | GLB 재내보내기 필요 | `SC5-60-b24-b969f7.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MFR60S.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MHR60S | GLB 재내보내기 필요 | `SC5-60-b24-b969f7.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MHR60S.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MRR42S | GLB 재내보내기 필요 | `SC5-R4-b27-bc72b4.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MRR42S.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MSR40S | GLB 재내보내기 필요 | `SC5MSR40S-b28-144baa.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MSR40S.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MSR42CS | GLB 재내보내기 필요 | `SC5MSR42CS-b28-cdb9b8.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MSR42CS.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MSR42S | GLB 재내보내기 필요 | `SC5MSR42S-b28-d62bc4.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MSR42S.json(최대 각도, 공식 값이면 출처) |
| 스타일러 | SC5MSR82A | GLB 재내보내기 필요 | `SC5-reuse-r1-b6d2fd.glb` | door_0_panel | 문 노드 door_0_panel의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/SC5MSR82A.json(최대 각도, 공식 값이면 출처) |
| 워시타워 | WL21EGZU | GLB 재내보내기 필요 | `WL21-reuse-r1-2ca0b5.glb` | display_door_glass_lower, door_shell | 문 노드 display_door_glass_lower, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/WL21EGZU.json(최대 각도, 공식 값이면 출처) |
| 워시타워 | WL21WDU | GLB 재내보내기 필요 | `WL21-reuse-r1-2ca0b5.glb` | display_door_glass_lower, door_shell | 문 노드 display_door_glass_lower, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/WL21WDU.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F17CTPR | GLB 재내보내기 필요 | `F17-TPR-b63-24edb8.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F17CTPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F17HTPR | GLB 재내보내기 필요 | `F17-TPR-b63-24edb8.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F17HTPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F17ITPR | GLB 재내보내기 필요 | `F17-TPR-b63-24edb8.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F17ITPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F17NTPR | GLB 재내보내기 필요 | `F17-TPR-b63-24edb8.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F17NTPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F19WDLPR | GLB 재내보내기 필요 | `F19-21-D-glass-b63-e81863.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F19WDLPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F19WDWPR | GLB 재내보내기 필요 | `F19-WDW-round-b63-4edeae.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F19WDWPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F21VDSKR | GLB 재내보내기 필요 | `F19-21-D-glass-b63-e81863.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F21VDSKR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F21WDLPR | GLB 재내보내기 필요 | `F19-21-D-glass-b63-e81863.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F21WDLPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F24VDLPR | GLB 재내보내기 필요 | `F24-D-glass-b64-9e8fab.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F24VDLPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F24VDSPR | GLB 재내보내기 필요 | `F24-D-glass-b64-9e8fab.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F24VDSPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F24WDLPR | GLB 재내보내기 필요 | `F24-D-glass-b64-9e8fab.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F24WDLPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | F24WDWPR | GLB 재내보내기 필요 | `F24-D-glass-b64-9e8fab.glb` | door_shell | 문 노드 door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/F24WDWPR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX23ENER | GLB 재내보내기 필요 | `FX23-b26-c19c6d.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX23ENER.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX23GNGR | GLB 재내보내기 필요 | `FX23-b26-c19c6d.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX23GNGR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX23WNAR | GLB 재내보내기 필요 | `FX23-b26-c19c6d.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX23WNAR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX24ENER | GLB 재내보내기 필요 | `FX24-reuse-r1-6a866a.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX24ENER.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX24GNGR | GLB 재내보내기 필요 | `FX24-reuse-r1-6a866a.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX24GNGR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX24KNTR | GLB 재내보내기 필요 | `FX24-reuse-r1-6a866a.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX24KNTR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX24WNR | GLB 재내보내기 필요 | `FX24-reuse-r1-6a866a.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX24WNR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX24WSR | GLB 재내보내기 필요 | `FX24-reuse-r1-6a866a.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX24WSR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX25EAR | GLB 재내보내기 필요 | `FX25-b27-43ecbf.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX25EAR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX25ENR | GLB 재내보내기 필요 | `FX25-b27-43ecbf.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX25ENR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX25GAR | GLB 재내보내기 필요 | `FX25-b27-43ecbf.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX25GAR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX25GNR | GLB 재내보내기 필요 | `FX25-b27-43ecbf.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX25GNR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | FX25WSQR | GLB 재내보내기 필요 | `FX25-b27-43ecbf.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FX25WSQR.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T18DX7 | GLB 재내보내기 필요 | `T18-b59-0b0ad1.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T18DX7.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T18MX7 | GLB 재내보내기 필요 | `T18-b59-0b0ad1.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T18MX7.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T18MX7A | GLB 재내보내기 필요 | `T18-b59-0b0ad1.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T18MX7A.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T18PZ7 | GLB 재내보내기 필요 | `T18PZ7-b62-54443a.glb` | B60_LidFrame, B60_LidGlass | 문 노드 B60_LidFrame, B60_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T18PZ7.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T19DX7 | GLB 재내보내기 필요 | `T19-X-b60-e4b90b.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T19DX7.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T19DX8 | GLB 재내보내기 필요 | `T19-X-b60-e4b90b.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T19DX8.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T19MX7 | GLB 재내보내기 필요 | `T19-X-b60-e4b90b.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T19MX7.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T19MX7A | GLB 재내보내기 필요 | `T19-X-b60-e4b90b.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T19MX7A.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T19MX8A | GLB 재내보내기 필요 | `T19-X-b60-e4b90b.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T19MX8A.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T19OZ0 | GLB 재내보내기 필요 | `T19-OZ-b60-45a1e3.glb` | B60_LidFrame, B60_LidGlass | 문 노드 B60_LidFrame, B60_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T19OZ0.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T21GZ9 | GLB 재내보내기 필요 | `T21-22-Z9-b61-70e783.glb` | B60_LidFrame, B60_LidGlass | 문 노드 B60_LidFrame, B60_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T21GZ9.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T21MX9A | GLB 재내보내기 필요 | `T21-25-X-b61-39578f.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T21MX9A.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T23PX9 | GLB 재내보내기 필요 | `T21-25-X-b61-39578f.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T23PX9.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T23PX9A | GLB 재내보내기 필요 | `T21-25-X-b61-39578f.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T23PX9A.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T25OZ0 | GLB 재내보내기 필요 | `T25-OZ0-b61-d21440.glb` | B60_LidFrame, B60_LidGlass | 문 노드 B60_LidFrame, B60_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T25OZ0.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | T25PX9A | GLB 재내보내기 필요 | `T21-25-X-b61-39578f.glb` | B58_LidFrame, B58_LidGlass | 문 노드 B58_LidFrame, B58_LidGlass의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/T25PX9A.json(최대 각도, 공식 값이면 출처) |
| 세탁기 | TR10MV4 | 자료 부족 | `TR10-13-b58-8c02bb.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/TR10MV4.json |
| 세탁기 | TR10WV4 | 자료 부족 | `TR10-13-b58-8c02bb.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/TR10WV4.json |
| 세탁기 | TR13MV4 | 자료 부족 | `TR10-13-b58-8c02bb.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/TR13MV4.json |
| 세탁기 | TR13WV4 | 자료 부족 | `TR10-13-b58-8c02bb.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/TR13WV4.json |
| 세탁기 | TR15DV5 | 자료 부족 | `TR15-16-b58-f518f9.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/TR15DV5.json |
| 세탁기 | TR15MV5 | 자료 부족 | `TR15-16-b58-f518f9.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/TR15MV5.json |
| 세탁기 | TR15WV5 | 자료 부족 | `TR15-16-b58-f518f9.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/TR15WV5.json |
| 세탁기 | TR16DV6 | 자료 부족 | `TR15-16-b58-f518f9.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/TR16DV6.json |
| 세탁기 | TR16MV6 | 자료 부족 | `TR15-16-b58-f518f9.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/TR16MV6.json |
| 세탁기 | TR16WV6 | 자료 부족 | `TR15-16-b58-f518f9.glb` | 없음 | 문짝을 몸통에서 떼어 낸 원본 모델(.blend 등) + 경첩 위치·여는 각도 자료 → GLB·rigs/TR16WV6.json |
| 워시콤보 | FH25KA | GLB 재내보내기 필요 | `FH25KA-reuse-r1-8babfd.glb` | display_door_glass, door_shell | 문 노드 display_door_glass, door_shell의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/FH25KA.json(최대 각도, 공식 값이면 출처) |
| 와인셀러 | W0082GBE | GLB 재내보내기 필요 | `W0082-batch04-6c482c.glb` | DoorFrame | 문 노드 DoorFrame의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/W0082GBE.json(최대 각도, 공식 값이면 출처) |
| 와인셀러 | W0082GCB | GLB 재내보내기 필요 | `W0082-batch04-6c482c.glb` | DoorFrame | 문 노드 DoorFrame의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/W0082GCB.json(최대 각도, 공식 값이면 출처) |
| 와인셀러 | W0082GLE | GLB 재내보내기 필요 | `W0082-batch04-6c482c.glb` | DoorFrame | 문 노드 DoorFrame의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/W0082GLE.json(최대 각도, 공식 값이면 출처) |
| 와인셀러 | W0082GPE | GLB 재내보내기 필요 | `W0082-batch04-6c482c.glb` | DoorFrame | 문 노드 DoorFrame의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/W0082GPE.json(최대 각도, 공식 값이면 출처) |
| 와인셀러 | W0082GTB | GLB 재내보내기 필요 | `W0082-batch04-6c482c.glb` | DoorFrame | 문 노드 DoorFrame의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/W0082GTB.json(최대 각도, 공식 값이면 출처) |
| 와인셀러 | W1212GB | GLB 재내보내기 필요 | `W121-reuse-r1-84faf4.glb` | door_0_frame | 문 노드 door_0_frame의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/W1212GB.json(최대 각도, 공식 값이면 출처) |
| 와인셀러 | W1213GG | GLB 재내보내기 필요 | `W121-reuse-r1-84faf4.glb` | door_0_frame | 문 노드 door_0_frame의 경첩 원점·회전축을 맞춰 다시 내보낸 GLB + rigs/W1213GG.json(최대 각도, 공식 값이면 출처) |

## 해당 없음 (문 없는 제품군)

| 제품군 | 모델 수 | 모델명 |
|---|---:|---|
| air_purifier | 25 | AS076MWHC, AS105GWJC, AS155GWDL, AS156HWWC, AS156HWWL, AS185DWWD, AS185LGAA, AS186HWWA, AS186HWWL, AS186LSAA, AS195DWWA, AS206NGHA, AS206NSHA, AS235DWSA, AS285DWWA, AS285DWWC, AS285DWWD, AS305DWWA, AS305DWWL, AS356NGMA, AS356NSHH, AS356NSLL, AS356NSMA, AS405BWRP, AS405BWRR |
| cooktop | 49 | BEF3AMB4, BEF3AMB4E, BEF3ANBLE, BEF3ANHLE, BEF3ANHLOE, BEF3ANPL, BEF3ANPLE, BEF3ANSLE, BEF3ASMLE, BEF3ASMLOE, BEF3MQ1, BEF3WBQT, BEI3AMB4, BEI3AMB4E, BEI3AMBLOE, BEI3ANBL, BEI3ANBLE, BEI3ANBLOE, BEI3ANHLE, BEI3ANHLO, BEI3ANHLOE, BEI3ANPLE, BEI3ANPLOE, BEI3ANSLOE, BEI3ASB2OE, BEI3ASB4E, BEI3ASML, BEI3ASMLE, BEI3ASMLOE, BEI3ASS4E, BEI3CSQE, BEI3HKBLE, BEI3HKHLE, BEI3HKSLE, BEI3HRBLE, BEI3HSBLE, BEI3QEBLOE, BEI3QKBLOE, BEI3QKHLOE, BEI3QMBLOE, BEI3QRBLE, BEY3GS2, BEY3GS2E, BEY3GSU1E, BEY3MS, BEY3MSE, BEY3SRBL, BEY3SRBLE, HEI1V9E |
| dehumidifier | 10 | DQ134MWEC, DQ154MWGA, DQ205PBBC, DQ205PEGA, DQ205PSVA, DQ214MWGA, DQ235MEGA, DQ235MWGA, DQ256MEGA, DQ256MWGA |
| humidifier | 6 | HW300BBB, HW300DBL, HW500DAS, HY505RWLAH, HY706RSUAB, HY706RWUAB |
| portable_tv | 2 | 27LX6TPGA, 32LX6BPGA |
| tv | 16 | 55QNED65BEA, 65QNED65BBA, 65QNED65BNA, 75QNED65BBA, 75QNED65BNA, 85QNED65BBA, 85QNED65BNA, OLED55B6BNA, OLED55B6ENA, OLED55B6KNA, OLED65B6BNA, OLED65B6ENA, OLED65B6SNA, OLED65C5ENA, OLED77B6BNA, OLED77B6SNA |
| vacuum | 4 | AS520HA, AS520WA, AS527WA, AS720WA |
| water_purifier | 6 | WU523ACB, WU523AWB, WU823AS, WU923ACB, WU923AS, WU923AWB |
