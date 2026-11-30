"""Run the two saved-source checks sequentially in one Blender process."""
from pathlib import Path
for name in ['verify_p606_blend.py','verify_p606_clearance.py']:
 p=Path(__file__).parent/name;exec(compile(p.read_text('utf8'),str(p),'exec'),{'__file__':str(p)})
