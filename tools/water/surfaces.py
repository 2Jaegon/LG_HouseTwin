"""Placement surfaces are measured scene input, never an 850mm installation rule."""
import math
from rules import finite
def valid_surface(s):
 return isinstance(s,dict) and isinstance(s.get('id'),str) and bool(s['id']) and s.get('kind') in ['countertop','floor'] and finite(s.get('top_y_mm')) and isinstance(s.get('bounds_xz_mm'),list) and len(s['bounds_xz_mm'])==4 and all(finite(v) for v in s['bounds_xz_mm']) and s['bounds_xz_mm'][0]<s['bounds_xz_mm'][2] and s['bounds_xz_mm'][1]<s['bounds_xz_mm'][3] and s.get('evidence') in ['measured','site_verified','scan','unknown']
def support_result(m,placement,state,site):
 s=site.get('selected_surface')
 if not valid_surface(s):return None
 required='floor' if m['placement']=='floor_standing' else 'countertop'
 if s['kind']!=required or s['evidence'] not in ['measured','site_verified']:return None
 w,h,d=m.get('geometry_envelope_whd_mm',m['dimensions']['value']);a=math.pi/2-placement['yaw_rad'];ex=(abs(math.cos(a))*w+abs(math.sin(a))*d)/2;ez=(abs(math.sin(a))*w+abs(math.cos(a))*d)/2;x,z=[v*1000 for v in placement['center_xz']];lo_x,lo_z,hi_x,hi_z=s['bounds_xz_mm']
 return abs(state['elevation_mm']-s['top_y_mm'])<.1 and x-ex>=lo_x and x+ex<=hi_x and z-ez>=lo_z and z+ez<=hi_z
