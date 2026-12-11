"""이중 커튼 비교 렌더: 작업 목록을 만들고, 렌더를 사진과 나란히 붙인 검수 시트를 만든다.

    uv run python review.py jobs    --out <출력>                 → <출력>/jobs.json (bl_render.py 입력)
    uv run python review.py compose --out <출력> --refs <사진 폴더> → <출력>/sheets/row_*.jpg, sheet.jpg
    uv run python review.py check   --scores scores.json          → 점수마다 70 이상인지 (평균으로 가리지 않음)

렌더 속 커튼은 웹 편집기와 같은 계산(recommender.curtain.solve·panel_pose)으로 실제 창(2.4 m, 천장 2400 mm)에 단 모습이다.
사진(<사진 폴더>/1.png ~ 3.png)은 비교 시트에만 잘라 붙이고 패키지에는 넣지 않는다.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from core.models import Room
from recommender.curtain import frame_from_opening, panel_pose, solve

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SPEC_PATH = ROOT / "data/curtains/double_wave.json"
GLB = ROOT / "apps/web/models/curtains/double_wave.glb"
FONT = "C:/Windows/Fonts/malgun.ttf"
WINDOW = {"width_m": 2.4, "sill_m": 0.4, "height_m": 1.8}   # 거실 창 크기 (시연 집과 비슷한 값)
CEILING_MM = 2400                                           # 아파트 거실 천장 (측정값으로 둠)
WALL_M = 5.0
STATES = {  # 이름: (속 열림, 겉 열림), 비교할 사진
    "A": ({"inner": 0.0, "outer": 1.0}, "1", "A 속 닫힘·겉 열림"),
    "B": ({"inner": 1.0, "outer": 0.0}, "2", "B 겉 닫힘·속 열림"),
    "C": ({"inner": 0.0, "outer": 1.0}, "3", "C 속 닫힘 + 겉 모아 둠"),
    "D": ({"inner": 0.5, "outer": 0.5}, None, "D 속·겉 반 열림"),
}
VIEWS = {"front": {"az": 0, "el": 4, "lens": 35, "margin": 0.8}, "oblique": {"az": 38, "el": 8, "lens": 35, "margin": 0.8}}
SCORE_KEYS = ("inner", "outer", "set")
PASS, TARGET = 70, 80


def render_curtain(spec: dict) -> dict:
    """렌더용 커튼 한 세트: 웹과 같은 solve로 창에 단 결과 + 창 치수."""
    pts = [(0, 0), (WALL_M, 0), (WALL_M, 4), (0, 4)]
    walls = [{"wall_id": f"w{i + 1}", "start": pts[i], "end": pts[(i + 1) % 4], "thickness_m": 0.2,
              "scanned": {"length_m": 5 if i % 2 == 0 else 4, "height_m": CEILING_MM / 1000}} for i in range(4)]
    o1 = {"opening_id": "o1", "type": "window", "wall_id": "w1", "offset_m": (WALL_M - WINDOW["width_m"]) / 2, **WINDOW}
    room = Room.model_validate({"walls": walls, "openings": [o1], "floor": [list(p) for p in pts]})
    frame = frame_from_opening(room, "o1")
    out = solve(spec, frame, {"mount": "ceiling"}, {"mm": CEILING_MM, "ok": True, "confirmed": True, "src": "measured"})
    o = out["rail"]["origin_xz"]
    out["window"] = dict(WINDOW)
    out["window_x_m"] = round((frame.center[0] - o[0]) * frame.u[0] + (frame.center[1] - o[1]) * frame.u[1], 6)
    return out


def pose_nodes(spec: dict, curtain: dict, state: dict) -> dict:
    """웹 applyCurtainPose와 같은 노드 값 (Blender 좌표: glTF x = Blender x, 높이는 set_z)."""
    rail, cap, L = curtain["rail"], spec["rail"]["cap_mm"], curtain["rail"]["length_mm"]
    dy = (rail["y_mm"] - spec["ref"]["rail_top_mm"]) / 1000
    nodes = {"Rail_Body": {"scale_x": (L - 2 * cap) / 1000},
             "Rail_Cap_L": {"x": -(L / 2 - cap / 2) / 1000}, "Rail_Cap_R": {"x": (L / 2 - cap / 2) / 1000}}
    brackets = rail.get("brackets") or [] if rail["mount"] == "wall_top" else []
    for i in range(spec["rail"]["brackets_max"]):
        nodes[f"Rail_Bracket_{i + 1:02d}"] = {"visible": i < len(brackets), "x": brackets[i] / 1000 if i < len(brackets) else 0.0}
    for key in ("inner", "outer"):
        lay = spec["layers"][key]
        for side in ("L", "R"):
            panel = curtain["panels"][key][side]
            pose = panel_pose(panel, lay, min(1.0, max(0.0, float(state[key]))))
            for i in range(lay["modules_max"]):
                vis = i < panel["count"]
                nodes[f"{lay['prefix']}_{side}_M{i:02d}"] = (
                    {"visible": True, "x": pose["modules"][i]["x_mm"] / 1000, "stack": pose["weight"], "drop": dy}
                    if vis else {"visible": False})
    return {"set_z": dy, "nodes": nodes}


def make_jobs(out: Path) -> Path:
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    c = render_curtain(spec)
    r = out / "renders"
    renders, done = [], {}
    for name, (state, _photo, _label) in STATES.items():
        key = json.dumps(state, sort_keys=True)
        if key in done:          # C는 A와 같은 모습: 같은 렌더를 사진 3과 비교한다
            continue
        done[key] = name
        for view, v in VIEWS.items():
            renders.append({"out": str(r / f"{name}_{view}.png"), "pose": pose_nodes(spec, c, state), "view": v, "res": [900, 720]})
    renders.append({"out": str(r / "thumb.png"), "pose": pose_nodes(spec, c, STATES["C"][0]),
                    "view": {"az": 30, "el": 10, "lens": 50, "margin": 0.9}, "res": [512, 512], "thumb": True})
    job = {"glb": str(GLB), "window": {**c["window"], "x_m": c["window_x_m"]}, "ceiling_m": CEILING_MM / 1000,
           "curtain": {k: c[k] for k in ("geometry_state", "rail", "panels", "drop_mm")}, "aliases": {"C": done[json.dumps(STATES["C"][0], sort_keys=True)]},
           "renders": renders}
    out.mkdir(parents=True, exist_ok=True)
    path = out / "jobs.json"
    path.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
    print("jobs", len(renders), path)
    return path


def score_verdict(scores: dict) -> dict:
    """항목마다 look·material 둘 다 70 이상이어야 통과 (평균으로 한쪽 부족을 가리지 않는다). 80 미만은 목표 미달로 따로."""
    missing = [k for k in SCORE_KEYS if k not in scores]
    if missing:
        raise ValueError(f"점수 없음: {missing}")
    below, below_target = [], []
    for k in SCORE_KEYS:
        for m in ("look", "material"):
            v = scores[k][m]
            if v < PASS:
                below.append(f"{k}.{m}")
            elif v < TARGET:
                below_target.append(f"{k}.{m}")
    return {"pass": not below, "below": below, "below_target": below_target}


def compose(out: Path, refs: Path) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    def flat(path: Path, bg=(236, 235, 233)) -> Image.Image:
        im = Image.open(path).convert("RGBA")
        base = Image.new("RGBA", im.size, (*bg, 255))
        base.alpha_composite(im)
        return base.convert("RGB")

    def fit_h(im, h):
        return im.resize((round(im.size[0] * h / im.size[1]), h), Image.LANCZOS)

    def label(im, text, size=20):
        d, f = ImageDraw.Draw(im), ImageFont.truetype(FONT, size)
        d.rectangle([0, 0, d.textlength(text, font=f) + 16, size + 12], fill=(20, 20, 20))
        d.text((8, 4), text, fill=(255, 255, 255), font=f)
        return im

    def row(images, gap=12, bg=(245, 244, 242)):
        S = Image.new("RGB", (sum(i.size[0] for i in images) + gap * (len(images) - 1), max(i.size[1] for i in images)), bg)
        x = 0
        for i in images:
            S.paste(i, (x, 0))
            x += i.size[0] + gap
        return S

    job = json.loads((out / "jobs.json").read_text(encoding="utf-8"))
    r, sheets, H = out / "renders", out / "sheets", 520
    sheets.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, (_state, photo, text) in STATES.items():
        src = job["aliases"].get(name, name)
        ims = []
        if photo:
            ims.append(label(fit_h(Image.open(refs / f"{photo}.png").convert("RGB"), H), f"사진 {photo}"))
        for view in VIEWS:
            ims.append(label(fit_h(flat(r / f"{src}_{view}.png"), H), f"{text} · {'정면' if view == 'front' else '사선'}"))
        im = row(ims)
        im.save(sheets / f"row_{name}.jpg", quality=88)
        rows.append(im)
    W = max(i.size[0] for i in rows)
    S = Image.new("RGB", (W, sum(i.size[1] for i in rows) + 12 * (len(rows) - 1)), (245, 244, 242))
    y = 0
    for i in rows:
        S.paste(i, (0, y))
        y += i.size[1] + 12
    S.save(sheets / "sheet.jpg", quality=85)
    print("sheet", sheets / "sheet.jpg")
    return sheets / "sheet.jpg"


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    j = sub.add_parser("jobs")
    j.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("compose")
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--refs", type=Path, required=True)
    k = sub.add_parser("check")
    k.add_argument("--scores", type=Path, default=HERE / "scores.json")
    a = ap.parse_args(argv)
    if a.cmd == "jobs":
        make_jobs(a.out)
    elif a.cmd == "compose":
        compose(a.out, a.refs)
    else:
        v = score_verdict(json.loads(a.scores.read_text(encoding="utf-8")))
        print(json.dumps(v, ensure_ascii=False))
        raise SystemExit(0 if v["pass"] else 1)


if __name__ == "__main__":
    main()
