import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_build import build
build('LW-FG24EN',['FG24EN'])
build('LD-RG20GN-820',['RG20GN'])
