"""개폐 동작 자료(appliance_motion.json.gz)는 모델·리그 파일 해시로 확인한다.
윈도우 PC는 리그 JSON을 CRLF로, 운영 서버(리눅스)는 LF로 받는다. 어느 쪽에서 받아도 같은 모델이 확인돼야 한다
(12-22: 해시를 CRLF 파일로 만들어 운영에서는 모든 모델의 문 열림 자료가 빠지고 ㄱ자 주방이 빠졌다)."""
import gzip
import json

from recommender import appliance_motion as am


def _rows():
    return json.load(gzip.open(am.CATALOG, "rt", encoding="utf-8"))["models"]


def test_rig_hash_is_the_same_on_lf_and_crlf_checkouts(tmp_path):
    rows = _rows()
    assert rows
    for sku, row in rows.items():
        raw = (am.PRODUCT_INDEX.parent / row["rig"]).read_bytes().replace(b"\r\n", b"\n")
        lf, crlf = tmp_path / f"{sku}.lf.json", tmp_path / f"{sku}.crlf.json"
        lf.write_bytes(raw)
        crlf.write_bytes(raw.replace(b"\n", b"\r\n"))
        assert am._digest(lf) == am._digest(crlf) == row["sha256"]["rig"], sku


def test_every_motion_row_is_verified_here():
    am.models.cache_clear()
    assert set(am.models()) == set(_rows())
