"""공식 PDP의 판매/본체 코드를 분리하여 업로드 TV 20종을 중복 없이 등록한다."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest
from core.models import Product

ROOT = Path(__file__).resolve().parents[2]
# 2026-12-07 LG 공식 PDP 캐시 확인값. GLB bbox와 설치 승인 수치를 뜻하지 않는다.
# incoming, canonical, body, form, w/h/d, 공식 판매가, 에너지등급, 화면 cm
TVS = [
    ("115QNED90BS", "115QNED90BS", "115QNED90BK", "stand", (2565,1524,465), 29000000, None, 290),
    ("115QNED90BW", "115QNED90BW", "115QNED90BK", "wall", (2565,1469,58.9), 29000000, None, 290),
    ("32LB650BES", "32LB650BENA", "32LB650BENA", "stand", (719,456,180), 320000, 1, 80),
    ("86MRGB83BES", "86MRGB83BEA", "86MRGB83BEA", "stand", (1929,1174,359), 4590000, None, 217),
    ("86MRGB83BEW", "86MRGB83BEW", "86MRGB83BEA", "wall", (1929,1108,51.9), 4590000, None, 217),
    ("55NU850BES", "55NU850BENA", "55NU850BENA", "stand", (1228,776,230), 890000, 1, 138),
    ("65NU850BES", "65NU850BENA", "65NU850BENA", "stand", (1447,901,269), 1120000, 1, 163),
    ("65QNED8MBES", "65QNED8MBEA", "65QNED8MBEA", "stand", (1447,901,269), 1690000, 1, 163),
    ("65QNED65BBS", "65QNED65BBA", "65QNED65BBA", "stand", (1447,901,269), 1340000, 1, 163),
    ("65NU850BEW", "65NU850BEW", "65NU850BENA", "wall", (1447,838,70.8), 1120000, 1, 163),
    ("65QNED8MBEW", "65QNED8MBEW", "65QNED8MBEA", "wall", (1447,838,70.8), 1690000, 1, 163),
    ("85QNED8MBES", "85QNED8MBEA", "85QNED8MBEA", "stand", (1890,1148,362), 2990000, 1, 214),
    ("85NU850BEW", "85NU850BEW", "85NU850BENA", "wall", (1890,1088,72.4), 1890000, 1, 214),
    ("85QNED8MBEW", "85QNED8MBEW", "85QNED8MBEA", "wall", (1890,1088,72.4), 2990000, 1, 214),
    ("75NU850BES", "75NU850BENA", "75NU850BENA", "stand", (1669,1026,361), 1340000, 1, 189),
    ("75QNED8MBES", "75QNED8MBEA", "75QNED8MBEA", "stand", (1669,1026,361), 2090000, 1, 189),
    ("75NU850BEW", "75NU850BEW", "75NU850BENA", "wall", (1669,963,72.1), 1340000, 1, 189),
    ("75QNED8MBEW", "75QNED8MBEW", "75QNED8MBEA", "wall", (1669,963,72.1), 2090000, 1, 189),
    ("75QNED65BBW", "75QNED65BBW", "75QNED65BBA", "wall", (1669,963,72.1), 1680000, 1, 189),
    ("OLED77C6QW", "OLED77C6QW", "OLED77C6QNA", "wall", (1711,982,47.1), 6190000, 4, 194),
]
OLD_PRICES = {"32LB650BENA":310000,"86MRGB83BEA":4590000,"55NU850BENA":850000,"65NU850BENA":1060000,
              "65QNED8MBEA":1740000,"65QNED65BBA":1280000,"85QNED8MBEA":2990000,"75NU850BENA":1280000,"75QNED8MBEA":2190000}


def catalog():
    return json.loads((ROOT / "data/catalog/products.json").read_text(encoding="utf-8"))


@pytest.fixture
def importer():
    spec = importlib.util.spec_from_file_location("uploaded_tvs", ROOT / "tools/catalog/add_uploaded_tvs.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def evidence():
    official, models = {}, []
    for incoming, sku, body, form, dims, price, grade, cm in TVS:
        url = f"https://www.lge.co.kr/tvs/{body.lower()}-{form}"
        key = "스탠드 포함크기 (WxHxD, mm)" if form == "stand" else "스탠드 제외크기 (WxHxD, mm)"
        text = " x ".join(f"{v:,}" for v in dims)
        if incoming == "115QNED90BS":
            text = "2,565 x 1,524 / 1,554 x 465"
        official[incoming] = {"name": f"LG TV ({'스탠드형' if form == 'stand' else '벽걸이형'})", "sku": incoming+".AKRG",
                              "model":body,"model_status":"ACTIVE","price_krw":price,"source_url":url,"final_url":url,
                              "specs":{key:text,"화면 사이즈 (베젤 미포함)":f"{cm} cm","디스플레이 종류":"LED",
                                       "에너지소비효율등급":f"{grade}등급" if grade else "비대상"}}
        models.append({"category":"tv","incoming_sku":incoming,"sku":sku,"metadata":{"glb_bbox_mm":{"w":1,"h":1,"d":1}}})
    return official, {"models":models}


@pytest.mark.parametrize("row", TVS, ids=lambda r:r[0])
def test_twenty_real_products_keep_official_sales_codes_mount_form_dimensions_and_unknown_conditions(row):
    incoming, sku, body, form, dims, price, grade, _cm = row
    products = catalog()["products"]
    p = Product.model_validate(next(p for p in products if p["sku"] == sku))
    assert p.options["sales_code"] == incoming and p.options["model_code"] == body
    assert p.install_form == form and p.install_type == "freestanding"
    assert tuple(p.product_dims_mm.model_dump().values()) == dims
    assert all(v is None for v in p.required_space_mm.model_dump().values())
    assert all(v is None for v in p.clearance_mm.model_dump().values())
    assert all(v is None for v in p.cutout_mm.model_dump().values())
    assert p.door_swing_mm is None and p.install_mm == {}
    assert p.source_url.rstrip("/").endswith(f"/tvs/{body.lower()}-{form}")
    if incoming != sku:
        assert not any(x["sku"] == incoming for x in products), "같은 공식 URL의 기존 본체 SKU를 중복 등록하지 않는다"
        assert p.price_krw == OLD_PRICES[sku]
        assert p.price_checked_at == ("2026-11-25" if sku == "65QNED65BBA" else "2026-11-20")
    else:
        assert p.price_krw == price and p.price_checked_at == "2026-12-07"
        assert p.energy_grade == grade and p.energy_checked_at == "2026-12-07"
        assert p.sale_status == "ACTIVE" and p.sale_checked_at == "2026-12-07"
        assert p.source_checked_at == "2026-12-07"


def test_115_stand_records_both_official_steps_and_visual_lower_step_choice():
    p = next(p for p in catalog()["products"] if p["sku"] == "115QNED90BS")
    notes = " ".join(p["spec_notes"])
    assert "1524" in notes and "1554" in notes and "낮은" in notes


def test_exact_url_normalization_preserves_stand_wall_identity(importer):
    fn = importer.normalize_product_url
    assert fn("https://www.lge.co.kr/product/TVS/65NU850BENA-STAND?x=1#spec") == fn("https://www.lge.co.kr/tvs/65nu850bena-stand")
    assert fn("https://www.lge.co.kr/tvs/65nu850bena-stand") != fn("https://www.lge.co.kr/tvs/65nu850bena-wall")
    with pytest.raises(ValueError):
        fn("https://example.com/tvs/65nu850bena-stand")


def test_import_adds_only_eleven_preserves_every_existing_price_and_unrelated_product_and_is_idempotent(importer):
    official, plan = evidence()
    original = catalog()
    new_skus = {r[1] for r in TVS if r[0] == r[1]}
    original["products"] = [p for p in original["products"] if p["sku"] not in new_skus]
    before = copy.deepcopy(original)
    result, report = importer.import_uploaded_tvs(original, official, plan, "2026-12-07")
    assert original == before
    assert len(result["products"]) == len(original["products"])+11
    by = {p["sku"]:p for p in result["products"]}
    for p in original["products"]:
        assert by[p["sku"]]["price_krw"] == p["price_krw"]
        assert by[p["sku"]]["price_checked_at"] == p["price_checked_at"]
        if p["sku"] not in OLD_PRICES:
            assert by[p["sku"]] == p
    assert len(report) == 20 and not any(r.get("dimension_mismatch") for r in report)
    assert importer.import_uploaded_tvs(result, official, plan, "2026-12-07")[0] == result
    assert all(Product.model_validate(p) for p in result["products"])


@pytest.mark.parametrize("change", ["duplicate_url", "wrong_plan", "wrong_sales_code", "wrong_body", "wrong_final_url", "duplicate_incoming", "duplicate_canonical"])
def test_ambiguous_or_inconsistent_identity_is_refused_without_mutation(importer, change):
    official, plan = evidence(); original = catalog()
    if change == "duplicate_url":
        old = copy.deepcopy(next(p for p in original["products"] if p["sku"] == "65NU850BENA")); old["sku"] = "AMBIGUOUS"
        original["products"].append(old)
    elif change == "wrong_plan":
        plan["models"][2]["sku"] = "WRONG"
    elif change == "wrong_sales_code":
        official["32LB650BES"]["sku"] = "OTHER.AKRG"
    elif change == "wrong_body":
        official["32LB650BES"]["model"] = "OTHER"
    elif change == "wrong_final_url":
        official["32LB650BES"]["final_url"] = "https://www.lge.co.kr/tvs/other-stand"
    elif change == "duplicate_incoming":
        plan["models"].append(copy.deepcopy(plan["models"][0]))
    else:
        plan["models"][1]["sku"] = plan["models"][0]["sku"]
    before = copy.deepcopy(original)
    with pytest.raises(ValueError):
        importer.import_uploaded_tvs(original, official, plan, "2026-12-07")
    assert original == before


def test_existing_dimension_disagreement_is_reported_and_not_silently_replaced(importer):
    official, plan = evidence(); original = catalog()
    old = next(p for p in original["products"] if p["sku"] == "65NU850BENA")
    old["product_dims_mm"]["h"] = 999
    result, report = importer.import_uploaded_tvs(original, official, plan, "2026-12-07")
    assert next(p for p in result["products"] if p["sku"] == old["sku"])["product_dims_mm"]["h"] == 999
    assert next(r for r in report if r["incoming_sku"] == "65NU850BES")["dimension_mismatch"]


def test_missing_official_values_stay_unknown_even_when_uploader_claims_dimensions_or_approval(importer):
    official, plan = evidence()
    row = plan["models"][0]
    row["metadata"].update(installation_verified=True,clearance_mm={"back":0},product_dims_mm={"with_stand":{"w":9999,"h":9999,"d":9999}})
    official = {row["incoming_sku"]:official[row["incoming_sku"]]}
    official[row["incoming_sku"]].update(specs={},price_krw=None,model_status=None)
    result, _ = importer.import_uploaded_tvs({"products":[]}, official, {"models":[row]}, "2026-12-07")
    p = Product.model_validate(result["products"][0])
    assert p.product_dims_mm.model_dump() == dict.fromkeys("whd")
    assert p.energy_grade is None and p.price_krw is None and p.sale_status is None
    assert all(v is None for v in p.clearance_mm.model_dump().values()) and p.install_mm == {}


def test_cli_needs_explicit_output_and_preserves_source_and_repeat_results(importer, tmp_path, capsys):
    official, plan = evidence()
    incoming = TVS[0][0]
    source, pages, input_plan, output = [tmp_path / x for x in ("source.json", "official.json", "plan.json", "result.json")]
    source.write_text('{"products":[]}', encoding="utf-8")
    pages.write_text(json.dumps({incoming:official[incoming]}, ensure_ascii=False), encoding="utf-8")
    input_plan.write_text(json.dumps({"models":[plan["models"][0]]}), encoding="utf-8")
    args = ["--catalog", str(source), "--official", str(pages), "--plan", str(input_plan), "--checked-at", "2026-12-07"]
    assert importer.main(args) == 0
    assert not output.exists() and json.loads(capsys.readouterr().out)[0]["sku"] == incoming
    assert importer.main([*args,"--output",str(output)]) == 0
    first = output.read_bytes()
    Product.model_validate(json.loads(first)["products"][0])
    args[1] = str(output)
    assert importer.main([*args,"--output",str(output)]) == 0
    assert output.read_bytes() == first and source.read_text(encoding="utf-8") == '{"products":[]}'
