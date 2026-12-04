# 스캔만으로 만든 3D 정확도 재기

스캔(UGScan·RoomPlan USDZ)으로 만든 3D 집이 스캔 원본과 얼마나 같은지 세 군데서 잰다. 기준은 10 mm, 1°.

| 어디 | 무엇으로 | 보는 것 |
| --- | --- | --- |
| USDZ → room.json | `uv run pytest tests/unit/test_scan_truth.py` | 벽 끝점·두께·높이, 문·창 자리(벽 따라)·폭·높이·문턱, 가구 자리·폭·깊이·높이·앞쪽 |
| room.json → 웹 3D | `node tests/e2e/scan_truth.js http://localhost:8000` (서버 켠 뒤) | 화면 속 벽 메시 길이·두께·높이, 벽에 낸 문·창 구멍, 가구 모델 자리·크기, 의자 등받이가 뒤에 있는지 |
| scene.glb → Blender | 아래 두 줄 | 같은 항목을 Blender로 다시 잼 |

```bash
uv run python docs/scan3d/truth_json.py data/samples/ugscan_2026-11-18.usdz > truth.json
blender -b -P docs/scan3d/blender_measure.py -- storage/projects/<pid>/scene/scene.glb truth.json
```

정답은 변환기를 거치지 않고 USDZ의 변환 행렬과 로컬 상자에서 바로 계산한다. RoomPlan 내보내기는 요소마다 자기 행렬을 갖는다.

- 벽: 로컬 x가 벽 방향, z = 0이 방 안쪽 면, z < 0 쪽으로 두께 (UGScan은 16 cm)
- 문·창: 로컬 x가 폭, y가 높이
- 가구: 로컬 x가 폭, z가 깊이, **+z가 앞**

## 2026-12-04 결과 (강의실 스캔 `ugscan_2026-11-18.usdz`)

- 벽 8개, 문 1개, 창 4개는 이미 0.1 mm 안으로 같았다.
- 가구는 자리·크기는 같았는데 앞쪽이 틀렸다. 스캔이 앞쪽을 알려 주는데도 긴 변 방향만 쓰고 앞뒤는 짐작(`orient.py`)해서, 의자 18개 중 11개가 90°나 180° 틀어져 있었다. 이제 RoomPlan 가구는 행렬의 앞쪽을 그대로 쓰고, 행렬이 없는 파일만 짐작한다.
- 벽 높이가 벽마다 2.78 m, 2.89 m로 달라서 걸어 보기 천장을 가장 높은 벽에 대면 낮은 벽 위로 11 cm 틈이 보였다. 천장은 천장까지 닿는 벽 중 가장 낮은 높이에 둔다 (`walk.js ceilingHeight`, Blender 렌더도 같은 규칙). 허리벽·난간처럼 30 cm 넘게 낮은 벽은 천장 높이를 끌어내리지 않는다.
- 고친 뒤: pytest 5개, 웹 3D 64개, Blender 42개 모두 통과.

남은 것: 실제 스캔 샘플이 강의실 하나라 집(방 여러 개, 주방·욕실 가구)으로는 아직 못 쟀다. 새 스캔이 생기면 위 세 줄로 그대로 잰다.
