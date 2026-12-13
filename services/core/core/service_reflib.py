"""내부 디자인 레퍼런스 묶음을 DB에 두고 읽는다 (docs/hauni-flow/REFERENCE_PLAN.md L0).

사진·목록·태그를 모두 문서 저장소에 넣는다 (SQLite·Postgres 같은 모양). git과 storage 폴더에는 사진을 두지 않는다.
- ref_item  : 사진 한 장의 기록. public(고객 쪽으로 나가도 되는 값)과 source(내부 추적용 출처·권리)를 나눠 둔다.
- ref_photo : 사진 바이트 (base64). id는 '<사진 id>:<thumb|detail>'. 목록을 만들 때는 읽지 않는다.
- ref_meta  : 묶음 판 번호와 태그 사전.
사진을 내려 주는 API는 없다. 고객 갤러리(ReferenceMixin.references)와도 섞지 않는다.
"""
from __future__ import annotations

import base64

from . import reference_library as lib


class RefLibMixin:
    def import_reference_library(self, path) -> dict:
        """묶음 전체를 검증한 뒤 넣는다. 다시 넣으면 같은 id는 바뀌고, 새 묶음에 없는 것은 지운다."""
        pack = lib.read_package(path)  # 틀리면 여기서 Invalid. 아직 아무것도 쓰지 않았다
        records, photos = pack["records"], pack["photos"]
        keep = {r["public"]["id"] for r in records}
        for old in self.db.list("ref_item"):
            if old["public"]["id"] not in keep:
                self.db.delete_by_parent("ref_photo", old["public"]["id"])
                self.db.delete("ref_item", old["public"]["id"])
        tags = {}
        for r in records:
            self.db.put("ref_item", r["public"]["id"], r, parent=r["public"]["room"])
            for t in r["tag_info"]:
                tags.setdefault(t["id"], {"id": t["id"], "label": t["label"], "category": t["category"]})
        for (ref_id, size), data in photos.items():
            self.db.put("ref_photo", f"{ref_id}:{size}", {"mime": "image/webp", "b64": base64.b64encode(data).decode("ascii")}, parent=ref_id)
        out = lib.summary(records, photos, pack["library_version"])
        self.db.put("ref_meta", "library", {**out, "tags": sorted(tags.values(), key=lambda t: (t["category"], t["id"]))})
        self.db.audit("reference_library_import", detail=out)
        return out

    def reference_library(self, room: str | None = None, tags: list[str] | None = None) -> dict:
        """사진 없는 목록. tags를 주면 확인한 태그를 모두 가진 것만. 출처·저자·제목·사진 경로는 싣지 않는다."""
        from .service import Invalid
        if room is not None and room not in lib.ROOMS:
            raise Invalid("방은 kitchen이나 living이에요")
        want = set(tags or [])
        items = [r["public"] for r in self.db.list("ref_item", parent=room)]
        items = sorted((i for i in items if want <= set(i["tags"])), key=lambda i: i["id"])
        meta = self.db.get("ref_meta", "library") or {}
        return {"library_version": meta.get("library_version"), "public_image_display": False,
                "tags": meta.get("tags", []), "items": items}

    def reference_library_photo(self, ref_id: str, size: str = "detail") -> tuple[bytes, str] | None:
        """내부 작업(부위 분석·검수)용 사진. 고객에게 내려 주는 길에 연결하지 않는다."""
        from .service import Invalid
        if size not in lib.SIZES:
            raise Invalid("사진 크기는 thumb이나 detail이에요")
        doc = self.db.get("ref_photo", f"{ref_id}:{size}")
        return (base64.b64decode(doc["b64"]), doc["mime"]) if doc else None

    def _ref_item(self, ref_id: str) -> dict:
        from .service import NotFound
        doc = self.db.get("ref_item", ref_id)
        if not doc:
            raise NotFound("모르는 레퍼런스예요")
        return doc

    def reference_library_source(self, ref_id: str) -> dict:
        """내부 추적용 출처·권리."""
        return self._ref_item(ref_id)["source"]

    def reference_library_parts(self, ref_id: str) -> dict:
        """팀원이 채운 부위별 분석과 모델·마감 연결."""
        doc = self._ref_item(ref_id)
        return {"component_annotations": doc["component_annotations"], "asset_bindings": doc["asset_bindings"]}
