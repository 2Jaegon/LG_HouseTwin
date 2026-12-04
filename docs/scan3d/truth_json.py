"""스캔 원본(USDZ)에서 요소별 정답을 JSON으로 뽑는다. Blender 측정(blender_measure.py)이 이것과 견준다.

  uv run python docs/scan3d/truth_json.py <스캔.usdz> > truth.json

정답은 RoomPlan 변환 행렬과 로컬 상자에서 바로 계산한다 (변환기 코드를 거치지 않는다).
좌표는 웹 3D와 같다: Y-up, 바닥 0 m, 평면 (x, z).
"""
import json
import sys

import numpy as np
from pxr import Usd, UsdGeom

sys.path.insert(0, "services/blender-worker")
from worker.converter import classify  # noqa: E402


def main(path: str) -> None:
    st = Usd.Stage.Open(path)
    items = []
    for p in st.Traverse():
        c = classify(p.GetName())
        if not p.IsA(UsdGeom.Mesh) or not c or c[0] == "skip":
            continue
        pts = np.array(UsdGeom.Mesh(p).GetPointsAttr().Get(), dtype=float)
        lo, hi = pts.min(0), pts.max(0)
        M = np.array(UsdGeom.Mesh(p).ComputeLocalToWorldTransform(0))
        world = np.c_[pts, np.ones(len(pts))] @ M
        n = [float(np.linalg.norm(M[i, :3])) for i in range(3)]
        mid = (lo + hi) / 2
        if c[0] == "wall":  # 벽 가운데 줄 = 안쪽 면(z=hi)과 바깥 면(z=lo) 사이
            mid[2] = (lo[2] + hi[2]) / 2
        cen = (np.append(mid, 1) @ M)[:3]
        items.append({"name": p.GetName(), "kind": c[0], "cat": c[1], "center": cen.tolist(),
                      "x_axis": (M[0, :3] / n[0]).tolist(), "z_axis": (M[2, :3] / n[2]).tolist(),
                      "size": ((hi - lo) * n).tolist(), "ymin": float(world[:, 1].min()), "ymax": float(world[:, 1].max())})
    floor = min(t["ymin"] for t in items if t["kind"] == "wall")
    for t in items:
        t["center"][1] -= floor
        t["ymin"] -= floor
        t["ymax"] -= floor
    json.dump({"floor_y": floor, "items": items}, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
