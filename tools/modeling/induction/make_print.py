"""모델의 유리 위 인쇄 텍스처(투명 PNG)를 그린다. 배치는 build-config.json 의 print.layout 파일 draw(c).

사용: python tools/modeling/induction/make_print.py <FAMILY> [<out.png>]
기본 출력: models/lg/induction/<FAMILY>/source/textures/<FAMILY>_print.png
"""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import ROOT, Family  # noqa: E402
from print_lib import Canvas  # noqa: E402

F = Family(sys.argv[1])
out = Path(sys.argv[2]) if len(sys.argv) > 2 else F.dir / "source" / "textures" / f"{F.id}_print.png"
g = F.spec["parts"]["glass_outer"]
spec = importlib.util.spec_from_file_location("layout", ROOT / F.cfg["print"]["layout"])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
c = Canvas(g["w"], g["d"], F.cfg["print"]["px_per_mm"])
mod.draw(c)
out.parent.mkdir(parents=True, exist_ok=True)
print("print saved", c.save(out))
