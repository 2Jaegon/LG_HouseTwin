"""이중 커튼 전달 ZIP 두 개를 만든다: 웹 적용용(GLB·썸네일·색·장착 기준·카탈로그 항목·README·QA)과 원본(blend·Fusion·텍스처·다시 만들기).
    uv run python tools/furniture/curtain_ref/package.py --out <OUT> --dest <ZIP 폴더> --date YYYYMMDD [--refs <사진 폴더>]
참고 사진과 비교 시트는 넣지 않는다. 넣을 파일 이름에 refs·sheet가 있거나, --refs 사진과 내용이 같은 파일이 있으면 멈춘다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPEC = ROOT / "data/curtains/double_wave.json"
README = Path(__file__).with_name("README.md")
QA_DOC = ROOT / "docs/curtain-double-2026-12-09.md"
SCORES = Path(__file__).with_name("scores.json")
BANNED = ("refs", "sheet")
NAME = "HouseTwin_Curtain_DoubleWave"


def _need(p: Path) -> Path:
    if not p.is_file():
        raise SystemExit(f"없음: {p}")
    return p


def _files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*") if p.is_file()) if folder.is_dir() else []


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _guard(members: dict[str, object], photo_shas: set[str]) -> None:
    """넣을 파일에 사진·비교 시트가 섞였으면 멈춘다 (이름, 그리고 --refs 사진과 같은 내용)."""
    for arc, src in members.items():
        names = [arc] + ([src.name] if isinstance(src, Path) else [])
        if any(b in n.lower() for n in names for b in BANNED):
            raise SystemExit(f"사진·비교 시트는 넣지 않는다: {arc}")
        if isinstance(src, Path) and photo_shas and _sha(src) in photo_shas:
            raise SystemExit(f"참고 사진과 같은 파일이라 넣지 않는다: {arc}")


def mount_spec(spec: dict) -> dict:
    rail = spec["rail"]
    fixed = ["CurtainSet", "Rail", "Rail_Body", "Rail_Cap_L", "Rail_Cap_R", "Inner_L", "Inner_R", "Outer_L", "Outer_R"]
    fixed += [f"Rail_Bracket_{i:02d}" for i in range(1, rail["brackets_max"] + 1)]
    layers = spec["layers"]
    return {
        "model": spec["key"],
        "units": "mm",
        "origin": "GLB 원점 = 레일 가운데의 벽 실내 면(z 0), 바닥(y 0). +X는 실내에서 창을 볼 때 오른쪽, +Z는 실내 쪽, +Y는 위",
        "ref": spec["ref"],
        "rail": {k: rail[k] for k in ("inner_z_mm", "outer_z_mm", "h_mm", "cap_mm", "body_ref_len_mm", "len_min_mm", "len_max_mm", "brackets_max")},
        "height": {
            "ceiling": "레일 윗면 = 천장 높이. 천장 높이를 모르면 need_ceiling으로 저장만 하고 그리지 않는다",
            "wall_top": f"레일 윗면 = 창 위 + {rail['wall_top_above_window_mm']}, 천장 − {rail['ceiling_margin_mm']}을 넘지 않는다",
            "panel_top_below_rail_mm": rail["panel_top_below_rail_mm"],
            "floor_gap_mm": spec["floor_gap_mm"],
            "drop": f"원단 길이 = 레일 윗면 − {rail['panel_top_below_rail_mm']} − {spec['floor_gap_mm']}",
            "set_offset": f"CurtainSet 노드를 y로 (레일 윗면 − {spec['ref']['rail_top_mm']})만큼 옮긴다",
        },
        "extension": "레일 양옆 확장 = 다 열었을 때 두 층의 모인 천이 유리를 가리지 않는 가장 짧은 길이(10 mm 단위). "
                     "창 옆 여유(옆 벽 면에서 20 mm 띄움)를 넘지 않고, 모자라면 limited(완전 개방 어려움)와 가리는 폭을 저장한다",
        "rail_length": "레일 길이 = 창 폭 + 양옆 확장. Rail_Body만 x 배율로 길이를 맞추고 Rail_Cap_L·R을 양 끝으로 옮긴다(원단은 배율을 쓰지 않는다)",
        "brackets": f"벽 상단형만 min({rail['brackets_max']}, ceil(레일 길이 / 1000) + 1)개를 보이고, 천장형은 모두 숨긴다",
        "nodes": {
            "fixed": fixed,
            "panel_module": "{prefix}_{side}_M{nn:02d}",
            "prefix": {k: v["prefix"] for k, v in layers.items()},
            "side": ["L", "R"],
            "parent": "{prefix}_{side}",
            "modules_max": {k: v["modules_max"] for k, v in layers.items()},
            "material": {k: v["material"] for k, v in layers.items()},
            "move": "여닫을 때 칸 노드의 x만 옮긴다(웹 panelPose = 서버 panel_pose). 칸 수는 레일 길이로 정하고, 쓰지 않는 칸은 레일 끝 뭉치 안에 겹쳐 둔다",
        },
        "morph_order": sorted(("stack", "drop"), key=lambda k: spec["morph"][k]),
        "morph": {
            "stack": "0 펼친 물결(닫힘 간격) ~ 1 모인 물결(모인 간격)",
            "drop": f"(레일 윗면 − {spec['ref']['rail_top_mm']}) / {spec['morph']['drop_ref_mm']}",
        },
        "outer_color": "겉 재질(Outer_Fabric)만 커튼마다 복제해 색을 바꾼다. 속 재질과 다른 커튼은 그대로다",
    }


def qa_md(out: Path) -> str:
    qa = json.loads(_need(out / "qa-glb.json").read_text(encoding="utf-8"))
    lines = ["# 이중 커튼 검수 (QA)", "", "## GLB 검수 (bl_verify.py, qa-glb.json)", "",
             f"결과: {'통과' if qa.get('ok') else '실패'}", "", "| 항목 | 결과 | 내용 |", "|---|---|---|"]
    lines += [f"| {c['name']} | {'통과' if c['ok'] else '실패'} | {str(c.get('detail', '')).replace('|', '/')} |" for c in qa.get("checks", [])]
    lines += ["", "## Fusion 레일 간격", ""]
    fusion = out / "fusion"
    if (fusion / "result-summary.json").is_file():  # fusion_job.py가 Fusion에서 다시 잰 결과
        lines += ["```json", (fusion / "result-summary.json").read_text(encoding="utf-8").strip(), "```"]
    elif (fusion / "STATUS.txt").is_file():
        lines += [(fusion / "STATUS.txt").read_text(encoding="utf-8").strip()]
    else:
        lines += ["Fusion 결과 없음"]
    if SCORES.is_file():
        sc = json.loads(SCORES.read_text(encoding="utf-8"))
        lines += ["", "## 외형·재질 점수 (Blender 비교 렌더: GLB 검수 완료 / HouseTwin 편집기 미검수)", "",
                  sc.get("method", ""), "", "| 대상 | 외형 | 재질 | 메모 |", "|---|---|---|---|"]
        lines += [f"| {k} | {sc[k]['look']} | {sc[k]['material']} | {sc[k].get('note', '')} |" for k in ("inner", "outer", "set") if k in sc]
    lines += ["", "## 편집기 검수", ""]
    doc = _need(QA_DOC).read_text(encoding="utf-8").splitlines()
    lines += ["#" + ln if ln.startswith("#") else ln for ln in doc[1:]]
    return "\n".join(lines).rstrip() + "\n"


def rebuild_md(readme: str) -> str:
    """README의 '다시 만들기' 절만 떼어 원본 ZIP에 넣는다."""
    part = readme.split("\n## 다시 만들기", 1)
    if len(part) < 2:
        raise SystemExit("README에 '## 다시 만들기' 절이 없다")
    return "# 이중 커튼 다시 만들기" + part[1].split("\n## ", 1)[0].rstrip() + "\n"


def _write(path: Path, members: dict[str, object]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for arc, src in members.items():
            if isinstance(src, Path):
                z.write(src, arc)
            else:
                z.writestr(arc, src)
    return path


def build(out: Path, dest: Path, date: str, refs: Path | None = None) -> tuple[Path, Path]:
    out, dest = Path(out), Path(dest)
    spec_text = _need(SPEC).read_text(encoding="utf-8")
    spec = json.loads(spec_text)
    readme = _need(README).read_text(encoding="utf-8")
    web: dict[str, object] = {
        "double_wave.glb": _need(out / "double_wave.glb"),
        "double_wave.png": _need(out / "renders/thumb.png"),
        "colors.json": json.dumps({"default": spec["default_color"], "colors": spec["colors"]}, ensure_ascii=False, indent=1),
        "mount-spec.json": json.dumps(mount_spec(spec), ensure_ascii=False, indent=1),
        "catalog-entry.json": spec_text,
        "README.md": readme,
        "QA.md": qa_md(out),
    }
    src: dict[str, object] = {"double_wave.blend": _need(out / "double_wave.blend")}
    for folder in ("fusion", "textures"):
        for p in _files(out / folder):
            src[f"{folder}/{p.relative_to(out / folder).as_posix()}"] = p
    src["REBUILD.md"] = rebuild_md(readme)
    photo_shas = {_sha(p) for p in _files(Path(refs))} if refs else set()
    _guard(web, photo_shas)
    _guard(src, photo_shas)
    dest.mkdir(parents=True, exist_ok=True)
    return _write(dest / f"{NAME}_web_{date}.zip", web), _write(dest / f"{NAME}_source_{date}.zip", src)


def main() -> None:
    ap = argparse.ArgumentParser(description="이중 커튼 전달 ZIP 두 개")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--dest", required=True, type=Path)
    ap.add_argument("--date", required=True)
    ap.add_argument("--refs", type=Path, help="참고 사진 폴더 (같은 내용의 파일이 섞이면 멈춘다)")
    a = ap.parse_args()
    for z in build(a.out, a.dest, a.date, a.refs):
        print(f"{z.name}  {math.ceil(z.stat().st_size / 1024)} KB")
        with zipfile.ZipFile(z) as f:
            for i in f.infolist():
                print(f"  {i.filename}  {i.file_size:,} B")


if __name__ == "__main__":
    main()
