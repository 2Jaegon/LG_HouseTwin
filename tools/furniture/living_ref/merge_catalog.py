"""기존 v2 catalog.json에 추가분(catalog-additions.json)을 더해 새 파일로 쓴다. 원본은 건드리지 않는다.

    python merge_catalog.py <기존 catalog.json> <catalog-additions.json> <새 catalog 경로>

같은 id가 이미 있거나 출력 경로가 원본과 같으면 아무것도 쓰지 않고 멈춘다.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def merge(base: dict, add: dict) -> dict:
    ids = {a["id"] for a in base["assets"]}
    dup = sorted(a["id"] for a in add["assets"] if a["id"] in ids)
    if dup:
        raise SystemExit(f"이미 있는 id라 멈춤: {dup[:5]}{' …' if len(dup) > 5 else ''}")
    if add.get("schemaVersion") != base.get("schemaVersion"):
        raise SystemExit(f"schemaVersion 다름: {base.get('schemaVersion')} vs {add.get('schemaVersion')}")
    out = dict(base)
    out["assets"] = list(base["assets"]) + list(add["assets"])
    batches = {s["batch"] for s in base.get("referenceSets", [])}
    out["referenceSets"] = list(base.get("referenceSets", [])) + [s for s in add.get("referenceSets", [])
                                                                  if s["batch"] not in batches]
    return out


def main(argv):
    if len(argv) != 3:
        raise SystemExit(__doc__)
    src, add, dst = (Path(p) for p in argv)
    if dst.resolve() == src.resolve():
        raise SystemExit("원본 catalog.json을 덮어쓰지 않는다. 다른 출력 경로를 주세요.")
    base = json.loads(src.read_text(encoding="utf-8"))
    extra = json.loads(add.read_text(encoding="utf-8"))
    out = merge(base, extra)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(base['assets'])} + {len(extra['assets'])} = {len(out['assets'])} → {dst}")


if __name__ == "__main__":
    main(sys.argv[1:])
