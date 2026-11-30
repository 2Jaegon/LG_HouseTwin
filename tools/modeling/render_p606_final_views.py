"""Sequential final-file renders to keep desktop memory use bounded."""
from pathlib import Path
import sys
folder=Path(__file__).parent
for pose in ['closed','doors-open','drawers-open','open']:
 p=folder/'render_p606_qa.py';sys.argv=['blender','--',pose];exec(compile(p.read_text('utf8'),str(p),'exec'),{'__file__':str(p)})
p=folder/'render_p606_drawer_detail.py';exec(compile(p.read_text('utf8'),str(p),'exec'),{'__file__':str(p)})
