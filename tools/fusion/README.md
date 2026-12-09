# Fusion 맞춤장 치수 기준 (HouseTwinCab 애드인)

맞춤장 치수의 기준은 웹 `cabinet.js`와 worker `cabinet_parts.py`가 같이 만드는 local-mm 부재다.
이 도구는 그 부재를 Fusion에 바디로 다시 만들어 세 가지를 확인하고, Fusion 원본(f3d·STEP)을 남긴다.

- 치수: 코드 부재 상자와 Fusion에서 다시 잰 상자의 차이 (0.01 mm 넘으면 실패)
- 겹침: 부재끼리 겹친 부피 (1 mm³ 넘으면 실패)
- 폭을 바꿔도 판 두께·손잡이·걸레받이 높이가 그대로인지 (같은 장을 폭만 바꿔 두 번 보내 비교)

## 처음 한 번

1. `tools/fusion/HouseTwinCab` 폴더를 `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\HouseTwinCab`으로 복사한다.
2. Fusion에서 유틸리티 → 추가 기능(Shift+S) → 추가 기능 탭 → HouseTwinCab → 실행.
   작업 폴더 `~/Documents/HouseTwinFusionJobs`에 `addin_status.json`이 생기면 켜진 것이다.
   다른 폴더를 쓰려면 애드인 폴더에 `jobs_dir.txt`를 두고, 아래 스크립트에는 `HOUSETWIN_FUSION_JOBS`를 같은 값으로 준다.

애드인은 작업 폴더의 `<id>.job.json`(부재 상자 데이터)만 읽는다. 코드나 명령은 받지 않는다.
`builder.py`는 작업마다 다시 읽으므로 고쳐도 애드인을 다시 켤 필요가 없다. `HouseTwinCab.py`를 고치면 다시 켠다.

## 쓰기

```powershell
uv run python tools/fusion/cab_jobs.py --preset base_drawer3
uv run python tools/fusion/cab_jobs.py --preset base_drawer3 --w 900
```

결과 f3d·STEP·PNG는 `~/Documents/HouseTwinFusionJobs/out/`에 생긴다 (저장소에 넣지 않는다. 원본 ZIP에 넣는다).
