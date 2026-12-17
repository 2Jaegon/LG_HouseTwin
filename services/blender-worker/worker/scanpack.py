"""전용 앱(RoomScan)이 내보낸 스캔 묶음 zip 풀기.

묶음 한 건 = room.usdz(RoomPlan 구조) + points.ply(LiDAR 컬러 점) + objects.json(앱이 나눈 물체 층)
+ metadata.json·structure.json·room.json(RoomPlan CapturedRoom 원본). 형식은 RoomScan README 저장 패키지 표.
알려진 이름만 꺼내고 나머지(맥 zip 찌꺼기 __MACOSX·._*·.DS_Store 포함)는 버린다. 폴더 하나 아래 있어도 찾는다.
"""
from __future__ import annotations

import zipfile
from pathlib import Path, PurePosixPath

MAX_ENTRIES = 500
MAX_TOTAL = 500_000_000
# 묶음 안 이름 → 꺼낼 이름. RoomPlan 원본 room.json은 우리 room.json을 덮지 않게 이름을 바꾼다
KNOWN = {"points.ply": "points.ply", "objects.json": "objects.json", "metadata.json": "metadata.json",
         "structure.json": "structure.json", "room.json": "roomplan.json",
         "roomscan-housetwin.json": "RoomScan-housetwin.json"}  # 룸스캔 정보 파일 (worker/sidecar.py)


def _entries(z: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    infos = z.infolist()
    if len(infos) > MAX_ENTRIES:
        raise ValueError("묶음 안 파일이 너무 많습니다")
    total = 0
    out = []
    for i in infos:
        parts = PurePosixPath(i.filename.replace("\\", "/")).parts
        if i.filename.startswith(("/", "\\")) or ":" in i.filename or ".." in parts:
            raise ValueError("묶음 안에 허용되지 않는 경로가 있습니다")
        total += max(0, i.file_size)
        if total > MAX_TOTAL:
            raise ValueError("묶음 압축 해제 크기가 너무 큽니다")
        name = parts[-1] if parts else ""
        if i.is_dir() or "__MACOSX" in parts or name.startswith("._") or name == ".DS_Store":
            continue
        out.append(i)
    return out


def is_package(path: Path) -> bool:
    """zip 안에 .usdz가 들어 있으면 스캔 묶음 (USDZ 자체도 zip이지만 안에 .usdc가 든다)"""
    if not zipfile.is_zipfile(path):
        return False
    with zipfile.ZipFile(path) as z:
        return any(PurePosixPath(i.filename).name.lower().endswith(".usdz") for i in _entries(z))


def unpack(path: Path, out_dir: Path) -> Path:
    """묶음에서 room.usdz와 알려진 파일을 out_dir로 꺼낸다 → room.usdz 경로"""
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path) as z:
        entries = _entries(z)
        usdz = [i for i in entries if PurePosixPath(i.filename).name.lower().endswith(".usdz")]
        if not usdz:
            raise ValueError("묶음에 room.usdz가 없습니다")
        usdz.sort(key=lambda i: PurePosixPath(i.filename).name.lower() != "room.usdz")
        dest = out_dir / "room.usdz"
        dest.write_bytes(z.read(usdz[0]))
        for i in entries:
            name = KNOWN.get(PurePosixPath(i.filename).name.lower())
            if name:
                (out_dir / name).write_bytes(z.read(i))
    return dest
