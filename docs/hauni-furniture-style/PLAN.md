# 하우니 스타일·사진 기반 가구 조합과 교체

"유럽풍으로 꾸며줘"나 "이 사진 느낌으로 가구까지 바꿔줘"라고 하면 상세 가구 모델 가운데 맞는 것을 자리마다 골라 이 집 영역에 새 조합을 만든다. 고른 모델은 실제 3D에 불러와 미리 보고, 적용과 되돌리기는 한 번에 한다.

## 후보 자산
- 상세 가구는 `apps/web/models/furniture2/catalog.json`이다. `HouseTwin Furniture Web v2` 129개와 거실 참고 48개를 2026-12-08 커밋 `33cdc351`로 넣었다. 만든 과정은 [furniture-v2.md](../furniture-v2.md)와 [furniture-living-ref-2026-12-08.md](../furniture-living-ref-2026-12-08.md)에 있다.
- 후보에서 빼는 것:
  - 예전 늘이는 가구(`apps/web/models/furniture/*.glb`, `decor:sofa` 등)
  - 스캔 대체물
  - 벽걸이 6개(서버가 아직 놓지 못함)
- 모델마다 특징표를 둔다. 파일은 `data/furniture_style/furniture2_traits.json`이고 `tools/furniture/style_traits.py`가 만든다.
  - 재질: 카탈로그 `materialSlots` 이름과 GLB 재질의 평균 밝기
  - 색·톤: GLB 텍스처와 기본색을 겉넓이로 평균 낸 값
  - 형태: GLB 부품 이름(`Rounded_arm`, `Chaise_extension_base`, `Quilt_*` 등)과 카탈로그 이름
  - 스타일 태그: 위 특징에서 규칙(`recommender/furniture_traits.py`)으로만 계산한다. 사진 전체의 분위기를 개별 가구에 복사하지 않는다.

## 요청 나누기 (`recommender/furniture_request.py`)
| 말 | 처리 |
|---|---|
| 색만·마감만·분위기만 | 기존 마감 흐름으로 보낸다 (모델·위치·치수 그대로) |
| 가구까지·가구도·가구 바꿔 | 영역의 일반 가구를 교체·재배치할 수 있다 |
| 소파만 바꿔 | 소파만 교체한다 |
| 소파는 그대로 | 소파를 유지한다 (사진보다 앞선다) |
| ○○풍으로 꾸며줘 (거실·방) | 스타일 후보로 새 조합을 만든다 |
| 유럽풍 (다른 단서 없음) | 프렌치 클래식·북유럽 등 차이가 보이는 안을 나눠 보여 준다 |

LG 가전은 추가하거나 교체하지 않는다. 이미 놓은 가전의 모델과 수량도 그대로 둔다.

## 고르는 순서
1. 영역 안에 들어가고 벽·다른 물건과 부딪치지 않는가 (`Service._judge`, 영역 다각형)
2. 문·서랍 앞 공간, 소파 앞 공간, 아일랜드 둘레 통로가 남는가
3. 사진·요청과 형태·재질·색이 닮았고 가구끼리 어울리는가

치수가 맞지 않는 모델을 줄여서 넣지 않는다. 같은 모양의 S·M·L 가운데 맞는 크기만 쓴다. 맞는 안이 없으면 이유를 보여 준다.

## 미리보기·적용
- `POST /api/projects/{pid}/design/furniture/preview`: 저장하지 않고 바뀐 장면만 돌려준다.
- `POST /api/projects/{pid}/design/furniture/apply`: 최신 장면에서 대상과 충돌을 다시 확인한 뒤 저장한다. `_asm_remember`를 한 번 거치므로 되돌리기 한 번에 교체한 모델과 옮긴 위치가 모두 돌아온다.
- 웹은 기존 하우니 미리보기(`setRunScene`), 취소(`realState`), 되돌리기(`asmUndo`)를 그대로 쓴다.
