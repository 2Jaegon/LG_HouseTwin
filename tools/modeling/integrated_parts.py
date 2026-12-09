"""Four exact catalogue models. Native body and optional cabinet panels remain separate."""
from pathlib import Path
import json,hashlib,math
R=Path(__file__).resolve().parents[2];D=R/'docs/modeling/integrated-panel-20261209'
MODELS=[dict(model=n,category='kimchi-refrigerators'if n.startswith('RSK')else'refrigerators',side='left'if n.endswith('L')else'right',whd_mm=[554,1775,545 if n.startswith('RSK')else 565])for n in ['M272PR34BL','M272PR34BR','RSK221JVPL','RSK221JVPR']]
def write(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
def build(c):
 W,H,DEP=c['whd_mm'];w=W/2;front=-DEP/2;back=DEP/2;s=-1 if c['side']=='left'else 1;kimchi=c['category']=='kimchi-refrigerators';parts=[];nodes={}
 def box(id,lo,hi,mat='white',parent=None,role='appliance',bevel=.8):
  assert all(a<b for a,b in zip(lo,hi)),(id,lo,hi)
  q=dict(id=id,lo=lo,hi=hi,material=mat,parent=parent,role=role,bevel_mm=bevel,dimensions_status='photo_reconstruction_except_nominal_envelope');parts.append(q);return q
 def ring(id,lo,hi,t,mat='seal',parent=None):
  x,y,z=lo;X,Y,Z=hi
  for n,a,b in [('left',[x,y,z],[x+t,Y,Z]),('right',[X-t,y,z],[X,Y,Z]),('top',[x+t,y,Z-t],[X-t,Y,Z]),('bottom',[x+t,y,z],[X-t,Y,z+t])]:box(id+'_'+n,a,b,mat,parent)
 def bin(id,lo,hi,parent=None,mat='clear',lid=False):
  x,y,z=lo;X,Y,Z=hi;t=3
  for n,a,b in [('floor',[x,y,z],[X,Y,z+t]),('front',[x,y,z+t],[X,y+t,Z]),('back',[x,Y-t,z+t],[X,Y,Z]),('left',[x,y+t,z+t],[x+t,Y-t,Z]),('right',[X-t,y+t,z+t],[X,Y-t,Z])]:box(id+'_'+n,a,b,mat,parent,bevel=1.5)
  box(id+'_grip',[x+12,y-3,Z-13],[X-12,y+4,Z-6],'white'if mat=='white'else mat,parent,bevel=2)
  if lid:
   box(id+'_lid',[x-1,y-1,Z],[X+1,Y+1,Z+5],'bronze',parent,bevel=2)
   box(id+'_lid_grip',[x+(X-x)*.3,y+15,Z+5],[x+(X-x)*.7,y+23,Z+13],'bronze',parent,bevel=2)
   for xx in[x-2,X-3]:box(id+'_clip_'+str(xx),[xx,(y+Y)/2-14,Z-7],[xx+5,(y+Y)/2+14,Z+5],'bronze',parent)
 def drawer(id,lo,hi,mat='clear',travel=240):
  nodes[id]=dict(kind='translation',axis=1,sign=-1,anchor_mm=[0,0,0],travel_mm=travel,official_travel_mm=None,software_limit_status='temporary_visualization',requires_door='door_upper'if lo[2]>700 else'door_lower');bin(id,lo,hi,id,mat)
  for xx in[-245,242]:box(id+'_runner_'+str(xx),[xx,front+70,lo[2]+15],[xx+3,back-50,lo[2]+26],'metal',id)
 # Hollow body assembled from actual walls, not a closed box hiding the interior.
 box('case_left',[-w,front+42,0],[-253,back,H]);box('case_right',[253,front+42,0],[w,back,H]);box('case_back',[-253,back-40,0],[253,back,H]);box('case_floor',[-253,front+42,0],[253,back-40,38]);box('case_roof',[-253,front+42,1730],[253,back-40,H]);box('compartment_divider',[-253,front+42,656],[253,back-40,710.5]);
 for z,Z,name in [(38,656,'lower'),(710.5,1730,'upper')]:
  box(name+'_rear_liner',[-251,back-43,z+5],[251,back-40,Z-5],'liner');box(name+'_floor',[-251,front+44,z],[251,back-43,z+4],'liner');box(name+'_ceiling',[-251,front+44,Z-4],[251,back-43,Z],'liner')
  for x in[-253,249]:box(name+'_side_liner_'+str(x),[x,front+43,z+4],[x+4,back-43,Z-4],'liner')
 for z,Z,id in [(39,656,'door_lower'),(710.5,1727.5,'door_upper')]:
  nodes[id]=dict(kind='rotation',axis=2,sign=s,anchor_mm=[s*272,front+12,0],max_deg=115,official_max_deg=None,official_diagram_deg=115,software_limit_status='official_illustrated_pose_used_as_provisional_cap',path_status='photo_reconstructed_unverified',source='Exact B2B installation image;115degree pose is shown, complete hinge law is not supplied')
  box(id+'_skin',[-272,front,z],[272,front+31,Z],'white',id,bevel=3);box(id+'_inner_liner',[-241,front+33,z+15],[241,front+41,Z-15],'liner',id,bevel=4);ring(id+'_gasket',[-246,front+30,z+8],[246,front+36,Z-8],5,'seal',id)
  # Metal linkage appearance is estimated; it is not a manufactured hinge mechanism.
  for zz in[z+10,Z-18]:
   box(id+'_hinge_plate_'+str(zz),[s*262-10,front+1,zz],[s*262+10,front+37,zz+5],'metal',id)
   box(id+'_hinge_arm_'+str(zz),[s*250-9,front+8,zz+5],[s*250+9,front+23,zz+10],'metal',id)
  # Furniture front panels use the drawing's separate furniture datum.
  pz,pZ=(-51,650)if id=='door_lower'else(655,1775)
  box(id+'_example_furniture_panel',[-297,front-18,pz],[297,front,pZ],'panel',id,'furniture_panel_example',1)
  gx=-s*260;box(id+'_example_handle',[gx-4,front-42,(pz+pZ)/2-95],[gx+4,front-35,(pz+pZ)/2+95],'metal',id,'furniture_panel_example',2)
  for zz in[(pz+pZ)/2-88,(pz+pZ)/2+88]:box(id+'_example_handle_standoff_'+str(zz),[gx-3,front-35,zz],[gx+3,front-18,zz+6],'metal',id,'furniture_panel_example')
 box('control_fascia',[-253,front+31,1732],[253,front+43,1771],'white');box('control_display',[-112,front+30,1740],[110,front+31,1761],'dark',bevel=.2)
 for i in range(7):box('control_key_'+str(i),[-97+i*30,front+29.7,1747],[-89+i*30,front+30,1752],'silver',bevel=.2)
 for x in[-230,218]:
  for y in[front+65,back-65]:box('foot_'+str(x)+'_'+str(y),[x,y,0],[x+12,y+12,12],'dark')
 for j in range(20):box('lower_air_grille_'+str(j),[-234+j*24,front+41,9],[-223+j*24,front+42,27],'dark',bevel=.1)
 for z in[746,980,1210,1440,1660]:
  for x in[-160,160]:box('rear_air_vent_'+str(z)+'_'+str(x),[x-13,back-44,z],[x+13,back-43.5,z+5],'dark',bevel=.1)
 if not kimchi:
  for i,z in enumerate([874,1080,1290,1500]):
   box('glass_shelf_'+str(i),[-242,front+135,z],[242,back-47,z+5],'glass');box('glass_shelf_edge_'+str(i),[-242,front+132,z-1],[242,front+138,z+6],'glass_edge')
   for x in[-249,242]:box('shelf_support_'+str(i)+'_'+str(x),[x,front+150,z-6],[x+7,back-55,z],'white')
  drawer('crisper',[-239,front+53,739],[239,back-52,865],travel=220)
  for i,z in enumerate([900,1120,1340,1550]):bin('door_bin_'+str(i),[-224,front+43,z],[224,front+122,z+90],'door_upper')
  for i,(z,Z)in enumerate([(64,242),(251,427),(436,630)]):drawer('freezer_drawer_'+str(i+1),[-239,front+55,z],[239,back-52,Z],travel=240)
 else:
  # Photograph:6 small5.2L and6 large8.4L containers, separate cold-air covers.
  tiers=[(1510,1665,'small',2),(1300,1480,'small',4),(1050,1275,'large',2),(744,1025,'large',2),(438,625,'large',2)];counter=0
  for ti,(z,Z,kind,count)in enumerate(tiers):
   box('container_shelf_'+str(ti),[-245,front+55,z-6],[245,back-48,z],'glass');node='cover_'+str(ti+1);nodes[node]=dict(kind='rotation',axis=0,sign=-1,anchor_mm=[0,front+49,Z+4],max_deg=90,official_max_deg=None,software_limit_status='temporary_visualization',requires_door='door_upper'if ti<4 else'door_lower')
   box(node+'_clear_cover',[-239,front+47,z],[239,front+50,Z],'clear',node);box(node+'_lip',[-235,front+43,z],[235,front+49,z+6],'glass_edge',node)
   levels=count//2;h=(Z-z-18)/levels
   for level in range(levels):
    for col in range(2):
     counter+=1;xx=-229+col*236;zz=z+4+level*h;name='kimchi_container_'+str(counter);nodes[name]=dict(kind='translation',axis=1,sign=-1,anchor_mm=[0,0,0],travel_mm=160,official_travel_mm=None,software_limit_status='temporary_removal_demonstration',requires_door='door_upper'if ti<4 else'door_lower',requires_cover=node);bin(name,[xx,front+65,zz],[xx+222,back-56,zz+h-15],name,'bronze_clear',True)
  assert counter==12
  drawer('lower_storage_drawer',[-239,front+55,63],[239,back-53,420],'white',230)
  for door,z,Z in [('door_upper',1030,1410),('door_lower',180,540)]:
   box(door+'_deodorizer',[-33,front+42,z],[33,front+51,Z],'white',door,bevel=5)
   for j in range(12):box(door+'_filter_vent_'+str(j),[-20,front+51,z+20+j*24],[20,front+51.5,z+24+j*24],'dark',door,bevel=.2)
 return dict(configuration=c,parts=parts,nodes=nodes,nominal_whd_mm=c['whd_mm'],furniture_panels=dict(material='example_customer_supplied_anthracite',width_mm=594,side_panel_variant_width_mm=592,upper_height_mm=1120,lower_height_mm=701,gap_mm=5,example_thickness_mm=18,thickness_status='visual_example_not_manufacturer_panel_limit',max_each_panel_kg=13 if kimchi else 10,bottom_overhang_mm=51,origin='product_floor_center; example panels extend below body floor. Raised cabinet support and vent toe must be separately designed',physical_panel_fit='needs_verification'),actual_physical_path_verified=False)
def main():
 for c in MODELS:
  spec=build(c);m=R/'models/lg'/c['category']/c['model'];write(m/'metadata/integrated-source.json',spec);write(m/'metadata/model-configuration.json',dict(c,canonical_id_is_official_catalogue_model=True,service_SKU_suffix=None,installation_type='fully_integrated',physical_installation='needs_verification'));print('INTEGRATED_PARTS',c['model'],len(spec['parts']),len(spec['nodes']))
if __name__=='__main__':main()
