"""가전 모델 문 열림 지원 표 (tools/catalog/door_support.py). 표가 실제 웹 연결(RIG_MAKERS·rig JSON)과 어긋나지 않게."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("door_support", ROOT / "tools/catalog/door_support.py")
ds = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ds)


def test_분류_다섯_가지():
    # 문 없는 제품군은 해당 없음
    assert ds.classify("air_purifier", rig=True, maker=True, anims=0, door_nodes=["door"]) == "해당 없음"
    # rig JSON과 웹 컨트롤러가 둘 다 있어야 웹 개폐 확인
    assert ds.classify("refrigerator", rig=True, maker=True, anims=0, door_nodes=["door_main"]) == "웹 개폐 확인"
    # GLB 안에 열림 애니메이션 클립이 있으면 다시 잇기만 하면 된다
    assert ds.classify("oven", rig=False, maker=False, anims=2, door_nodes=["Door"]) == "애니메이션 재연결"
    # 문 노드는 따로 있는데 경첩 원점·각도가 없다
    assert ds.classify("washer", rig=False, maker=False, anims=0, door_nodes=["Door_glass"]) == "GLB 재내보내기 필요"
    # 문이 몸통과 한 덩어리
    assert ds.classify("washer", rig=False, maker=False, anims=0, door_nodes=[]) == "자료 부족"
    # rig JSON만 있고 웹 컨트롤러가 없으면 아직 연결 안 된 것
    assert ds.classify("refrigerator", rig=True, maker=False, anims=0, door_nodes=["door_main"]) == "GLB 재내보내기 필요"


def test_문_노드_찾기는_손잡이·씰·장식은_빼고_문짝만():
    names = ["Body", "DoorPanel", "DoorSeal", "handle_bar", "Door_glass", "door_side_molding_-184", "RightUpperHinge", "Tub"]
    assert ds.door_nodes(names) == ["DoorPanel", "Door_glass"]


def test_웹_컨트롤러_목록은_handoff_js에서_읽는다():
    makers = ds.rig_makers((ROOT / "apps/web/js/rigs/handoff.js").read_text(encoding="utf-8"))
    assert {"G646GBB021", "A202S", "DUE6BGE", "DUE6BGL2E", "T876MEE1H1"} <= makers
    assert len(makers) >= 48  # 냉장고 25 · 냉동고 2(A202S·A202W) · 식기세척기 21 (+ 뒤에 붙는 모델)


def test_전체_표_웹_개폐_확인은_rig와_컨트롤러가_둘_다_있는_모델():
    rows = ds.build_rows()
    web = {r["sku"] for r in rows if r["status"] == "웹 개폐 확인"}
    makers = ds.rig_makers((ROOT / "apps/web/js/rigs/handoff.js").read_text(encoding="utf-8"))
    assert web == {r["sku"] for r in rows if r["rig"]} & makers
    assert len(web) >= 48
    assert {r["status"] for r in rows} <= set(ds.STATUSES)
    assert all(r["needs"] for r in rows if r["status"] not in ("웹 개폐 확인", "해당 없음"))

