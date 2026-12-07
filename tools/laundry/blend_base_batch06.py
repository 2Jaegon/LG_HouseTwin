from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_build import build
from f17_appearance import add_details
build('LW-F17-650-780-r6',['F17NTPR'],control_profile='f17_right_led',render_qa=False,import_criterion_mm=1,details_builder=add_details)
