"""주방 레퍼런스 결과를 ZIP 두 개로 묶는다 (사진은 넣지 않는다).

- 웹 ZIP: 모듈 GLB, 썸네일, 카탈로그 변경분(새 마감 항목·마감 조합·레퍼런스 프리셋·모듈 목록·줄 세우기), 적용 README,
  qa-glb.json(GLB 다시 열기 검사), qa-editor.json·e2e 화면(HouseTwin 편집기 검수)
- 원본 ZIP: 도구 스크립트·photo_map.json, .blend, 절차 텍스처, Fusion 결과(있으면)
- 빼는 것: refs/(레퍼런스 사진), review/(사진 크롭이 든 비교 시트), .webp, photo_map의 사진 sha256과 같은 파일,
  viewer.html·vendor/(개발용 확인 페이지)

실행: uv run python tools/furniture/kitchen_ref/package.py --out <출력 폴더> [--dest <ZIP 폴더>] [--date 20261208]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PHOTO_MAP = HERE / "photo_map.json"
FUSION_OUT = Path.home() / "Documents" / "HouseTwinFusionJobs" / "out"
DEST = Path.home() / "Documents" / "0_프로젝트" / "3차_프로젝트"
BLOCK_DIRS = ("refs/", "review/", "vendor/")
BLOCK_NAMES = {"viewer.html"}


def photo_hashes() -> set[str]:
    return {v["sha256"] for v in json.loads(PHOTO_MAP.read_text(encoding="utf-8")).values()}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _allowed(arc: str, path: Path, shas: set[str]) -> bool:
    if arc.startswith(BLOCK_DIRS) or any(f"/{d}" in arc for d in BLOCK_DIRS) or arc in BLOCK_NAMES or arc.endswith(".webp"):
        return False
    return _sha(path) not in shas


def _glob(out: Path, sub: str, pattern: str) -> list[tuple[str, Path]]:
    d = out / sub
    return [(f"{sub}/{p.name}", p) for p in sorted(d.glob(pattern)) if p.is_file()] if d.is_dir() else []


def _keep(files: list[tuple[str, Path]], shas: set[str]) -> list[tuple[str, Path]]:
    seen, kept = set(), []
    for arc, p in files:
        if arc not in seen and p.is_file() and _allowed(arc, p, shas):
            seen.add(arc)
            kept.append((arc, p))
    return kept


def finish_delta(out: Path) -> Path:
    """이 브랜치에서 cabinet_finishes.json에 새로 생긴 마감 항목만 (기준: origin/jaegon). git이 없으면 전체."""
    cur = json.loads((ROOT / "data" / "finishes" / "cabinet_finishes.json").read_text(encoding="utf-8"))
    try:
        base = json.loads(subprocess.run(["git", "show", "origin/jaegon:data/finishes/cabinet_finishes.json"], cwd=ROOT,
                                         capture_output=True, check=True).stdout.decode("utf-8"))
    except (OSError, subprocess.CalledProcessError, ValueError):
        base = {}
    delta = {}
    for g, items in cur.items():
        if g.startswith("_") or not isinstance(items, list):
            continue
        old = {f["id"] for f in base.get(g, [])}
        new = [f for f in items if f["id"] not in old]
        if new:
            delta[g] = new
    path = out / "package" / "cabinet_finishes.delta.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"_note": "origin/jaegon 대비 새 마감 항목만. 기존 항목은 바꾸지 않았다", **delta}, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def readme(out: Path) -> Path:
    pals = json.loads((ROOT / "data" / "finishes" / "kitchen_palettes.json").read_text(encoding="utf-8"))
    refs = sorted((ROOT / "data" / "references").glob("ref_k*.json"))
    mods = json.loads((out / "build" / "modules.json").read_text(encoding="utf-8")) if (out / "build" / "modules.json").is_file() else []
    qa = json.loads((out / "qa-glb.json").read_text(encoding="utf-8")) if (out / "qa-glb.json").is_file() else {}
    n_pal = len(pals.get("palettes", pals) if isinstance(pals, dict) else pals)
    text = f"""# HouseTwin 주방 레퍼런스 모듈 (웹 패키지)

사진 레퍼런스 K1~K10에서 뽑은 주방 장을 **모듈 하나씩** 만든 결과다. 주방 전체 한 덩어리 GLB는 없다.
레퍼런스 사진은 들어 있지 않다 (워터마크·권리 미확인).

## 들어 있는 것

| 폴더·파일 | 내용 |
|---|---|
| `glb/` | 모듈 GLB {len(mods)}개. m·Y-up·정면 +Z. 최상위 빈 객체 extras.module_record에 mm 기록 |
| `thumbs/` | 모듈 썸네일 (중립 스튜디오, 검수용) |
| `lineups/` | 주방별 모듈 줄 세우기 렌더 (갤러리 그림. 배치안이 아님) |
| `catalog/kitchen_palettes.json` | 마감 조합 {n_pal}개 (부위별 마감 id, 사진에서 확인·추정·확인 불가 표시) |
| `catalog/references/` | 레퍼런스 프리셋 {len(refs)}개 (ref_k01~k10) |
| `catalog/cabinet_finishes.delta.json` | 새 마감 항목만 (기존 항목은 그대로) |
| `catalog/modules.json`, `catalog/lineups.json` | 모듈 기록·줄 세우기 기록 |
| `qa-glb.json` | GLB 다시 열기 검사 {qa.get('pass', '?')}/{qa.get('total', '?')} |
| `qa-editor.json`, `e2e/` | HouseTwin 편집기 검수 기록과 화면 |

## 적용

코드와 데이터는 PR(2Jaegon/LG_HouseTwin, `taeboshim-kitchen-ref` → `jaegon`)에 들어 있다. 이 ZIP은 검토·보관용이다.
- 웹: 주방 탭의 "사진 스타일" 카드(대표 K1·K7이 맨 앞) → 3D 미리보기 → 적용. 벽면 편집기의 "마감 조합" 카드로 색만 바꾼다.
- 적용은 사용자가 고른 가전 → 필수 장 → 수납 순서로 채운다. 수납장 폭·개수와 틈막이판만 조정하고 가전 장 폭은 그대로다.
- 빠진 필수 구성은 이유와 함께 보여 주고 자동으로 넣지 않는다.
- HEX 색은 미리보기 근사다. 마감 조합의 색 원칙은 해석이다.

## 검수 범위

- GLB 확인: 위 qa-glb.json (외경 ±1 mm, 밑면 0, 정면 +Z, 재질 이름 = 마감 id, 조명·카메라 없음)
- HouseTwin 편집기 검수: qa-editor.json (폭 2종, 벽 한 면·주방 전체, 문·창·아일랜드 통로, 색만 변경, 옮기기·저장·다시 열기, 안 맞는 경우)
"""
    path = out / "package" / "README.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def web_files(out: Path, photo_shas: set[str] | None = None) -> list[tuple[str, Path]]:
    shas = photo_hashes() if photo_shas is None else photo_shas
    files = _glob(out, "glb", "*.glb") + _glob(out, "thumbs", "*.png") + _glob(out, "lineups", "*.png") + _glob(out, "e2e", "*.png")
    files += [(n, out / n) for n in ("qa-glb.json", "qa-editor.json")]
    files += [("catalog/kitchen_palettes.json", ROOT / "data" / "finishes" / "kitchen_palettes.json"),
              ("catalog/cabinet_finishes.delta.json", finish_delta(out)),
              ("catalog/modules.json", out / "build" / "modules.json"),
              ("catalog/lineups.json", out / "build" / "lineups.json")]
    files += [(f"catalog/references/{p.name}", p) for p in sorted((ROOT / "data" / "references").glob("ref_k*.json"))]
    if (out / "build" / "modules.json").is_file():
        files.append(("README.md", readme(out)))
    return _keep(files, shas)


def source_files(out: Path, photo_shas: set[str] | None = None) -> list[tuple[str, Path]]:
    shas = photo_hashes() if photo_shas is None else photo_shas
    tools = [(f"tools/kitchen_ref/{p.name}", p) for p in sorted(HERE.iterdir()) if p.is_file() and p.suffix in (".py", ".md", ".json")]
    tools += [(f"tools/fusion/{p.relative_to(ROOT / 'tools' / 'fusion').as_posix()}", p)
              for p in sorted((ROOT / "tools" / "fusion").rglob("*")) if p.is_file() and "__pycache__" not in p.parts]
    files = tools + _glob(out, "blend", "*.blend") + _glob(out, "textures", "*.png") + _glob(out, "textures", "*.json")
    files += [("build/modules.json", out / "build" / "modules.json")]
    if FUSION_OUT.is_dir():
        files += [(f"fusion/{p.name}", p) for p in sorted(FUSION_OUT.iterdir())
                  if p.is_file() and p.name.startswith("k") and p.suffix.lower() in (".f3d", ".step", ".stp", ".json", ".png")]
    return _keep(files, shas)


def _photo_like(name: str, data: bytes, shas: set[str]) -> bool:
    return name.endswith(".webp") or name.startswith(BLOCK_DIRS) or hashlib.sha256(data).hexdigest() in shas


def write_zip(path: Path, files: list[tuple[str, Path]], shas: set[str]) -> int:
    """쓰기 전에 목록을, 쓴 뒤에 ZIP을 다시 열어 사진이 없는지 본다. 걸리면 ZIP을 지우고 ValueError (assert에 기대지 않는다)."""
    bad = [arc for arc, p in files if _photo_like(arc, p.read_bytes(), shas)]
    if bad:
        raise ValueError(f"사진으로 보이는 파일이 있어 ZIP을 만들지 않는다: {bad}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for arc, p in files:
            z.write(p, arc)
    with zipfile.ZipFile(path) as z:
        bad = [n for n in z.namelist() if _photo_like(n, z.read(n), shas)]
        count = len(z.namelist())
    if bad:
        path.unlink()
        raise ValueError(f"ZIP 안에 사진으로 보이는 파일이 있어 지웠다: {bad}")
    return count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--dest", type=Path, default=DEST)
    ap.add_argument("--date", default="20261208")
    a = ap.parse_args()
    shas = photo_hashes()
    for kind, files in (("web", web_files(a.out, shas)), ("source", source_files(a.out, shas))):
        z = a.dest / f"HouseTwin-kitchen-ref-{kind}-{a.date}.zip"
        print(z, write_zip(z, files, shas), "files")


if __name__ == "__main__":
    main()
