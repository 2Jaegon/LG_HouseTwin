"""Guide-constrained virtual two-axis display motion, not manufacturer CAD."""
from pathlib import Path
import json,math
PROFILE=json.loads((Path(__file__).resolve().parents[2]/'models/lg/refrigerators/G646GBB341.AKOR/metadata/hinge-motion.json').read_text('utf-8'))
def decorate_hinges(doors):
 for id,d in doors.items():
  d['motion_path']=PROFILE['by_door'][id]
  d['installation_family']='fit_max_2026_g646'
  d['numeric_hinge_geometry_official']=False
 return doors
def offset_mm(profile,degrees):
 t=max(0,min(profile['guide_angle_deg'],float(degrees)))
 inward=profile['panel_thickness_mm']*math.sin(math.radians(min(t,90)))
 if t>90:
  u=(t-90)/(profile['guide_angle_deg']-90);u=u*u*(3-2*u)
  inward+=(profile['inward_end_mm']-profile['panel_thickness_mm'])*u
 a,b=profile['virtual_arc_coeff_mm'];lo,hi=0,math.pi/2
 for _ in range(48):
  mid=(lo+hi)/2
  if a*(1-math.cos(mid))+b*math.sin(mid)<inward:lo=mid
  else:hi=mid
 phi=(lo+hi)/2;forward=a*math.sin(phi)-b*(1-math.cos(phi))
 if t==0:return 0.,0.
 return inward,forward
def blender_door_pose(d,degrees):
 inward,forward=offset_mm(d['motion_path'],degrees);x,y,z=d['pivot_mm']
 return ((x-d['sign']*inward)*.001,(y-forward)*.001,z*.001),math.radians(d['sign']*degrees)
