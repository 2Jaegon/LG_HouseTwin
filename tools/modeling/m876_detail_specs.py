"""M876 photo-derived molded profiles, shared by CAD and Blender.
Radii, wall thicknesses and hidden coordinates are estimates, not factory CAD.
"""
from copy import deepcopy
from math import sin, cos, pi

def round_rect(a0,a1,b0,b1,r,steps=5):
 r=min(r,(a1-a0)/2,(b1-b0)/2);out=[]
 for a,b,t in [(a1-r,b1-r,0),(a0+r,b1-r,pi/2),(a0+r,b0+r,pi),(a1-r,b0+r,3*pi/2)]:
  for i in range(steps+1):
   q=t+i*pi/(2*steps);out.append([a+r*cos(q),b+r*sin(q)])
 return out

def refine_parts(original):
 parts=deepcopy(original);by={p['id']:p for p in parts}
 def add(id,lo,hi,mat='liner',parent=None,bevel=.7,**extra):
  p=dict(id=id,lo=lo,hi=hi,material=mat,parent=parent,bevel_mm=bevel,**extra);parts.append(p);by[id]=p;return p
 def face(p,r=5):
  x0,y0,z0=p['lo'];x1,y1,z1=p['hi'];p.update(shape='profile_xz',profile_mm=round_rect(x0,x1,z0,z1,r),bevel_mm=.35)
 # Carrier rear and the outer cover occupy separate depth bands. Preserve the
 # actual retained exterior parts; their matching cuts are in both generators.
 for side,s in [('left',-1),('right',1)]:
  main='door_upper_'+side;outer='door_magic_'+side;lower='door_lower_'+side
  x0,x1=(-441,-18) if s<0 else (18,441)
  for edge in ['left','right','top','bottom']:
   p=by[main+'_white_portal_'+edge]
   p['lo']=[x0,-428,887];p['hi']=[x1,-345,1782]
   if edge=='left':p['hi'][0]=x0+10
   elif edge=='right':p['lo'][0]=x1-10
   elif edge=='top':p['lo'][2]=1772
   else:p['hi'][2]=897
   p=by[outer+'_back_edge_'+edge];p['lo'][1]=-456;p['hi'][1]=-430;p['bevel_mm']=1.2
   p=by[main+'_gasket_'+edge];p['lo'][1]=-344;p['hi'][1]=-340;p['bevel_mm']=1
  if side=='left':
   # White molded returns between the three through-access basket levels.
   for i,(z0,z1) in enumerate([(898,944),(1056,1306),(1422,1601),(1718,1771)]):
    p=add('magic_left_inner_return_'+str(i),[-431,-347,z0],[-28,-341,z1],'liner',main,2);face(p,5)
   add('magic_left_cover_inner_skin',[-438,-456,882],[-20,-451,1830],'liner',outer,1.5)
  # A single stepped liner field instead of coplanar white outlines.
  p=by[lower+'_liner'];p['lo'][0]+=8;p['hi'][0]-=8;p['lo'][1]=-347;p['hi'][1]=-339;face(p,14)
  for x in [x0+7,x1-10]:add(lower+'_liner_return_'+str(x),[x,-339,58],[x+3,-333,782],'liner',lower,1)
 # Thin transparent molded fronts, rounded ends, beads and reinforced corners.
 for p in list(parts):
  id=p['id'];x0,y0,z0=p['lo'];x1,y1,z1=p['hi'];par=p['parent']
  if id.startswith(('basket_','drawer_')):
   if id.endswith(('_front','_back')):face(p,6 if id.startswith('basket_') else 9)
   if id.endswith(('_left','_right')):
    p.update(shape='profile_yz',profile_mm=[[y0,z0+9],[y0+12,z0],[y1-10,z0],[y1,z0+8],[y1,z1-8],[y1-5,z1],[y0+7,z1],[y0,z1-7]],bevel_mm=.5)
   if id.endswith('_rim'):
    p['material']='clear_edge';p['bevel_mm']=1
    if id.startswith('basket_'):
     # Door baskets face +Y; their old -Y rail hid the exposed lip.
     wall=by[id[:-4]+'_back'];p['lo'][1]=wall['hi'][1]-4;p['hi'][1]=wall['hi'][1]+2
   if id.startswith('basket_') and id.endswith('_back'):
    add(id+'_lower_bead',[x0+5,y0-1,z0+4],[x1-5,y1+1,z0+7],'clear_edge',par,.8)
    for j,x in enumerate([x0+8,x1-14]):
     add(id+'_corner_'+str(j),[x,y0-3,z0+7],[x+6,y1+1,z1-5],'clear_edge',par,1.5)
   if id.startswith('drawer_') and id.endswith('_grip'):
    p['material']='liner' if 'freezer' in id else 'metal';p['lo'][1]=y0+2;p['hi'][1]=y1-2;face(p,3)
    add(id+'_recess',[x0+20,y0-.5,z0+2],[x1-20,y0+1,z1-2],'handle',par,1)
   if id.startswith('drawer_') and id.endswith('_front'):
    add(id+'_lower_mold',[x0+8,y0-1,z0+7],[x1-8,y0+2,z0+10],'clear_edge',par,.7)
    for j,x in enumerate([x0+7,x1-10]):add(id+'_side_guide_'+str(j),[x,y0+4,z0+14],[x+3,y0+9,z1-10],'clear_edge',par,.8)
   if id.endswith('_cover'):
    p.update(shape='profile_xy',profile_mm=round_rect(x0,x1,y0,y1,4),bevel_mm=.35)
  if id.startswith('shelf_') and id.endswith('_glass'):
   p.update(shape='profile_xy',profile_mm=round_rect(x0,x1,y0,y1,3),bevel_mm=.35)
  if id.startswith('ice_') and id.endswith('_front'):face(p,6)
 # Shelf brackets and upper left utility tray, visible in the empty gallery09.
 for side,x0,x1 in [('left',-399,-3),('right',3,399)]:
  for i,z in enumerate([1250,1495]):
   for j,x in enumerate([x0+3,x1-10]):
    add(f'shelf_{side}_{i}_mount_{j}',[x,320,z-35],[x+7,361,z+5],'metal',None,1)
 add('utility_tray_floor',[-389,35,1386],[-190,303,1390],'clear_bin',None,.8)
 add('utility_tray_front',[-389,29,1387],[-190,35,1468],'clear_bin',None,.6)
 for x in [-389,-193]:add('utility_tray_side_'+str(x),[x,32,1387],[x+3,303,1468],'clear_bin',None,.7)
 for i in range(7):add('utility_tray_rib_'+str(i),[-379+i*27,32,1381],[-376+i*27,295,1386],'clear_edge',None,.7)
 # Distinguish the mini-cube head and the three craft-ice cup positions.
 for i in range(13):add('mini_cube_head_vent_'+str(i),[-342+i*19,18,742],[-335+i*19,22,759],'vent',None,.3)
 add('mini_cube_chute',[-309,13,714],[-126,26,731],'liner',None,2)
 for i,x in enumerate([83,177,271]):
  p=add('craft_head_cup_'+str(i),[x,9,716],[x+62,31,766],'liner',None,.6)
  p.update(shape='profile_xz',profile_mm=round_rect(x,x+62,716,766,20))
  add('craft_head_joint_'+str(i),[x+25,7,739],[x+37,10,757],'handle',None,1)
 # White collar and individual trays under the craft head, not an identical box.
 for i,(x0,x1) in enumerate([(51,208),(216,379)]):
  add('craft_collection_front_'+str(i),[x0,-183,604],[x1,-178,666],'clear_bin','drawer_freezer_right_3',.7)
 add('uv_filter_inset',[-94,354,1598],[94,358,1673],'metal',None,2)
 for i in range(12):add('uv_filter_vent_'+str(i),[-78+i*13,352,1601],[-73+i*13,354,1608],'vent',None,.2)
 for i,z in enumerate([1188,1458,1698]):
  add('back_metal_fold_'+str(i),[-400,361,z],[400,367,z+3],'metal',None,.6)
 for i,x in enumerate([-288,-147,132,268]):add('upper_back_sensor_'+str(i),[x,356,1335],[x+44,361,1343],'metal',None,.5)
 # Visible upper hinge covers remain inside the nominal envelope.
 for side,x0,x1 in [('left',-438,-366),('right',366,438)]:
  add('top_hinge_cover_'+side,[x0,-337,1838],[x1,-274,1858],'case_detail',None,3)
  add('top_hinge_seam_'+side,[x0+6,-338,1849],[x1-6,-336,1851],'gasket',None,.3)
  for tier,z in [('upper',842),('lower',25)]:
   add('hinge_shoe_'+tier+'_'+side,[x0+9,-438,z],[x1-9,-398,z+10],'metal',None,1)
 for i in range(5):add('control_indicator_'+str(i),[-132+i*27,-360,1804],[-126+i*27,-358,1807],'light',None,.3)
 return parts
