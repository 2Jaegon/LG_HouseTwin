from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_build import build
from rh10_appearance import add_details
build('LD-RH10-600-660-r6',['RH10VTA'],control_profile='rh10_mechanical',render_qa=False,import_criterion_mm=1,details_builder=add_details)
