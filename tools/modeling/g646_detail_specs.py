"""Exact-SKU photo reconstruction detail pass. Units mm; depths/radii estimated.
Profiles are shared by editable Blender meshes and Fusion solid extrusions.
"""
from copy import deepcopy
from math import sin,cos,pi

def round_rect(x0,x1,z0,z1,r,steps=6):
 r=min(r,(x1-x0)/2,(z1-z0)/2)
 points=[]
 for cx,cz,a0 in [(x1-r,z1-r,0),(x0+r,z1-r,pi/2),(x0+r,z0+r,pi),(x1-r,z0+r,3*pi/2)]:
  for i in range(steps+1):
   a=a0+i*pi/(2*steps);points.append([cx+r*cos(a),cz+r*sin(a)])
 return points

def refine_parts(original):
 parts=deepcopy(original);by={p['id']:p for p in parts}
 def add(id,lo,hi,material='liner',parent=None,bevel=.7,**extra):
  p=dict(id=id,lo=lo,hi=hi,material=material,parent=parent,bevel_mm=bevel,**extra);parts.append(p);by[id]=p;return p
 def front(p,r=6):
  x0,y0,z0=p['lo'];x1,y1,z1=p['hi'];p.update(shape='profile_xz',profile_mm=round_rect(x0,x1,z0,z1,r),bevel_mm=.35)
 # Door bins face toward +Y in the closed CAD pose, away from the liner.
 # Their exposed front is the opposite side to a cabinet pullout drawer.
 for p in parts:
  if not p['id'].startswith('basket_'):continue
  if p['id'].endswith('_front'):p['lo'][1]=-173;p['hi'][1]=-170
  if p['id'].endswith('_back'):p['lo'][1]=-273;p['hi'][1]=-270
  if p['id'].endswith('_rim'):p['lo'][1]=-174;p['hi'][1]=-168
 for p in list(parts):
  id=p['id'];x0,y0,z0=p['lo'];x1,y1,z1=p['hi']
  if id.startswith('basket_'):
   if id.endswith('_front'):
    front(p,4)
    add(id+'_lower_bead',[x0+3,y0-1,z0+3],[x1-3,y0+3,z0+6],'clear_edge',p['parent'],1)
    for side,xa,xb in [('left',x0,x0+1.2),('right',x1-1.2,x1)]:
     add(id+'_edge_'+side,[xa,y0-.4,z0+4],[xb,y1+.4,z1-1],'clear_edge',p['parent'],.4)
     add(id+'_side_lip_'+side,[xa,-273,z1-2],[xb,-170,z1+1],'clear_edge',p['parent'],.5)
   if id.endswith('_rim'):
    p['material']='clear_edge';p['bevel_mm']=1.2
   if id.endswith('_left') or id.endswith('_right'):
    p.update(shape='profile_yz',profile_mm=[[y0,z0],[y1-10,z0],[y1,z0+8],[y1,z1-5],[y1-4,z1],[y0,z1]],bevel_mm=.5)
   if id.endswith('_back'):
    add(id+'_mount_l',[x0+10,y1-2,z0+8],[x0+21,y1+3,z0+33],'liner',p['parent'],2)
    add(id+'_mount_r',[x1-21,y1-2,z0+8],[x1-10,y1+3,z0+33],'liner',p['parent'],2)
  if id.startswith('drawer_'):
   if id.endswith('_front'):
    if 'freezer' in id:
     # Open upper bins expose the ice tray; tall bottom drawers retain deep fronts.
     tier=int(id.split('_')[-2]);height={1:235,2:150,3:100}[tier]
     p['hi'][2]=min(z1,z0+height)
    front(p,7 if 'upper' in id else 10)
   if id.endswith('_left') or id.endswith('_right'):
    p.update(shape='profile_yz',profile_mm=[[y0,z0+12],[y0+16,z0],[y1-6,z0],[y1,z0+5],[y1,z1],[y0+22,z1],[y0,z1-22]],bevel_mm=.6)
   if id.endswith('_rim'):
    p['material']='clear_edge';p['bevel_mm']=1.1
   if id.endswith('_handle'):
    # Recessed insert with an outer clear lip, rather than a thick silver handle.
    p['material']='handle';p['lo'][2]+=5;p['hi'][2]-=1
    front(p,2)
  if 'drawer_upper' in id and id.endswith('fresh_ledge'):p['material']='liner'
  if id.startswith('shelf_') and id.endswith('_glass'):
   p.update(shape='profile_xy',profile_mm=round_rect(x0,x1,y0,y1,3),bevel_mm=.35)
  if id.endswith('_gasket_left') or id.endswith('_gasket_right'):
   # Outer bulb plus a narrow inner sealing bead on all four independent doors.
   add(id+'_inner_bead',[x0+2,y0+6,z0+5],[x1-2,y1+2,z1-5],'gasket',p['parent'],1)
 # Front/rear folding shelf plates with a real separation and a molded center tab.
 shelf=by['shelf_0_glass'];shelf['lo'][1]=52
 shelf['profile_mm']=round_rect(shelf['lo'][0],shelf['hi'][0],52,shelf['hi'][1],3)
 add('shelf_fold_front_glass',[-400,-157,1410],[400,49,1416],'glass',None,.35,shape='profile_xy',profile_mm=round_rect(-400,400,-157,49,3))
 add('folding_shelf_join_rail',[-398,48,1407],[398,54,1417],'metal',None,.7)
 tab=add('folding_shelf_center_tab',[-13,-169,1389],[13,-155,1414],'liner',None,1.2);front(tab,4)
 # Three useful glass levels: two shelf levels and the cover above produce drawers.
 for side in ['left','right']:
  p=by['drawer_upper_'+side+'_produce_ledge'];p['material']='glass';p['bevel_mm']=.6
 # Front rims and pull inserts follow the lowered open-bin front profile.
 for side in ['left','right']:
  for tier in [1,2,3]:
   id=f'drawer_freezer_{side}_{tier}';top=by[id+'_front']['hi'][2]
   rim=by[id+'_rim'];rim['lo'][2]=top-4;rim['hi'][2]=top+1
   handle=by[id+'_handle'];handle['lo'][2]=top-19;handle['hi'][2]=top-9;front(handle,2)
 # Visible lip and side reinforcement details on each freezer front.
 for side in ['left','right']:
  for tier in [1,2,3]:
   id=f'drawer_freezer_{side}_{tier}';p=by[id+'_front'];x0,y0,z0=p['lo'];x1,y1,z1=p['hi']
   add(id+'_front_top_bead',[x0+5,y0-2,z1-4],[x1-5,y1+3,z1+1],'clear_edge',id,1)
   for j,z in enumerate([z0+12,z1-12]):add(id+f'_front_rib_{j}',[x0+8,y0+2,z],[x1-8,y0+5,z+3],'clear_edge',id,.7)
 # Replace the single long ice cell approximation with two rows of six cells.
 parts=[p for p in parts if not p['id'].startswith('ice_tray_division_')]
 for i in range(5):add(f'ice_tray_division_{i}',[-375+i*26,-235,668],[-373+i*26,-145,696],'liner','drawer_freezer_left_3',1)
 add('ice_tray_center_divider',[-380,-191,668],[-241,-188,697],'liner','drawer_freezer_left_3',1)
 for side,xa,xb in [('left',-445,-375),('right',375,445)]:
  p=add('upper_hinge_cover_'+side,[xa,-289,1830],[xb,-234,1856],'dark_case',None,3);front(p,5)
  add('upper_hinge_cover_'+side+'_seam',[xa+6,-290,1848],[xb-6,-288,1850],'gasket',None,.4)
 # Concealed grips move with their own full doors.
 for name,x0,x1 in [('left',-425,-30),('right',30,425)]:
  for level,z0,z1 in [('upper',864,877),('lower',792,806)]:
   id=f'door_{level}_{name}';p=add(id+'_grip_recess',[x0,-344,z0],[x1,-326,z1],'handle',id,1.8);front(p,3)
 # Small layered corner return strips communicate molded liner depth.
 for x in [-405,398]:
  add('upper_front_liner_return_'+str(x),[x,-283,898],[x+7,-273,1784],'liner',None,2)
 return parts
