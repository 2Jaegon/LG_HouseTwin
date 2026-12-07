from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_build import build
from expansion_batch05 import GROUPS
for group,sku,profile in [('LW-F24-Traditional-830-r6','F24WDLPR','traditional_dial'),('LW-F21-Traditional-770-r6','F21VDSKR','traditional_dial'),('LW-F19-WhiteDoor-770-r6','F19WDWPR','traditional_white_door')]:
 if '--' in sys.argv and sku not in sys.argv[sys.argv.index('--')+1:]:continue
 build(group,[sku],control_profile=profile,render_qa=False,import_criterion_mm=1)
