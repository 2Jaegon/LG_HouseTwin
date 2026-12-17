# 룸스캔 정보 파일(RoomScan-housetwin.json) 받기

룸스캔 앱이 RoomPlan.usdz와 같이 내보내는 정보 파일을 하우스트윈이 읽게 한다. 형식은 룸스캔 쪽 `sidecar-format.md` (format `roomscan.housetwin-sidecar`, formatVersion 1).
이번에는 막혀 있던 여섯 가지만 푼다. 판정 치수 우선순위(줄자 > 도면 > LiDAR > RoomPlan)와 확실한 정도에 따른 '실측 필요' 표시는 다음 단계다.

## 고칠 것과 방법

1. **업로드**: `POST /api/projects`가 `info` 파일을 선택으로 받는다. 받으면 `scan/RoomScan-housetwin.json`으로 두고, 변환(`worker/runner.process_scan`)이 USDZ 옆에서 읽는다. zip 묶음에 들어 있어도 같이 꺼낸다(`scanpack.KNOWN`). 웹 스캔 칸은 USDZ와 json을 같이 고를 수 있다.
2. **UUID 연결**: USDZ `customData.UUID`는 그룹에 첫 물체 것 하나만 있어 쓰지 않는다. 변환기가 요소로 잡은 이름(`Storage3`, `Refrigerator0`)으로 정보 파일 `usdzNames`에서 UUID를 찾아 `RoomObject.roomplan_id`에 남긴다. `Storage_grp`는 자식을 거꾸로(Storage10부터) 담고 있어서 순서로 맞추면 안 된다.
3. **모델 칸**: `RoomObject.lidar`(앞면 가로·세로·밑·위, 설치 칸 축마다 값·확실한 정도·낮은 값·이유, 상판 높이, 모르는 값, 추정으로 바꾼 값), `Room.joined_groups`(띠·물체 id·상판 높이), `Room.lidar_alignment`(정보 파일 alignment.verdict).
4. **좌표**: 정보 파일 좌표는 돌리기(square_up)·옮기기(seat_on_wall, clear_side_walls) 전 RoomPlan 좌표다. 그래서 물체 방향을 정한 바로 뒤(벽에 대기 전), 아직 같은 좌표일 때 정보 파일 값을 물체에 입힌다. 앞면 가로·세로는 상자 크기로, 앞면 가운데는 상자 자리로 넣고, 나머지는 물체 기준 값(높이는 바닥에서, 길이는 m)으로만 담는다. 그 뒤 돌리고 옮기는 것은 물체와 같이 간다.
   - 높이: `…AboveFloor`는 집 바닥(0) 기준 그대로 쓴다. LiDAR 바닥과 RoomPlan 바닥은 1–2 cm 다르지만, 상판 높이 0.9085가 스캔 장 윗면 0.9085와 같게 나온다.
   - 바닥에 선 가전(상자 밑이 바닥에서 5 cm 안)은 밑을 바닥에 두고 위만 앞면 위에 맞춘다. 냉장고 앞면은 밑 10 cm 그릴을 빼고 재서, 앞면 세로로 세우면 떠 보인다.
5. **맞붙은 장**: `joined_groups`의 장은 화면에서 한 장으로 그린다. ㄱ자 상판을 상자 하나로 합치지 않는다(형식 문서). 판정은 상자마다 그대로 한다.
6. **맨 위 프림**: 파일 맨 위 프림은 이름에 숫자가 있어도 요소로 보지 않는다(폰 room.usdz).

## 지킬 것
- 정보 파일이 없거나 format·formatVersion이 다르거나 읽을 수 없으면 지금과 똑같이 만든다. 정보 파일 때문에 집 만들기가 실패하지 않는다.
- 숫자는 유한하고 그럴듯한 범위(0–5 m)만 쓰고, 글은 길이를 자른다. 파일은 2 MB까지만 받는다.
- 예시 파일(실제 집 부엌)은 저장소에 넣지 않는다. 테스트는 합성 USDZ와 손으로 쓴 정보 파일로 한다.
