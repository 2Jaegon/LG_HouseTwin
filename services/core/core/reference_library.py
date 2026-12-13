"""내부 디자인 레퍼런스 묶음 읽기 (docs/hauni-flow/REFERENCE_PLAN.md L0).

팀원이 모은 사진·태그 ZIP(또는 그것을 푼 폴더)을 DB에 넣을 기록으로 바꾼다. 여기서는 읽고 검증만 하고, 저장은 service_reflib가 한다.

- 묶음은 믿지 않는다. 판 번호·개수·방·경로·파일 종류·크기·체크섬이 모두 맞아야 하고, 하나라도 틀리면 Invalid.
- ZIP은 풀지 않고 이름으로 읽는다. 사진 경로는 01_images 아래의 webp만 받는다.
- 사진은 내부 참고용이다. 고객에게 가는 기록(public)에는 사진·출처·저자·제목을 넣지 않는다.

들여오기: uv run python -m core.reference_library <ZIP 또는 폴더>
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

from recommender.cabinet import KINDS, palette

SCHEMA_VERSION = "2.0-internal"
ROOMS = ("kitchen", "living")
SIZES = {"thumb": "thumbnail", "detail": "detail"}  # 우리 이름 → 묶음의 files 키
MAX_PHOTO_BYTES = 1_000_000  # 받은 묶음에서 가장 큰 사진이 177 KB다
MAX_JSON_BYTES = 20_000_000
_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_PHOTO = re.compile(r"01_images/[a-z]+/(thumbs|details)/[A-Za-z0-9._-]+\.webp")
_MANIFEST = "02_catalog/manifest.json"
# 팀원이 채우는 작업표. 부위·상태 낱말은 묶음의 03_tags/component-vocabulary.json과 같다
_ANNOTATIONS = re.compile(r"03_tags/component-annotations[^/]*\.csv")
_BINDINGS = re.compile(r"04_model_material_mapping/reference-bindings[^/]*\.csv")
PARTS = ("upper_cabinet", "base_cabinet", "tall_cabinet", "island_cabinet", "countertop", "backsplash", "cabinet_door", "handle", "plinth",
         "living_storage", "tv_unit", "bookcase", "sofa", "coffee_table", "dining_table", "wall_finish", "floor_finish", "lighting")
STATUSES = ("not_started", "candidate", "visually_reviewed", "needs_confirmation")


def _invalid(msg: str):
    from .service import Invalid
    return Invalid(f"레퍼런스 묶음을 넣지 못했어요: {msg}")


class _Pack:
    """ZIP이나 푼 폴더를 같은 방식으로 읽는다. 이름은 묶음 맨 위 폴더 기준이다."""

    def __init__(self, path):
        self.path = Path(path)
        if self.path.is_dir():
            self.zip, self.top = None, ""
            self.sizes = {p.relative_to(self.path).as_posix(): p.stat().st_size for p in self.path.rglob("*") if p.is_file()}
        elif zipfile.is_zipfile(self.path):
            self.zip = zipfile.ZipFile(self.path)
            tops = [n[: -len(_MANIFEST)] for n in self.zip.namelist() if n.endswith(_MANIFEST)]
            if len(tops) != 1:
                raise _invalid("목록 파일(02_catalog/manifest.json)이 하나가 아니에요")
            self.top = tops[0]
            self.sizes = {i.filename[len(self.top):]: i.file_size for i in self.zip.infolist()
                          if i.filename.startswith(self.top) and not i.is_dir()}
        else:
            raise _invalid("ZIP 파일이나 푼 폴더가 아니에요")

    def read(self, name: str, limit: int) -> bytes:
        if name not in self.sizes:
            raise _invalid(f"파일이 없어요 ({name})")
        if self.sizes[name] > limit:
            raise _invalid(f"파일이 너무 커요 ({name})")
        return self.zip.read(self.top + name) if self.zip else (self.path / name).read_bytes()

    def json(self, name: str):
        try:
            return json.loads(self.read(name, MAX_JSON_BYTES).decode("utf-8-sig"))
        except (ValueError, UnicodeDecodeError):
            raise _invalid(f"JSON을 읽지 못했어요 ({name})") from None

    def close(self):
        if self.zip:
            self.zip.close()


def _tags(rows) -> list[dict]:
    out = []
    for t in rows or []:
        if isinstance(t, dict) and isinstance(t.get("id"), str) and _ID.fullmatch(t["id"]):
            out.append({"id": t["id"], "label": str(t.get("label") or t["id"]), "category": str(t.get("category") or "")})
    return out


def _sheet(pack: _Pack, pattern: re.Pattern):
    """작업표 줄을 (줄 번호, 채운 칸만)으로. 빈 줄은 건너뛴다."""
    for n in sorted(x for x in pack.sizes if pattern.fullmatch(x)):
        try:
            text = pack.read(n, MAX_JSON_BYTES).decode("utf-8-sig")
        except UnicodeDecodeError:
            raise _invalid(f"UTF-8이 아니에요 ({n}). 엑셀에서는 'CSV UTF-8'로 저장해 주세요") from None
        reader = csv.DictReader(io.StringIO(text, newline=""))
        for row in reader:
            cells = {k: v.strip() for k, v in row.items() if k and isinstance(v, str) and v.strip()}
            if cells:
                yield f"{n.rsplit('/', 1)[-1]} {reader.line_num}번째 줄", cells


def _apply_sheets(pack: _Pack, items: dict[str, dict]) -> None:
    """작업표를 사진 기록에 붙인다. 아직 안 채운 줄은 건너뛰고, 모르는 사진·부위·상태·장·마감이 있으면 줄 번호와 함께 Invalid."""
    materials = {f["id"] for g in ("panel", "top", "handle", "glass") for f in palette()[g]}

    def target(where, row):
        if row.get("reference_id") not in items:
            raise _invalid(f"{where}: 묶음에 없는 사진이에요 ({row.get('reference_id')})")
        if row.get("target_part") not in PARTS:
            raise _invalid(f"{where}: 모르는 부위예요 ({row.get('target_part')})")
        return items[row["reference_id"]]
    for where, row in _sheet(pack, _ANNOTATIONS):
        status = row.get("annotation_status", "not_started")
        if status not in STATUSES:
            raise _invalid(f"{where}: 모르는 상태예요 ({status})")
        if status == "not_started":
            continue
        it = target(where, row)
        it["component_annotations"] = [*(it.get("component_annotations") or []), {k: v for k, v in row.items() if k not in ("reference_id", "room")}]
    for where, row in _sheet(pack, _BINDINGS):
        it = target(where, row)
        if row.get("model_asset_id") and row["model_asset_id"] not in KINDS:
            raise _invalid(f"{where}: 우리에게 없는 장이에요 ({row['model_asset_id']})")
        if row.get("material_preset_id") and row["material_preset_id"] not in materials:
            raise _invalid(f"{where}: 우리에게 없는 마감이에요 ({row['material_preset_id']})")
        it["asset_bindings"] = [*(it.get("asset_bindings") or []), {k: v for k, v in row.items() if k != "reference_id"}]


def _record(it: dict) -> dict:
    """묶음의 사진 한 장 → 저장할 기록. public만 고객 쪽으로 나간다."""
    reviewed, candidates = _tags((it.get("tags") or {}).get("reviewed")), _tags((it.get("tags") or {}).get("candidates"))
    palette = [c for c in it.get("palette") or [] if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c)]
    notes = it.get("component_annotations") or []
    return {
        "public": {"id": it["id"], "room": it["room"], "scope": it.get("reference_scope"), "image_type": it.get("image_type"),
                   "tags": [t["id"] for t in reviewed], "candidates": [t["id"] for t in candidates], "palette": palette,
                   "annotated": any(isinstance(n, dict) and n.get("annotation_status") == "visually_reviewed" for n in notes)},
        "tag_info": reviewed + candidates,
        # 내부 추적용. 원문 권리 표시가 공개 라이선스여도 이 묶음의 사진은 고객에게 보이지 않는다.
        "source": {**{k: it.get(k) for k in ("title", "source_page", "source_image", "creator", "creator_url", "attribution",
                                             "date", "date_basis", "origin_batch", "collected_on")},
                   "rights": it.get("source_rights") or {}, "web_display_allowed": False},
        "component_annotations": notes,
        "asset_bindings": it.get("asset_bindings") or [],
    }


def read_package(path) -> dict:
    """{library_version, records: [기록], photos: {(id, size): bytes}}. 틀린 묶음이면 Invalid."""
    pack = _Pack(path)
    try:
        manifest = pack.json(_MANIFEST)
        if not isinstance(manifest, dict) or manifest.get("schema_version") != SCHEMA_VERSION:
            raise _invalid(f"판 번호가 {SCHEMA_VERSION}이 아니에요")
        names = sorted(n for n in pack.sizes if re.fullmatch(r"02_catalog/items/[^/]+\.json", n))
        if len(names) != manifest.get("count"):
            raise _invalid(f"사진 기록이 {len(names)}개인데 목록에는 {manifest.get('count')}개라고 적혀 있어요")
        sums = {}
        for n in pack.sizes:
            if re.fullmatch(r"06_quality/[^/]*checksums?[^/]*\.json", n):
                sums.update(pack.json(n))
        items, photos = {}, {}
        for n in names:
            it = pack.json(n)
            if not isinstance(it, dict) or not isinstance(it.get("id"), str) or not _ID.fullmatch(it["id"]):
                raise _invalid(f"id가 없거나 쓸 수 없는 글자가 있어요 ({n})")
            if it.get("room") not in ROOMS:
                raise _invalid(f"모르는 방이에요 ({it['id']}: {it.get('room')})")
            if (it["id"], "thumb") in photos:
                raise _invalid(f"같은 id가 두 번 있어요 ({it['id']})")
            for size, key in SIZES.items():
                rel = (it.get("files") or {}).get(key)
                if not isinstance(rel, str) or not _PHOTO.fullmatch(rel):
                    raise _invalid(f"사진 경로가 01_images 아래의 webp가 아니에요 ({it['id']})")
                data = pack.read(rel, MAX_PHOTO_BYTES)
                if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
                    raise _invalid(f"webp 사진이 아니에요 ({rel})")
                if rel in sums and hashlib.sha256(data).hexdigest() != sums[rel]:
                    raise _invalid(f"체크섬이 달라요 ({rel})")
                photos[(it["id"], size)] = data
            items[it["id"]] = it
        _apply_sheets(pack, items)
        return {"library_version": str(manifest.get("library_version") or ""), "records": [_record(it) for it in items.values()], "photos": photos}
    finally:
        pack.close()


def summary(records: list[dict], photos: dict, library_version: str) -> dict:
    return {"count": len(records), "rooms": dict(sorted(Counter(r["public"]["room"] for r in records).items())),
            "photos": len(photos), "annotated": sum(r["public"]["annotated"] for r in records), "library_version": library_version}


if __name__ == "__main__":
    from .service import Service
    if len(sys.argv) != 2:
        sys.exit("쓰는 법: uv run python -m core.reference_library <ZIP 또는 폴더>")
    print(json.dumps(Service().import_reference_library(sys.argv[1]), ensure_ascii=False))
