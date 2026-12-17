# 전용 앱 스캔 묶음(zip)으로 가구장·물건 만들기 — 구현 계획

**목표:** RoomScan 전용 앱이 내보낸 스캔 묶음(zip)을 올리면, room.usdz로 벽·문·창을 만들던 길은 그대로 두고
가구장·가전의 너비·높이·깊이를 포인트 클라우드로 다시 재고, 앱이 나눈 물체 층(objects.json)으로 박스·스티로폼은 빼고 RoomPlan이 못 잡은 물건은 더한다.

**구조:** `worker/scanpack.py`가 zip을 풀어 알려진 파일만 꺼낸다. `worker/pointcloud.py`가 PLY 읽기, 바닥·천장 높이, 점-벽 정렬 확인, 물체 상자 재기, objects.json 반영을 맡는다.
`converter.convert_stage(stage, extras)`가 물체를 만든 직후(벽 쪽 정리·`square_up` 전, 같은 `floor_y`) 이것을 부른다. 서비스·웹은 `.zip`을 스캔 파일로 받는다.

**가져온 곳:** github.com/a01020886714-source/RoomScan (팀원 유민 저장소, 커밋 1c3230d, LICENSE 없음 = 팀 코드).
Swift `StructureAnalysis`(바닥·천장 높이 최빈값, 벽 띠 제외, 정렬 확인)와 `ObjectLayers`(층 규칙, objects.json 형식)를 Python으로 옮긴다. 화면·촬영 흐름·저장 규칙은 가져오지 않는다.

## 지킬 것
- PLAN-FIRST: 점은 물체만 바꾼다. 벽·문·창은 건드리지 않는다.
- USDZ만 올리는 길은 결과가 예전과 같아야 한다(회귀 테스트).
- 점과 벽이 같은 좌표계가 아니면(중앙 거리 > 4 cm) 점을 쓰지 않고 USDZ 결과 그대로.
- 잰 깊이가 있는 장은 `seat_on_wall`이 벽까지 늘리지 않는다. 겹침 정리(`tidy_objects`)는 그대로 뒤에서 돈다.
- 서버 메모리 2 GB: PLY는 numpy `frombuffer`로 한 번에 읽고, 점 반복은 numpy로만.
- zip 안전: 파일 수·풀린 크기 한도, `__MACOSX/`·`._*`·`.DS_Store` 무시, 폴더 하나 아래 있어도 찾기.

## 작업
1. `pointcloud.read_ply` · `levels` · `aligned` — 테스트: RoomScan 형식 16바이트 점, 다른 속성 순서의 PLY, 잘린 파일 오류, 합성 방의 바닥·천장 높이.
2. `pointcloud.measure_objects(objects, pts, walls, floor_y, ceiling_y)` — 테스트: RoomPlan이 0.9 m로 잡은 2.1 m 키큰장이 점으로 2.1 m, 앞면만 보이면 뒤(벽 쪽)는 그대로, 윗면이 보이면 깊이까지, 위에 얹힌 밥솥은 높이에 안 들어감, 위 상부장과 이어지지 않음, 점이 적으면 그대로.
3. `pointcloud.apply_layers(objects, objects_json, floor_y)` — 테스트: temporary로 나뉜 RoomPlan 물체는 빠지고, fixed·review LiDAR 덩어리는 `unclassified`로 더해지고, 이미 있는 물체와 겹치는 덩어리는 안 더해짐.
4. `scanpack.open_package` + `runner.process_scan` + `Service.create_project_from_usdz` — 테스트: 묶음 zip으로 집 만들기, 맥 zip 찌꺼기, room.usdz 없는 zip 거절, 맨 USDZ는 예전과 같은 room.json.
5. 웹: 스캔 칸이 `.zip`도 받기, `OBJ.unclassified = "기타 물건"`, sw VERSION. 운영에서 집도면.jpg + 실제 묶음으로 확인 후 시험 집 지우기.
