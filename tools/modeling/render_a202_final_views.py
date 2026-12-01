"""Sequential actual-file renders with bounded desktop CPU/memory use."""
from pathlib import Path
import sys
folder=Path(__file__).parent
for kind in ['closed','open','drawers-open']:
 p=folder/'render_a202_qa.py';sys.argv=['blender','--',kind];exec(compile(p.read_text('utf8'),str(p),'exec'),{'__file__':str(p)})
p=folder/'render_a202_details.py';exec(compile(p.read_text('utf8'),str(p),'exec'),{'__file__':str(p)})
