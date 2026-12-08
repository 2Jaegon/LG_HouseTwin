from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_build import build
build('LW-FG19-21-770-r6',['FG21VNR'],control_profile='plain_dial',render_qa=False)
