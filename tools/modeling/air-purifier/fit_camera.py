"""공식 사진마다 핀홀 카메라(Blender 와 같은 식)를 맞춘다. 사진이 정사영이 아니라 살짝 위에서 찍은 원근이라 렌더도 같은 카메라로 찍어 비교한다.

사용: python tools/modeling/air-purifier/fit_camera.py <FAMILY> [<출력 id>]
- 모델: geometry-spec 부품 상자(part_bbox)들의 투영 실루엣(볼록 껍질 합집합). 사진: 흰 배경(<250) 실루엣.
- 실루엣 위·아래·왼·오른 끝과 가로 24줄·세로 24줄의 양 끝을 맞춘다(least_squares). 결과 metadata/photo-cameras.json
- 카메라 식 (Blender 좌표: x, y = -z_glb, z = y_glb): 표적 = bbox 가운데, 위치 = 표적 + D·(sin az·cos el, -cos az·cos el, sin el),
  화면 u = W/2 + f·xc/zc - shift_x·W, v = H/2 - f·yc/zc + shift_y·W, f = lens/36·W (Blender sensor_fit HORIZONTAL, 정사각 사진)
build-config photos.views.<view> = 사진 m번호, skus[].photo_model = 사진을 가져온 SKU, photos.init.<view> = [az, el] 시작값(도),
선택 photos.el_range.<view>·az_range.<view> = [최소, 최대] 고도·방위(도), photos.dist_range.<view> = [최소, 최대] 거리 mm(위 사진처럼 원 실루엣만으로 거리가 안 정해질 때): 정면처럼 실루엣만으로 고도가 정해지지 않는 사진(빌트인 파우셋 정면)에서 높은 고도로 빠지는 것을 막는다
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import GAL, Family, part_bbox, photo_file  # noqa: E402

N = 24
COLS_BOTTOM_ONLY = False  # photos.cols_bottom_only: 세로줄은 아래 끝만 맞춤(앞뒤로 뚫린 홈처럼 맞추기 상자에 없는 빈 곳이 위에 있을 때)


def hull(pts):
    pts = sorted(set(map(tuple, np.round(pts, 6))))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def strips(p):
    """옆 모양(side) 다각형을 z 띠로 나눠 볼록 상자들로 (L자 몸체가 볼록 껍질로 메워지지 않게). [x0,x1,y0,y1,z0,z1] 목록"""
    pts = p["pts"]
    zs = sorted({q[0] for q in pts})
    out = []
    for a, b in zip(zs, zs[1:]):
        zm = (a + b) / 2
        ys = []
        for i in range(len(pts)):
            (z0, y0), (z1, y1) = pts[i], pts[(i + 1) % len(pts)]
            if (z0 - zm) * (z1 - zm) < 0:
                ys.append(y0 + (zm - z0) / (z1 - z0) * (y1 - y0))
        if len(ys) >= 2:
            out.append([*p["x"], min(ys), max(ys), a, b])
    return out


def boxes_blender(F, oid):
    out = []
    for p in F.parts(oid):
        if p.get("op", "new") != "new" or p.get("no_fit"):
            continue
        if p["type"] == "box" and p.get("r_v"):  # 둥근 세로 모서리: 상자 모서리 대신 1/4 원 점들 (트랙 모양 몸체가 커 보이지 않게)
            (x0, x1), (y0, y1), (z0, z1) = p["x"], p["y"], p["z"]
            r = min(p["r_v"], (x1 - x0) / 2, (z1 - z0) / 2)
            pts = []
            for cx, cz, a0 in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
                for a in np.radians(np.linspace(a0, a0 + 90, 7)):
                    pts += [(cx + r * np.cos(a), -(cz + r * np.sin(a)), y) for y in (y0, y1)]
            out.append(np.array(pts, float))
            continue
        if p["type"] == "rev":  # 회전체: 바깥 윤곽(높이별 최대 반지름)을 원뿔대 몇 개로 (둥근 모서리 점은 줄여서, 오목한 윤곽이 메워지지 않게)
            cx, cz = p.get("c", [0, 0])
            env = {}
            for r, y in p["pts"]:
                env[round(y, 1)] = max(env.get(round(y, 1), 0.0), r)
            lv = sorted(env.items())
            keep = [lv[0]]
            for k in range(1, len(lv) - 1):  # 반지름이 거의 같은 이웃 높이는 건너뜀 (2 mm 안)
                if abs(lv[k][1] - keep[-1][1]) > 2 or abs(lv[k + 1][1] - lv[k][1]) > 2:
                    keep.append(lv[k])
            keep.append(lv[-1])
            ts = np.radians(np.arange(0, 360, 15))
            if "axis_yz" in p:  # 기울어진 축: 원 = 중심 o + h·a, 축에 수직인 x 와 u 방향 (GLB x, y, z → Blender x, -z, y)
                oy, oz = p["o"]
                ay, az = np.array(p["axis_yz"], float) / np.hypot(*p["axis_yz"])
                for (h0, r0), (h1, r1) in zip(keep, keep[1:]):
                    if max(r0, r1) <= 0:
                        continue
                    pts = []
                    for r, h in ((r0, h0), (r1, h1)):
                        for t in ts:
                            x, y, z = r * np.cos(t), oy + h * ay - r * np.sin(t) * az, oz + h * az + r * np.sin(t) * ay
                            pts.append((x, -z, y))
                    out.append(np.array(pts, float))
                continue
            for (y0, r0), (y1, r1) in zip(keep, keep[1:]):
                if max(r0, r1) <= 0:
                    continue
                out.append(np.array([(cx + r * np.cos(t), -(cz + r * np.sin(t)), y) for r, y in ((r0, y0), (r1, y1)) for t in ts], float))
            continue
        if p["type"] == "pipe":  # 관: 경로 각 직선 토막을 짧은 원기둥 점들로 (꺾인 곳은 bend 만큼 안쪽으로 줄임, 둥근 곳은 생략)
            r, b = p["d"] / 2, p.get("bend", 0)
            Q = [np.array(q, float) for q in p["pts"]]
            for k in range(len(Q) - 1):
                a0, a1 = Q[k].copy(), Q[k + 1].copy()
                u = (a1 - a0) / np.linalg.norm(a1 - a0)
                if k > 0:
                    a0 += u * b
                if k < len(Q) - 2:
                    a1 -= u * b
                nz, ny = -u[1], u[0]  # 경로에 수직(z-y 평면 안)
                pts = []
                for t in np.radians(np.arange(0, 360, 30)):
                    for c in (a0, a1):
                        z, y = c[0] + r * np.sin(t) * nz, c[1] + r * np.sin(t) * ny
                        pts.append((p["x"] + r * np.cos(t), -z, y))
                out.append(np.array(pts, float))
            continue
        if p["type"] == "cyl":  # 원기둥: 상자 대신 양 끝 원 위 점들 (사선에서 기둥이 √2 배 넓어 보이지 않게)
            a, (u, v), r, (s0, s1) = p["axis"], p["c"], p["r"], p["range"]
            pts = []
            for t in np.radians(np.arange(0, 360, 15)):
                cu, cv = u + r * np.cos(t), v + r * np.sin(t)
                for sv in (s0, s1):
                    x, y, z = {"y": (cu, sv, cv), "z": (cu, cv, sv), "x": (sv, cu, cv)}[a]
                    pts.append((x, -z, y))
            out.append(np.array(pts, float))
            continue
        for x0, x1, y0, y1, z0, z1 in (strips(p) if p["type"] == "side" else [part_bbox(p)]):
            out.append(np.array([(x, -z, y) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float))
    return out


def project(P, prm, W, tgt):
    az, el, D, lens, sx, sy = prm
    az, el = np.radians(az), np.radians(el)
    cam = tgt + D * np.array([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)])
    fwd = (tgt - cam) / np.linalg.norm(tgt - cam)
    right = np.cross(fwd, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    v = P - cam
    xc, yc, zc = v @ right, v @ up, v @ fwd
    f = lens / 36 * W
    return np.stack([W / 2 + f * xc / zc - sx * W, W / 2 - f * yc / zc + sy * W], 1)


def polys(boxes, prm, W, tgt):
    return [np.array(hull(project(b, prm, W, tgt))) for b in boxes]


def span(polys_, val, axis):
    """선 (axis=1: v=val 가로줄, axis=0: u=val 세로줄)과 다각형들의 교차 [최소, 최대] (없으면 None)"""
    lo, hi = None, None
    for q in polys_:
        n = len(q)
        for i in range(n):
            a, b = q[i], q[(i + 1) % n]
            if (a[axis] - val) * (b[axis] - val) <= 0 and a[axis] != b[axis]:
                t = (val - a[axis]) / (b[axis] - a[axis])
                c = a[1 - axis] + t * (b[1 - axis] - a[1 - axis])
                lo = c if lo is None else min(lo, c)
                hi = c if hi is None else max(hi, c)
    return lo, hi


def photo_lines(mask):
    ys, xs = np.where(mask)
    t, b, l, r = ys.min(), ys.max(), xs.min(), xs.max()
    rows = np.linspace(t + 0.03 * (b - t), b - 0.03 * (b - t), N)
    cols = np.linspace(l + 0.03 * (r - l), r - 0.03 * (r - l), N)
    meas = []
    for v in rows:
        x = np.where(mask[int(round(v))])[0]
        meas.append(("r", v, x.min(), x.max()) if len(x) else None)
    for u in cols:
        y = np.where(mask[:, int(round(u))])[0]
        meas.append(("c", u, y.min(), y.max()) if len(y) else None)
    return (t, b, l, r), [m for m in meas if m]


def xor_pct(boxes, prm, mask, tgt, S=375):
    """채운 다각형 실루엣과 사진 마스크의 XOR % (make_compare 와 같은 뜻, 2차 맞추기 고르기용)"""
    from PIL import ImageDraw
    W = mask.shape[1]
    im = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(im)
    for q in polys(boxes, prm, W, tgt):
        if len(q) >= 3:
            d.polygon([tuple(v) for v in q * S / W], fill=255)
    mr = np.asarray(im) > 128
    mp = np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).resize((S, S))) > 128
    return float((mp ^ mr).sum()) / max(1, (mp | mr).sum()) * 100


def residuals(boxes, mask, tgt):
    """카메라 값 → 사진 실루엣 끝·가로세로 줄 양 끝과의 차이(px) 함수"""
    W = mask.shape[1]
    ext, lines = photo_lines(mask)

    def res(prm):
        ps = polys(boxes, prm, W, tgt)
        allp = np.vstack(ps)
        out = [allp[:, 1].min() - ext[0], allp[:, 1].max() - ext[1], allp[:, 0].min() - ext[2], allp[:, 0].max() - ext[3]]
        for kind, val, a, b in lines:
            lo, hi = span(ps, val, 1 if kind == "r" else 0)
            if lo is None:
                out += [W * 0.05, W * 0.05]
            elif kind == "c" and COLS_BOTTOM_ONLY:
                out += [0.0, hi - b]
            else:
                out += [lo - a, hi - b]
        return np.array(out)
    return res


def fit(boxes, mask, init, tgt, el_rng=(-10, 89.5), seeds=None, az_rng=(-200, 200), d_rng=(200, 50000)):
    """seeds 가 있으면 기본 시작값 대신 그 카메라 값들(같은 출력·같은 구도의 다른 사진에서 맞춘 값)에서 시작. 반환 (값, 최대 오차, 중간 오차, 비용)"""
    res = residuals(boxes, mask, tgt)
    best = None
    d0s = sorted({min(d_rng[1] * 0.999, max(d_rng[0] * 1.001, d)) for d in (1500, 3000, 6000)})
    starts = [] if seeds else [(da, de, d0) for d0 in d0s for da, de in ((0, 0), (-10, 0), (10, 0), (0, 8), (0, -4))]  # 시작값 여럿 (지역 최소 피하기)
    for da, de, d0 in starts:
        x0 = [min(az_rng[1] - 0.01, max(az_rng[0] + 0.01, init[0] + da)), min(el_rng[1] - 0.5, max(el_rng[0] + 0.5, init[1] + de)), d0, 50 * d0 / 1500, 0.0, 0.0]
        r = least_squares(res, x0, x_scale=[5, 5, 500, 10, 0.01, 0.01], diff_step=1e-3,
                          bounds=([az_rng[0], el_rng[0], d_rng[0], 5, -0.5, -0.5], [az_rng[1], el_rng[1], d_rng[1], 2000, 0.5, 0.5]))
        if best is None or r.cost < best.cost:
            best = r
    for x0 in seeds or []:
        x0 = list(x0)
        x0[1] = min(el_rng[1] - 0.01, max(el_rng[0] + 0.01, x0[1]))
        x0[0] = min(az_rng[1] - 0.01, max(az_rng[0] + 0.01, x0[0]))
        r = least_squares(res, x0, x_scale=[5, 5, 500, 10, 0.01, 0.01], diff_step=1e-3,
                          bounds=([az_rng[0], el_rng[0], 200, 5, -0.5, -0.5], [az_rng[1], el_rng[1], 50000, 2000, 0.5, 0.5]))
        if best is None or r.cost < best.cost:
            best = r
    e = np.abs(best.fun)
    return best.x, float(e.max()), float(np.median(e)), float(best.cost)


def main():
    F = Family(sys.argv[1])
    only = sys.argv[2] if len(sys.argv) > 2 else None
    out_p = F.dir / "metadata" / "photo-cameras.json"
    res = json.loads(out_p.read_text(encoding="utf-8")) if out_p.exists() else {}
    PH = F.cfg["photos"]
    global COLS_BOTTOM_ONLY
    COLS_BOTTOM_ONLY = bool(PH.get("cols_bottom_only"))
    lines, new = [], {}
    for O in F.outputs:
        if only and O["id"] != only:
            continue
        bb = F.geo(O["id"])["bbox_mm"]
        tgt = np.array([0.0, 0.0, bb["h"] / 2])
        boxes = boxes_blender(F, O["id"])
        for sku in O["skus"]:
            for view, (pm, m) in F.views(O["id"], sku).items():
                key = f"{O['id']}|{pm}_{m}"
                if key in res:
                    continue
                im = Image.open(photo_file(pm, m)).convert("L")
                a = np.asarray(im).astype(int)
                mask = a < PH.get("mask_threshold", 250)
                if PH.get("fill_holes"):  # 밝은 타공 커버: 실루엣 안 구멍을 메움
                    from scipy.ndimage import binary_fill_holes
                    mask = binary_fill_holes(mask)
                rng = tuple(PH.get("el_range", {}).get(view, (-10, 89.5)))
                arng = tuple(PH.get("az_range", {}).get(view, (-200, 200)))
                drng = tuple(PH.get("dist_range", {}).get(view, (200, 50000)))
                prm, emax, emed, cost = fit(boxes, mask, PH["init"][view], tgt, rng, az_rng=arng, d_rng=drng)
                new[key] = (O["id"], view, boxes, mask, tgt, rng, cost, arng)
                res[key] = {"view": view, "photo": photo_file(pm, m).name, "image_px": a.shape[1], "az_deg": round(prm[0], 3), "el_deg": round(prm[1], 3),
                            "dist_mm": round(prm[2], 1), "lens_mm": round(prm[3], 3), "shift_x": round(prm[4], 5), "shift_y": round(prm[5], 5),
                            "max_err_px": round(emax, 1), "median_err_px": round(emed, 1)}
                lines.append(f"{key}:{view} err max {emax:.1f} med {emed:.1f}")
                out_p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    # 2차: 같은 출력·같은 구도의 다른 사진 카메라(그대로, 또는 거기서 다시 맞춘 값) 중 실루엣 XOR 이 가장 작은 것을 쓴다
    #      (색만 다른 같은 구도 사진에서 한쪽만 지역 최소에 빠지는 것 방지. 선 비용은 튀는 값에 끌려 XOR 과 어긋날 수 있음)
    for key, (oid, view, boxes, mask, tgt, rng, cost, arng) in new.items():
        sib = [[res[k][n] for n in ("az_deg", "el_deg", "dist_mm", "lens_mm", "shift_x", "shift_y")] for k in res
               if k != key and k.startswith(oid + "|") and res[k]["view"] == view]
        if not sib:
            continue
        cur = [res[key][n] for n in ("az_deg", "el_deg", "dist_mm", "lens_mm", "shift_x", "shift_y")]
        x_cur = xor_pct(boxes, cur, mask, tgt)
        prm, *_ = fit(boxes, mask, None, tgt, rng, seeds=sib, az_rng=arng)
        cands = [(xor_pct(boxes, prm, mask, tgt), list(prm))] + [(xor_pct(boxes, sp, mask, tgt), sp) for sp in sib]
        x_best, prm = min(cands, key=lambda c: c[0])
        if x_best < x_cur - 0.3:
            e = np.abs(residuals(boxes, mask, tgt)(prm))
            emax, emed = float(e.max()), float(np.median(e))
            res[key].update({"az_deg": round(prm[0], 3), "el_deg": round(prm[1], 3), "dist_mm": round(prm[2], 1), "lens_mm": round(prm[3], 3),
                             "shift_x": round(prm[4], 5), "shift_y": round(prm[5], 5), "max_err_px": round(emax, 1), "median_err_px": round(emed, 1),
                             "seeded_from_sibling": True, "xor_pct_fit": round(x_best, 2)})
            lines.append(f"{key}:{view} 2nd xor {x_cur:.1f}->{x_best:.1f}")
            out_p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("fit", len(lines), "; ".join(lines)[-900:])


if __name__ == "__main__":
    main()
