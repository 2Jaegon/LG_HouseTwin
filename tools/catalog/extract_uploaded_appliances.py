"""Read only explicitly planned GLBs/images from nested ZIPs; never extract code."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def member(z, name):
    p = PurePosixPath(name.replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts or ":" in name:
        raise ValueError("Unsafe ZIP member")
    info = z.getinfo(name)
    if info.file_size > 128_000_000 or info.flag_bits & 1:
        raise ValueError("Oversized/encrypted ZIP member")
    return z.read(info)


def extract(plan, downloads, output):
    downloads, output = Path(downloads).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    for archive in plan["archives"]:
        file = (downloads / archive["name"]).resolve()
        if file.parent != downloads or digest(file.read_bytes()) != archive["sha256"]:
            raise ValueError("Archive path/hash mismatch")
    result = {"glbs": {}, "images": {}}
    packs = {}
    for key, item in plan["glbs"].items():
        packs.setdefault((item["archive"], item["pack"]), {"glbs": [], "images": set()})["glbs"].append((key, item))
    for model in plan["models"]:
        packs[(model["archive"], model["pack"])]["images"].update(model.get("images") or [])
    for (archive, pack), items in packs.items():
        with zipfile.ZipFile(downloads / archive) as outer:
            nested = member(outer, pack)
        with zipfile.ZipFile(io.BytesIO(nested)) as z:
            for key, item in items["glbs"]:
                if not item["file"].endswith(".glb"):
                    raise ValueError("Only GLBs are model inputs")
                data = member(z, item["file"])
                if digest(data) != item["source_sha256"]:
                    raise ValueError("Raw GLB hash mismatch")
                filename = digest(key.encode()) + ".glb"
                (output / filename).write_bytes(data)
                result["glbs"][key] = filename
            for image in sorted(items["images"]):
                if PurePosixPath(image).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                    raise ValueError("Only raster images are thumbnail inputs")
                key = "::".join((archive, pack, image))
                filename = digest(key.encode()) + PurePosixPath(image).suffix.lower()
                (output / filename).write_bytes(member(z, image))
                result["images"][key] = filename
    (output / "inputs.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--downloads", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    result = extract(json.loads(Path(args.plan).read_text(encoding="utf-8")), args.downloads, args.out)
    print(f"Extracted only {len(result['glbs'])} GLBs and {len(result['images'])} images")
