# 큰 인테리어 플래너 앱의 편집 조작 조사

2026-12-10 조사. 공식 도움말을 먼저 봤고, 없으면 출처를 따로 표시했다. 문서에서 확인하지 못한 것은 "미확인"으로 적었다.
**스냅 거리(px·mm)는 어느 앱의 문서에도 숫자가 없었다.** 아래 숫자는 문서에 적힌 것만 옮겼다.

## 1. 앱별 정리

### 오늘의집 3D 인테리어 (아키스케치 기준)
오늘의집 3D 인테리어는 아키스케치 솔루션을 쓴다고 알려져 있다(아키스케치 블로그 글 하나가 근거). 아래는 아키스케치 공식 문서 내용이다. 오늘의집 화면도 똑같은지는 확인하지 못했다.
- 벽: `L`로 벽 그리기, `F`로 방 그리기, `D`로 벽 지우기. 스냅 모드를 켜면 노란 가이드선이 나오고, 직교 모드를 켜면 90°로만 그린다. 격자 교차점에 붙는다. 길이를 바꿀 벽에 수직인 벽을 클릭하면 길이 입력칸이 열리고, 값을 넣은 뒤 Enter를 누른다. 벽을 클릭하면 나누기 도구가 뜬다. 끝이 이어지지 않은 점은 노란색으로 표시된다.
- 문·창: 라이브러리의 Construction에 있다. 오른쪽 클릭 → 좌우·상하 반전으로 열림 방향을 바꾼다. 문이 열리는 범위도 충돌 검사에 들어가 가구에 걸리면 경고한다. 크기는 오른쪽 상세 패널에서 바꾼다.
- 가구
  - 방향키로 **10mm**, Shift+방향키로 **100mm** 움직인다. `Alt+R`을 누르면 거리를 입력해 옮긴다.
  - 회전 화살표를 드래그하면 **45° 단위**로 스냅된다. `Q`는 **90°** 회전이고, 정확한 각도는 상세 패널에 입력한다.
  - 이동·회전 중에 **Ctrl을 누르고 있으면 스냅이 꺼진다.**
  - **바닥 가구를 벽에 붙이면 벽을 향해 자동으로 돈다.**
  - 3D에서는 3색 축을 잡아 한 축으로만 움직일 수 있다. 축이 아닌 곳을 드래그하면 커서 아래 표면에 놓인다.
  - 복사는 Ctrl+C/V 또는 툴바 버튼이다. 삭제는 Delete·Backspace 또는 툴바 버튼이다.
  - Shift+드래그는 영역 선택, Shift+클릭은 하나씩 더하거나 빼기다. Ctrl+G로 묶고 Ctrl+Shift+G로 푼다.
  - 2D 툴바에는 뒤집기·복사·삭제·배열·잠금·숨김이 있다.
- 공통: Ctrl+Z 되돌리기, Ctrl+Shift+Z 다시하기.
- https://docs.archisketch.com/guide/user-guide/arranging-furniture/furniture-placement
- https://docs.archisketch.com/guide/user-guide/make-project/draw-floor-plan
- https://docs.archisketch.com/user/arranging-furniture/door-window-placement
- 오늘의집–아키스케치 관계: https://archisketch.substack.com/p/105

### IKEA (Kreativ와 주방 플래너는 별개 제품)
- **Kreativ(웹)**: 물건을 클릭하면 떠 있는 **Action Panel**이 나온다. 버튼은 회전·바꾸기·복제·삭제·찜·장바구니이고, 나머지는 `…` 메뉴에 있다.
  - 복제 버튼을 누른 뒤 사본을 끌어다 놓는다.
  - 삭제는 버튼을 누르고 확인하거나, 선택한 상태에서 Delete 키를 누른다.
  - 벽에 다는 물건에는 회전 버튼이 없을 수 있다.
  - 모바일은 탭해서 선택하면 Action Panel이 화면 오른쪽에 나온다. 그 밖의 제스처는 문서에 없다.
- **주방 플래너**: 캐비닛을 선택하고 십자 화살표 핸들을 끈다. **벽 쪽으로 가져가면 저절로 돌아가고**, 다른 캐비닛 옆에 가면 붙는다.
  - 벽은 끌어서 크기를 바꾼다. 벽을 클릭하고 길이(예: 5500)를 입력한 뒤 Apply를 누른다.
  - 창은 목록에서 추가한 뒤 원하는 벽으로 끌어 옮긴다.
  - 모바일·태블릿은 아직 지원하지 않는다고 적혀 있다.
- https://www.ikea.com/us/en/customer-service/knowledge/articles/7c10g8dg-6c46-4fb3-b33e-d211446g5c3g.html
- https://www.ikea.com/be/en/planners/ikea-kitchen-planner-quick-guide-pub515d8bc0

### Planner 5D
- 회전(웹)
  - 선택한 뒤 회전 핸들을 끌거나, **물건을 누른 채 마우스 휠을 굴린다.**
  - 3D에서 Shift+드래그는 여러 축 회전이다.
  - iOS는 탭한 뒤 초록 회전 핸들을 끈다.
  - 회전 각도 단위는 문서에 없다.
- 벽 붙이기: 변기·세면대 같은 설비는 벽 쪽으로 끌면 붙는다. 붙은 **뒤에 직접 돌려서** 벽을 보게 한다. 자동으로 돌지는 않는다.
- 문·창은 벽 방향에 저절로 맞춰진다. 뒤집기 버튼으로 가로·세로 반전한다. 방향을 바꾸려면 벽 각도를 바꾸거나 다른 벽으로 옮긴다.
- 방 이동: 네 방향 화살표 커서로 끈다. 다른 방 가까이 가면 벽이 "자석처럼" 붙는다. 맞지 않으면 모서리를 하나씩 고치라고 안내한다. 되돌리기는 Ctrl/⌘+Z다.
- 벽 길이: 모서리를 끌거나, 벽을 선택하고 길이를 입력한다(Premium).
- 단축키: 복사·붙여넣기는 Ctrl/⌘+C·V다. 3D에서 왼쪽 버튼 드래그는 시점 회전, **WASD는 시점 이동**이다. 공식 단축키 글은 지금 404가 떠서 검색 요약으로만 확인했다.
- https://support.planner5d.com/en/articles/15859960-how-to-rotate-items
- https://support.planner5d.com/en/articles/12906223-how-to-move-and-align-rooms-web
- https://support.planner5d.com/en/articles/9112709-useful-keyboard-shortcuts-web

### RoomSketcher
공식 단축키 페이지는 WebFetch에서 403이 떴다. 검색 요약과 그 내용을 옮긴 tutorialtactic 정리로 확인했다.
- 방향키로 선택한 물건이나 벽을 옮기고, Shift+방향키로 더 크게 옮긴다. 한 번에 움직이는 크기는 공개되지 않았다.
- **Ctrl+방향키는 회전**, Ctrl+Shift+방향키는 더 큰 회전이다. **`Q`는 시계 방향 90° 회전**이고, 문·창에서는 뒤집기도 한다.
- Delete로 지운다. Ctrl+Z 되돌리기, **Ctrl+Y 다시하기**, Ctrl+C/V 복사·붙여넣기다.
- 그리는 동안 **Ctrl(Mac은 Command)을 누르고 있으면 스냅이 꺼진다.** 이 내용은 tutorialtactic에만 있다.
- 벽: `W` 안쪽 벽, `E` 바깥 벽, `C` 곡선, `+`·`-` 두께. 벽을 선택하고 한쪽 끝을 누르면 화살표가 나오고, 길이를 입력하면 화살표 쪽 끝이 늘어난다. **최소 길이는 100mm(4인치)**다.
- 창은 선택한 뒤 벽을 클릭해 놓고, 눌러 끌면 벽을 따라 움직인다. 문의 열림 방향은 회전·뒤집기로 바꾼다.
- https://help.roomsketcher.com/hc/en-us/articles/115005652169 (단축키)
- https://tutorialtactic.com/blog/roomsketcher-shortcuts/
- https://help.roomsketcher.com/hc/en-us/articles/360000202509 (벽 길이)
- https://help.roomsketcher.com/hc/en-us/articles/360000818165 (창)
- https://help.roomsketcher.com/hc/en-us/articles/360000808925 (문)

### SketchUp (범용 3D 모델러, 참고용)
- Move(`M`)
  - 방향키를 누르면 축 고정이 켜지고 꺼진다. 위·좌·우는 각 축, 아래는 평행·수직이다. 축 색 배정은 버전마다 다르다.
  - Shift를 누르고 있으면 지금 잡힌 추론 방향으로 고정된다.
  - Ctrl은 복사·배열 모드다. 거리를 입력하고 Enter를 누르면 정확히 옮긴다.
- Rotate(`Q`): 각도를 입력하고 Enter. Ctrl로 회전 복사.
- 각도기 눈금은 **15° 간격**이다. 커서가 각도기 중심에 가까우면 눈금에 붙고, 멀면 더 잘게 잴 수 있다.
- 이 단축키는 공식 빠른 참조 카드(PDF), Packt 책, 포럼으로 확인했다. 데스크톱 Move 도움말 페이지는 열지 못했다.
- https://help.sketchup.com/en/measuring-angles
- https://download.sketchup.com/QRC2026/HC-QRC2026-en-LO-windows.pdf
- https://help.sketchup.com/en/sketchup-ipad/move-tool

### Floorplanner (2018 에디터 매뉴얼 PDF)
- 스냅: 그리거나 끌 때 다른 물건에 붙는다. **`S`를 누르고 있으면 잠시 꺼진다.**
- `Esc`는 모드를 끝내거나 선택을 푼다. Del·Backspace로 지운다.
- Shift+드래그로 사각형을 그려 여러 개를 고른다. 하나씩 클릭해도 임시 그룹이 된다. 그룹은 지우기·복제·드래그 이동·슬라이더 회전이 된다.
- 벽
  - 그리다가 길이를 입력하고 Enter를 누른다.
  - 벽을 고르고 나누기 버튼을 두 번 누르면 가운데 토막이 생긴다. 그 토막을 끌면 알코브가 된다.
  - **끄는 중에 맞은편 벽까지 거리를 입력하고 Enter를 누를 수 있다.**
  - 모서리를 끌면 벽 각도가 바뀐다.
  - 옛 매뉴얼에는 가로·세로 벽만 끌 수 있고, 기운 벽은 모서리로 옮긴다고 적혀 있다(scribd 사본).
- 문·창: 목록에서 벽 위로 끌어 놓는다. 클릭하면 벽 면·경첩 방향·복제·삭제가 나오고, 폭·높이·바닥에서 높이는 옆 패널에 입력한다.
- 3D: 드래그는 시점 회전, 휠은 확대, **방향키는 카메라 이동**이다. 표에서 "Move item 1 step"의 키는 PDF 글자가 깨져 확인하지 못했다.
- `W`·`R`·`F`·`T`·`D`·`L`·`M`은 그리기 도구다.
- https://cdn.floorplanner.com/static/brochures/Floorplanner+editor+manual+version+050718.pdf

### Coohom / Homestyler (짧게)
- Coohom: **Ctrl/⌘+R을 한 번 누를 때마다 45°** 회전한다. 커서를 따라다니며 놓기 전에도 된다. 파란 호를 끌면 자유 각도로 돌고, 오른쪽 Angle 칸에 각도를 입력할 수도 있다.
  - Ctrl+Z 되돌리기, Ctrl+Y 다시하기, Ctrl+G 그룹. 2022년 핸드북 기준이다.
  - https://www.coohom.com/it/helpcenter/model-material-use-the-rotate-tools-to-adjust-the-model-orientation
- Homestyler: 단축키 목록이 화면 오른쪽 위 Help에 있다고만 공개돼 있다. 공개 글에서 확인한 키는 `B`(재질 붓)와 `1`(평면 보기)뿐이다.
  - https://www.homestyler.com/forum/view/1560174293289902081

### 참고: Houzz Pro (목록 밖)
- 스냅 버튼을 켜면 벽이나 다른 물건 가까이에서 바로 옆에 붙는다.
- Rotate 버튼은 90° 회전이다. 링을 끌면 자유 회전이고 45° 단위로 스냅된다. 각도는 패널에 입력한다.
- 평면에서 치수를 클릭해 거리를 입력할 수 있다.
- https://pro.houzz.com/pro-help/r/how-to-perfectly-line-up-floor-plan-items

## 2. 서로 부딪치는 조작 (우리가 정할 때 주의)
- **마우스 휠**: Planner 5D는 물건을 누른 채 휠을 굴리면 회전한다. 다른 앱은 모두 휠이 확대·축소다.
- **방향키**: 아키스케치와 RoomSketcher는 물건을 옮긴다. Floorplanner 3D는 카메라를 옮기고, Planner 5D는 WASD로 카메라를 옮긴다. 물건을 골랐을 때만 방향키로 옮기는 식으로 나눠야 한다.
- **다시하기**: Ctrl+Y(RoomSketcher·Coohom)와 Ctrl+Shift+Z(아키스케치)로 갈린다. 둘 다 받으면 된다.
- **`Q`**: RoomSketcher·아키스케치는 90° 회전이고, SketchUp은 회전 도구다. 방향은 같다.
- **스냅 끄기 키**: Ctrl(아키스케치·RoomSketcher)과 `S`(Floorplanner)로 갈린다.
- 3곳 이상에서 확인하지 **못한** 것: Ctrl+D 복제, Alt+드래그 복제, Esc로 드래그 취소(Floorplanner는 Esc가 모드 종료·선택 해제), 벽을 수직으로만 끄는 규칙, 연결된 벽이 따라오는 동작, 스냅 거리 숫자.

## 3. 공통 조작 (3곳 이상이 쓰는 것)

| 조작 | 쓰는 곳 | 숫자·키 |
|---|---|---|
| Ctrl+Z 되돌리기 | 아키스케치, Planner 5D, RoomSketcher, Coohom | 다시하기는 Ctrl+Y 또는 Ctrl+Shift+Z |
| Delete 키로 삭제 | IKEA Kreativ, 아키스케치(+Backspace), RoomSketcher, Floorplanner(+Backspace) | — |
| Ctrl+C / Ctrl+V 복사 | 아키스케치, Planner 5D, RoomSketcher | Ctrl+D는 확인 못 함 |
| 선택하면 뜨는 툴바·패널(회전·복제·삭제) | IKEA Kreativ Action Panel, 아키스케치 2D 툴바, Floorplanner 문·창 버튼, Houzz | 잠금·숨김은 아키스케치에만 있다 |
| 회전 핸들(링·호)을 끌어 돌리기 | Planner 5D, Coohom, 아키스케치, Houzz | 끌 때 45° 스냅: 아키스케치·Houzz |
| 키 한 번에 정해진 각도로 회전 | RoomSketcher `Q` 90°, 아키스케치 `Q` 90°, Coohom Ctrl+R 45° | **90°와 45°**가 표준 |
| 정확한 각도 입력 | 아키스케치, Coohom, SketchUp, Houzz | 상세 패널 숫자 칸 |
| 키를 누르는 동안 스냅 끄기 | 아키스케치 Ctrl, RoomSketcher Ctrl(제3자 출처), Floorplanner `S` | 누를 때만 꺼진다 |
| 벽·다른 물건 가까이 가면 붙기 | IKEA 주방, 아키스케치, Planner 5D, Floorplanner, Houzz | 붙는 거리는 어디에도 없다 |
| 벽에 붙이면 벽을 향해 자동 회전 | IKEA 주방, 아키스케치 (2곳뿐) | Planner 5D는 붙인 뒤 직접 돌린다 |
| 벽 길이를 입력하고 Enter·Apply | 아키스케치, RoomSketcher, Floorplanner, IKEA 주방, Planner 5D | RoomSketcher 최소 100mm |
| 벽 나누기 | 아키스케치, Floorplanner (2곳뿐) | — |
| 문·창을 벽에 놓고 벽을 따라 끌기 | RoomSketcher, Floorplanner, IKEA 주방, Planner 5D(벽 방향 자동) | 모서리에서 거리 입력: Floorplanner·Houzz |
| 문 뒤집기(경첩·열림 방향) | 아키스케치, Planner 5D, RoomSketcher(`Q`), Floorplanner | — |
| 여러 개 선택(Shift) | 아키스케치(Shift+드래그·클릭), Floorplanner(Shift+드래그) (2곳 확인) | — |
| 방향키로 조금씩 옮기기 | 아키스케치, RoomSketcher (2곳 확인) | 아키스케치 **10mm / Shift 100mm**. RoomSketcher는 크기 미공개 |
