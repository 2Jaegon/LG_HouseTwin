# 하우니와 설계하기: 고객 말 읽기 평가

문장 30개를 규칙과 LLM으로 읽어 기대값과 견준 결과다. `uv run python scripts/hauni_read_eval.py`로 다시 만든다.

| 읽는 방법 | 맞게 읽은 문장 | 비고 |
|---|---|---|
| 규칙 (`hauni_draft.read_patch`) | 13 / 30 | 키가 없거나 LLM이 실패하면 이 방법으로 읽는다 |
| LLM (`ai_design.read_patch`, gemini) | 28 / 30 | 한 문장 평균 1.16초, 가장 긴 것 3.62초, 규칙으로 넘어간 문장 1개 |

LLM은 돌릴 때마다 한두 문장이 다르게 읽힐 수 있다. 호출 한도(429)에 걸린 문장은 규칙으로 읽고 표에 '(규칙)'으로 적는다.
못 읽은 조건은 틀리게 적히는 것이 아니라 비어 있게 되고, 하우니가 그 질문을 다시 묻는다.

| 직전 질문 | 고객 말 | 기대 | 규칙 | | LLM | |
|---|---|---|---|---|---|---|
|  | 배관은 건드리기 싫어요 | construction=keep | (없음) | X | construction=keep | O |
|  | 수도랑 전기는 손 안 대고 싶어 | construction=keep | (없음) | X | construction=keep | O |
|  | 전기 공사는 하기 싫어요 | construction=keep | construction=keep | O | construction=keep | O |
|  | 싱크대 자리를 옮겨도 괜찮아요. 배관 공사도 생각하고 있어요 | construction=utilities | construction=utilities | O | construction=utilities | O |
|  | 콘센트 위치 바꾸는 것도 검토해 주세요 | construction=utilities | construction=utilities | O | construction=utilities | O |
|  | 장만 새로 짜고 싶어요 | construction=furniture | (없음) | X | construction=furniture | O |
|  | 요리할 때 왔다 갔다 하는 게 제일 힘들어 | priority=flow | (없음) | X | priority=flow | O |
|  | 동선이 짧았으면 좋겠어요 | priority=flow | priority=flow | O | priority=flow | O |
|  | 수납은 됐고 움직이기 편한 게 좋아요 | priority=flow | priority=storage | X | priority=flow | O |
|  | 그릇이 너무 많아서 넣을 데가 없어요 | priority=storage | (없음) | X | (없음) | X |
|  | 냉장고는 됐고 식세기만 넣을래 | categories=['dishwasher'] | categories=['dishwasher', 'refrigerator'] | X | categories=['dishwasher'] | O |
|  | 김치냉장고는 필요 없고 냉장고랑 인덕션 | categories=['cooktop', 'refrigerator'] | categories=['cooktop', 'kimchi_refrigerator', 'refrigerator'] | X | categories=['cooktop', 'refrigerator'] | O |
|  | 식세기는 이미 있어요. 냉장고만 새로 넣을게요 | categories=['refrigerator'] | categories=['dishwasher', 'refrigerator'] | X | categories=['refrigerator'] | O |
|  | 식기세척기랑 인덕션 넣어 줘 | categories=['cooktop', 'dishwasher'] | categories=['cooktop', 'dishwasher'] | O | categories=['cooktop', 'dishwasher'] | O |
|  | 냉장고 두 대 넣고 싶어요 | categories=['refrigerator'] | categories=['refrigerator'] | O | categories=['refrigerator'] | O |
|  | 부엌 통으로 다 바꾸고 싶어 | scope=kitchen | (없음) | X | scope=kitchen | O |
|  | 창문 있는 쪽 벽만 손보려고요 | scope=wall | scope=wall | O | scope=wall | O |
| scope | 전체요 | scope=kitchen | (없음) | X | scope=kitchen | O |
| construction | 그냥 지금 그대로요 | construction=keep | (없음) | X | construction=keep | O |
| priority | 정리할 공간이 더 필요해요 | priority=storage | (없음) | X | priority=storage | O |
| priority | 둘 다 상관없어요 | later=True | later=True | O | later=True | O |
| finish | 글쎄 아직 생각 안 해 봤어 | later=True | (없음) | X | (없음) (규칙) | X |
| appliances | 뭐가 좋을지 모르겠어요. 골라 주세요 | recommend=True | later=True | X | recommend=True | O |
|  | 제가 알아서 고를게요 | manual=True | (없음) | X | manual=True | O |
|  | 이제 어떻게 놓일지 한번 볼 수 있을까요? | preview=True | (없음) | X | preview=True | O |
|  | 아까 한 거 다 지우고 처음부터 다시 할래요 | reset=True | reset=True | O | reset=True | O |
|  | 벽 한 면만, 수납 위주로, 설비는 그대로 둘게요 | construction=keep, priority=storage, scope=wall | construction=keep, priority=storage, scope=wall | O | construction=keep, priority=storage, scope=wall | O |
|  | 주방 전체를 화이트 톤으로, 예산은 500만 원 | budget_krw=5000000, finish=['화이트'], scope=kitchen | budget_krw=5000000, finish=['화이트'], scope=kitchen | O | budget_krw=5000000, finish=['화이트'], scope=kitchen | O |
|  | 좀 넓게 쓰고 싶어 | (없음) | (없음) | O | (없음) | O |
|  | 안녕하세요 | (없음) | (없음) | O | (없음) | O |
