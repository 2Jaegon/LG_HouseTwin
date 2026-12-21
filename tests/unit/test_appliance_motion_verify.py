"""가전 작동 자료(appliance_motion.json.gz)의 파일 검증: 줄 끝만 다른 체크아웃에서도 같은 파일로 본다.

리그(.json)는 글 파일이라 Windows(autocrlf)에서는 CRLF, 배포 서버(리눅스)에서는 LF로 받는다.
해시가 한쪽 줄 끝으로만 맞으면 다른 쪽에서는 모든 모델이 '작동 확인 자료 없음'이 된다.
"""
import gzip
import hashlib
import json

import pytest

from recommender import appliance_motion as am

GLB = b"glTF\x02\x00\r\n\x00binary\n"
RIG_LF = b'{\n  "parts": [\n    {"id": "door"}\n  ]\n}\n'
RIG_CRLF = RIG_LF.replace(b"\n", b"\r\n")
sha = lambda data: hashlib.sha256(data).hexdigest()  # noqa: E731


@pytest.fixture
def packet(tmp_path, monkeypatch):
    monkeypatch.setattr(am, "PRODUCT_INDEX", tmp_path / "index.json")
    (tmp_path / "rigs").mkdir()

    def make(name, rig_on_disk, rig_hash, glb_hash=sha(GLB)):
        (tmp_path / f"{name}.glb").write_bytes(GLB)
        (tmp_path / "rigs" / f"{name}.json").write_bytes(rig_on_disk)
        row = {"file": f"{name}.glb", "rig": f"rigs/{name}.json", "sha256": {"file": glb_hash, "rig": rig_hash}}
        return am._verified_row(name, row, {name: {"file": row["file"], "rig": row["rig"]}})
    return make


def test_rig_recorded_on_windows_verifies_on_a_linux_checkout(packet):
    assert packet("a", RIG_LF, sha(RIG_CRLF))


def test_rig_recorded_on_linux_verifies_on_a_windows_checkout(packet):
    assert packet("b", RIG_CRLF, sha(RIG_LF))


def test_rig_with_other_content_is_still_refused(packet):
    assert not packet("c", RIG_LF.replace(b"door", b"lid"), sha(RIG_CRLF))


def test_model_file_is_compared_byte_for_byte(packet):
    # glb는 바이너리다: 줄 끝 문자처럼 보이는 바이트를 바꾼 것은 다른 파일이다
    assert not packet("d", RIG_LF, sha(RIG_LF), glb_hash=sha(GLB.replace(b"\r\n", b"\n")))


def test_every_recorded_model_verifies_in_this_checkout():
    with gzip.open(am.CATALOG, "rt", encoding="utf-8") as stream:
        recorded = json.load(stream)["models"]
    am.models.cache_clear()
    assert set(am.models()) == set(recorded)


@pytest.mark.parametrize("public_only,excluded", [(True, True), (False, False)])
def test_unverified_model_leaves_candidates_only_when_the_catalog_is_the_public_list(tmp_path, public_only, excluded):
    """공개 목록(검증한 모델)만 내놓을 때 자료 없는 모델이 끼면 후보에서 뺀다. 전체 카탈로그에서는 확인 항목으로 남긴다."""
    from core.models import Room
    from core.service import Service

    svc = Service(storage=tmp_path / "st")
    sku = next(p.sku for p in svc.catalog.products if p.category == "refrigerator" and p.sku not in am.models())
    svc.catalog.public_only = public_only
    app = {"placement_id": "new1", "sku": sku, "center_xz": [2, 2], "yaw_rad": 0, "size_m": [.9, 1.8, .7]}
    p = {"scene_state": {"placements": [app], "hidden_objects": []}}
    checks = svc._planned_appliance_motion(Room(walls=[]), p, [app])
    assert {c["code"] for c in checks} >= {"appliance_motion_unconfirmed"}
    assert all(c["status"] == "check" for c in checks)
    assert bool(svc._appliance_operation_exclusions(checks)) is excluded
