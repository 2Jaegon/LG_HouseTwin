"""Nested archives are data: select only hashed GLBs/images, never their code."""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import zipfile

import pytest

spec = importlib.util.spec_from_file_location("appliance_extract", Path(__file__).resolve().parents[2] / "tools/catalog/extract_uploaded_appliances.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def zip_bytes(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return buf.getvalue()


@pytest.fixture
def source(tmp_path):
    raw = b"original GLB bytes"
    archive = zip_bytes({"family.zip": zip_bytes({"web/model.glb": raw, "qa/SKU-front.png": b"image",
                        "integration/evil.py": b"raise RuntimeError('must never execute')", "../../outside.js": b"evil"})})
    (tmp_path / "bundle.zip").write_bytes(archive)
    plan = {"archives": [{"name": "bundle.zip", "sha256": hashlib.sha256(archive).hexdigest()}],
            "glbs": {"G": {"archive": "bundle.zip", "pack": "family.zip", "file": "web/model.glb", "source_sha256": hashlib.sha256(raw).hexdigest()}},
            "models": [{"archive": "bundle.zip", "pack": "family.zip", "images": ["qa/SKU-front.png"]}]}
    return tmp_path, plan, raw


def test_only_allowlisted_bytes_are_extracted_and_source_hashes_preserved(source):
    downloads, plan, raw = source
    out = downloads / "out"
    result = module.extract(plan, downloads, out)
    assert (out / result["glbs"]["G"]).read_bytes() == raw
    assert len(list(out.iterdir())) == 3
    assert {p.suffix for p in out.iterdir()} == {".glb", ".png", ".json"}
    assert json.loads((out / "inputs.json").read_text()) == result


@pytest.mark.parametrize("bad", ["archive_hash", "raw_hash", "traversal", "code"])
def test_invalid_hash_path_or_code_never_becomes_model_input(source, bad):
    downloads, plan, _ = source
    plan = copy.deepcopy(plan)
    if bad == "archive_hash":
        plan["archives"][0]["sha256"] = "0" * 64
    elif bad == "raw_hash":
        plan["glbs"]["G"]["source_sha256"] = "0" * 64
    elif bad == "traversal":
        plan["glbs"]["G"]["file"] = "../../outside.glb"
    else:
        plan["glbs"]["G"]["file"] = "integration/evil.py"
    with pytest.raises(ValueError):
        module.extract(plan, downloads, downloads / "out")


def test_oversized_or_encrypted_archive_entry_is_rejected():
    class Fake:
        def getinfo(self, _):
            return type("Entry", (), {"file_size": 128_000_001, "flag_bits": 0})()
    with pytest.raises(ValueError):
        module.member(Fake(), "web/model.glb")
