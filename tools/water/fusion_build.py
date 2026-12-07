"""Separate CAD envelope documents; not manufacturer CAD. Existing documents untouched."""
from pathlib import Path
import json
import adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
def run(context):
 app=adsk.core.Application.get();previous=app.activeDocument;done=[]
 try:
  for sku in ['WD522MC','WU523ACB','WU923ACB']:
   folder=M/sku/'source';folder.mkdir(parents=True,exist_ok=True)
   doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType);doc.name='HouseTwin_Water_'+sku
   d=adsk.fusion.Design.cast(app.activeProduct);d.designType=adsk.fusion.DesignTypes.ParametricDesignType;root=d.rootComponent
   d.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits
   temp=adsk.fusion.TemporaryBRepManager.get();P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create
   def box(name,center,size):
    c=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;c.name=name;b=c.features.baseFeatures.add();b.startEdit()
    ob=adsk.core.OrientedBoundingBox3D.create(P(*[v/10 for v in center]),V(1,0,0),V(0,1,0),*[v/10 for v in size]);body=c.bRepBodies.add(temp.createBox(ob),b);body.name=name;body.attributes.add('HouseTwin','evidence','Envelope verified; placement and detail illustrative');b.finishEdit()
   def cylinder(name,center,r,h):
    c=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;c.name=name;b=c.features.baseFeatures.add();b.startEdit();body=c.bRepBodies.add(temp.createCylinderOrCone(P(center[0]/10,center[1]/10,center[2]/10),r/10,P(center[0]/10,center[1]/10,(center[2]+h)/10),r/10),b);body.name=name;b.finishEdit()
   def capsule(name,width,depth,bottom,height):
    r=width/2;span=depth-width;c=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;c.name=name;b=c.features.baseFeatures.add();b.startEdit()
    ob=adsk.core.OrientedBoundingBox3D.create(P(0,-span/20,(bottom+height/2)/10),V(1,0,0),V(0,1,0),width/10,span/10,height/10);solid=temp.createBox(ob)
    for y in [0,-span]:
     end=temp.createCylinderOrCone(P(0,y/10,bottom/10),r/10,P(0,y/10,(bottom+height)/10),r/10)
     temp.booleanOperation(solid,end,adsk.fusion.BooleanTypes.UnionBooleanType)
    body=c.bRepBodies.add(solid,b);body.name=name;body.attributes.add('HouseTwin','evidence','Official manual silhouette; detail proportions estimated');b.finishEdit()
   if sku=='WD522MC':
    # MFL05897501/00 topics 16-18: recessed dispensing bay, full-width
    # overhang, separate tray, front LCD and lower dispense control.
    # Interior proportions are visual estimates, NOT installation datums.
    box('DeskBody',[0,46,181.5],[132,359,363])
    box('DeskCanopy',[0,-179.5,299.5],[132,92,127])
    box('DripTray',[0,-179.5,8],[132,92,16])
    box('DripTrayInset',[0,-179.5,16],[118,76,1])
    cylinder('DeskNozzle',[0,-190,230],7,6)
    cylinder('DeskNozzleStem',[0,-190,236],6,60)
    box('DeskBlackPanel',[0,-225.6,312.5],[130,.2,99])
    box('DeskDisplay',[0,-225.6,320],[52,.2,34])
    box('DeskControlSeam',[0,-225.6,262],[128,.2,.5])
    for i in range(5):box('DeskControlIcon_'+str(i),[-42+i*21,-225.6,279],[4,.2,4])
    box('DeskDispenseIcon',[0,-225.6,250],[7,.2,7])
    for i in range(27):box('DeskFlute_'+str(i),[-62+i*4.75,-134.1,122],[1.3,1.2,224])
   else:
    box('LowerBody',[0,100,-480],[170,410,420]);cylinder('FixedBase',[0,0,0],24,4);cylinder('FixedColumn',[0,0,4],22,226);capsule('HeadArm',48,188,230,34);cylinder('HeadNozzle',[0,-140,224],7,6)
    if sku=='WU923ACB':
     capsule('WashArm',30,160,181,18);cylinder('WashNozzle',[0,-130,175],6,6);cylinder('WashCollar',[0,0,181],23,18)
   root.attributes.add('HouseTwin','sku',sku);root.attributes.add('HouseTwin','status','PREVIEW_UNVERIFIED')
   ex=d.exportManager
   assert ex.execute(ex.createFusionArchiveExportOptions(str(folder/(sku+'.f3d'))))
   assert ex.execute(ex.createSTEPExportOptions(str(folder/(sku+'.step'))))
   obj=ex.createOBJExportOptions(root,str(folder/(sku+'-mm.obj')));obj.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;obj.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(obj)
   doc.close(False);done.append(sku)
  (M/'shared/fusion-build.json').write_text(json.dumps(dict(completed=done,source='Fusion API native solids',unit='cm API / mm OBJ',existing_documents_modified=False)), 'utf8')
 finally:
  if previous:previous.activate()
 print(json.dumps(done))
