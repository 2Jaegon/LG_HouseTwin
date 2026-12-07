"""Dedicated one-body import with two door nodes; no stacked standalone assembly."""
from pathlib import Path
import sys,json,math,bpy
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_build import mat,parent,empty,bounds
from appearance_parts import add_details,material,rounded_rect,arc,label,line,lathe,mesh
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry'
def build(gid,sku):
 c=json.loads((M/sku/'metadata/contract.json').read_text(encoding='utf-8'));folder=M/'groups'/gid;report=json.loads((folder/'qa/fusion.json').read_text(encoding='utf-8'));bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.render.fps=30;scene.frame_end=31
 mats={k:mat(k,*v) for k,v in {'finish':((.925,.91,.86),.40,.03),'upper_finish':((.925,.91,.86),.40,.03),'charcoal':((.06,.07,.075),.62,.02),'black':((.025,.028,.03),.25,.1),'rubber':((.26,.27,.27),.64,0),'steel':((.63,.66,.68),.25,.8),'grey':((.25,.27,.28),.43,.2),'glass':((.15,.19,.21),.12,.05),'glass_clear':((.64,.69,.71),.18,.02),'recess':((.6,.6,.57),.42,0),'filter':((.73,.75,.73),.45,0)}.items()}
 for key in ['glass','glass_clear']:
  n=mats[key].node_tree.nodes['Principled BSDF'];n.inputs['Transmission Weight'].default_value=.8;n.inputs['IOR'].default_value=1.08
 body=empty('Body',(0,0,0));doors={d['key']:empty(d['node'],(d['pivot_m'][0],-d['pivot_m'][2],d['pivot_m'][1])) for d in c['motion']['preview']['doors']};nodes={d.name:d for d in doors.values()};parts={p['name']:p for p in report['new_parts']}
 bpy.ops.wm.obj_import(filepath=str(folder/'source'/(gid+'-mm.obj')),forward_axis='Y',up_axis='Z',use_split_groups=True,use_split_objects=True)
 imported=[o for o in scene.objects if o.type=='MESH']
 for o in imported:
  p=parts[o.name];o.scale*=.001;bpy.context.view_layer.objects.active=o;o.select_set(True);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.select_set(False);o.data.materials.clear();o.data.materials.append(mats[p['material']]);o['native_fusion_part']=o.name;parent(o,nodes.get(p['parent'],body))
  if o.name not in ['UpperFrontPanel','LowerFrontPanel','CentralControlPanel']:
   mod=o.modifiers.new('Cosmetic edge radius estimate','BEVEL');mod.width=.001;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 assert max(abs(a-b) for a,b in zip(bounds(imported)['size'],[.700,.830,1.890]))<.001
 # Coarse native assemblies are kept in F3D/STEP; refined cosmetic replacements
 # preserve named correspondence, not unverified mechanical dimensions.
 for o in list(bpy.data.objects):
  if o.type=='MESH' and o.name.startswith(('Washer_','Dryer_')) and 'HingeKnuckle' not in o.name:bpy.data.objects.remove(o,do_unlink=True)
 remove=('Drawer','Control','Touch','Power','Start','Pause','Dial','LED_','OptionLegend','Brand','SidePressedGrip','LowerServiceHatch','ServiceHatch')
 for kind,key,center,scale in [('Washer','washer',.520,.303/.303),('Dryer','dryer',1.478,.303/.300)]:
  before=set(bpy.data.objects);local=dict(mats);local['finish']=mats['finish' if key=='washer' else 'upper_finish'];add_details(body,doors[key],830,key=='washer',local);created=[o for o in bpy.data.objects if o not in before];T=Matrix.Translation((0,0,center))@Matrix.Diagonal((scale,1,scale,1))@Matrix.Translation((0,0,-.550))
  for o in created:
   if o.name.startswith(remove):bpy.data.objects.remove(o,do_unlink=True);continue
   o.matrix_world=T@o.matrix_world;o.name=kind+'_'+o.name
  # The W door is a nearly flat black disc with a fine rolled perimeter.
  old=bpy.data.objects[kind+'_DoorOuterRim'];black=old.data.materials[0];bpy.data.objects.remove(old,do_unlink=True)
  rim=lathe(kind+'_DoorOuterRim',[(.303,-.385),(.303,-.407),(.301,-.415),(.237,-.415),(.223,-.402),(.223,-.380)],black,doors[key],center)
  for face in rim.data.polygons:
   if 256<=face.index<384:face.use_smooth=False
  black.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=0
  local['steel_photo'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.34
  if key=='washer':
   for o in list(bpy.data.objects):
    if o.name.startswith('Washer_') and any(k in o.name for k in ['StampedRearDish','PerforatedRearSector','PressedSectorLip','RearPressedHub']):bpy.data.objects.remove(o,do_unlink=True)
   from tower_appearance_r6 import washer_rear
   washer_rear(body,center,local['steel_photo'],local['perforated_photo'])
  inner=[m for m in bpy.data.materials if m.name.startswith('Inner door graphite moulding')][-1];rgb=(.70,.71,.72) if key=='washer' else (.14,.16,.18);n=inner.node_tree.nodes['Principled BSDF'];from blender_build import linear;n.inputs['Base Color'].default_value=(*[linear(v) for v in rgb],1)
 # Exact profile gets a central control surface, rather than two single-unit tops.
 ink=material('Tower soft printed control ink',(.62,.64,.65),.6,0);brand=material('Tower brand ink',(.30,.32,.33),.6,0);f=-.365;panel_y=-.3675
 arc('TowerBrandCircle',.007,f-.002,1.852,0,360,brand,body,.0005,x=-.311);line('TowerBrandL',[(-.311,f-.0022,1.857),(-.311,f-.0022,1.848),(-.306,f-.0022,1.848)],.00045,brand,body);label('TowerBrand','LG',.010,(-.292,f-.002,1.852),brand,body);label('TowerThinQ','ThinQ',.005,(.305,f-.002,1.853),brand,body)
 arc('TowerCentralControlCircle',.046,panel_y,1.020,0,360,ink,body,.00035);line('TowerRowDivider',[(-.348,panel_y,1.020),(.348,panel_y,1.020)],.00022,ink,body)
 for key,zz,main,options in [('dryer',1.044,'건조',['표준','인공지능건조','이불','침구털기','소량급속','다운로드']),('washer',.996,'세탁',['표준','인공지능세탁','이불','알뜰삶음','소량급속','다운로드'])]:
  for i in range(3):line('TowerSegmentDisplay_'+key,[( -.018+i*.018,panel_y-.0002,zz),(-.010+i*.018,panel_y-.0002,zz)],.0007,ink,body)
  arc('TowerPower_'+key,.0055,panel_y-.0002,zz,-45,225,ink,body,.0004,x=-.246);line('TowerPowerStem_'+key,[(-.246,panel_y-.0002,zz+.008),(-.246,panel_y-.0002,zz+.002)],.00045,ink,body);label('TowerMode_'+key,main,.005,(-.246,panel_y-.0002,zz-.016),ink,body)
  for i,s in enumerate(options):
   x=-.184+(i%3)*.044;zrow=zz+.012-(i//3)*.025;from tower_appearance_r6 import course_icon
   course_icon('TowerCourseGlyph_'+key+'_'+str(i),i,x,panel_y-.0002,zrow,ink,body);label('TowerCourse_'+key,s,.0036,(x,panel_y-.0002,zrow-.009),ink,body)
  words=['건조정도','건조시간','시간건조','스팀','콘덴서케어'] if key=='dryer' else ['세탁','헹굼','탈수','물온도','통살균']
  for i,s in enumerate(words):
   x=.052+i*.039;label('TowerOption_'+key,s,.0038,(x,panel_y-.0002,zz-.010),ink,body)
   for j in range(3):rounded_rect('TowerControlIndicator_'+key,x,panel_y-.0002,zz+.003+j*.006,.0014,.0014,.0003,ink,body)
  line('TowerStart_'+key,[(.245,panel_y-.0002,zz-.005),(.252,panel_y-.0002,zz),(.245,panel_y-.0002,zz+.005),(.245,panel_y-.0002,zz-.005)],.0005,ink,body);line('TowerPause_'+key,[(.256,panel_y-.0002,zz-.005),(.256,panel_y-.0002,zz+.005)],.0005,ink,body)
 for zz in [1.057,.983]:
  for i in range(5):arc('TowerCircleStatus',.0014,panel_y-.0003,zz,0,350,ink,body,.0002,x=-.026+i*.013)
 rounded_rect('TowerDrawerSeam',-.215,f-.0012,.8875,.170,.085,.005,mats['black'],body,True);rounded_rect('TowerDrawerGrip',-.2145,f+.014,.880,.139,.030,.004,mats['recess'],body);line('TowerDrawerGripLip',[(-.284,f-.002,.895),(-.145,f-.002,.895)],.001,mats['finish'],body)
 rounded_rect('TowerServiceCover',-.220,f-.0008,.0925,.140,.115,.007,mats['finish'],body);rounded_rect('TowerServiceTab',-.220,f-.0018,.150,.024,.008,.002,mats['recess'],body);rounded_rect('TowerServiceSeam',-.220,f-.001,.0925,.140,.115,.007,mats['black'],body,True)
 # Side presses match the two sections of one continuous dedicated frame.
 side_ink=material('Tower side press contour',(.40,.42,.43),.5,0)
 for side in [-1,1]:
  for center in [.520,1.478]:
   for yy in [-.210,.020,.250]:
    pts=[]
    for dy,dz,start in [(.075-.022,.410-.022,0),(-.075+.022,.410-.022,90),(-.075+.035,-.410+.035,180),(.075-.035,-.410+.035,270)]:
     radius=.022 if start in [0,90] else .035
     for i in range(17):a=math.radians(start+i*90/16);pts.append((side*.35004,yy+dy+radius*math.cos(a),center+dz+radius*math.sin(a)))
    line('TowerSidePress',pts+[pts[0]],.00035,side_ink,body)
 for m in bpy.data.materials:
  if m.name.startswith('Clear viewing glass approximation'):
   n=m.node_tree.nodes['Principled BSDF'];n.inputs['IOR'].default_value=1.025;n.inputs['Roughness'].default_value=.035;m.use_backface_culling=True
 for d in c['motion']['preview']['doors']:
  door=doors[d['key']]
  for frame,angle in [(1,0),(31,d['angle_deg'])]:door.rotation_euler.z=-math.radians(angle);door.keyframe_insert(data_path='rotation_euler',frame=frame)
  action=door.animation_data.action;action.name=d['key'].capitalize()+'DoorOpen';track=door.animation_data.nla_tracks.new();track.name=action.name;track.strips.new(action.name,1,action);track.mute=True;door.animation_data.action=None;door.rotation_euler.z=0
 scene.frame_set(1);scene['dedicated_one_body']=True;scene['standalone_pair_assembly']=False;scene['physical_motion_verified']=False;bpy.ops.file.pack_all();bpy.ops.wm.save_as_mainfile(filepath=str(folder/'source'/(gid+'.blend')));print('ONE_BODY_TWO_DOOR_BLEND_BUILT',gid,len([o for o in scene.objects if o.type=='MESH']))
if __name__=='__main__':build('LT-W-Classic-830-r6','W2421EEAMR')
