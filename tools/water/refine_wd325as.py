"""Official silhouette refinement; appearance acceptance remains incomplete."""
import json,math
from pathlib import Path
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WD325AS';p=F/'source/cad-recipe.json';r=json.loads(p.read_text('utf8'));parts=[]
def part(name,size,center,role='sku_finish',assembly='FixedAssembly',kind='box',tilt=0,radius=1):
 parts.append(dict(name=name,size_xyz_mm=size,center_xyz_mm=center,material_role=role,assembly=assembly,kind=kind,tilt_x_deg=tilt,edge_radius_preview_mm=radius,detail_verified=False))
part('RoundedBody',[170,410,389],[0,70,214.5],kind='capsule')
part('BottomRim',[170,410,20],[0,70,10],kind='capsule')
part('TopPanel',[170,410,10],[0,70,414],'dark_polymer',kind='capsule')
part('OutletCollar',[166,170,46],[0,-48,364],kind='capsule')
part('SlenderOutlet',[62,72,164],[0,-219,332],assembly='DesktopOutletPivot',kind='capsule')
part('OutletBlackRim',[62,72,14],[0,-219,421],'dark_polymer',assembly='DesktopOutletPivot',kind='capsule')
part('WaterNozzle',[9,9,8],[0,-226,246],'nozzle_metal',assembly='DesktopOutletPivot',kind='capsule')
angle=15;depth=145;thick=7;centerz=460-(depth*math.sin(math.radians(angle))+thick*math.cos(math.radians(angle)))/2
part('TiltedControls',[62,depth,thick],[0,-180,centerz],'dark_polymer',assembly='DesktopOutletPivot',tilt=angle)
part('DripTray',[170,170,20],[0,-190,10],kind='capsule')
for i in range(12):part('TrayGroove'+str(i),[130,2,1],[0,-251+i*8,20.5],'dark_polymer',radius=.2)
r.update(parts=parts,source='WD325AS official spec drawing plus PDP gallery displayed on exact SKU page; detail proportions estimated',native_cad_generated=False)
p.write_text(json.dumps(r,ensure_ascii=False,indent=2),'utf8')
p=F/'metadata/contract.json';m=json.loads(p.read_text('utf8'));m['geometry_envelope_whd_mm']=[170,460,550]
url='https://static.lge.co.kr/kr/images/spec/wd325as.akor_2p.jpg'
m['dimension_datum_review']=dict(status='separate_official_datums_verified',sku='WD325AS',source_url=url,page='spec image front/side',unit='mm',body_whd=[170,419,410],outlet_included_whd=[170,460,550],outlet_clearance=242,note='419 body height and 460 overall height are different reference points')
m['visual_evidence']=dict(sources=[url,'https://www.lge.co.kr/product/water-purifiers/wd325as','https://static.lge.co.kr/kr/images/water-purifiers/md09018829/gallery/wd305as.akor_f2.jpg'],observed_features=['rounded horizontal capsule body','narrow vertical outlet','inclined black controls','separate drip tray grooves'],limitations=['gallery asset filename WD305AS, displayed on WD325AS PDP; component identity not independently proven','exact collar/outlet dimensions and control markings unavailable','rear connections and mounting details unverified'],appearance_score=None,appearance_over_90=False)
p.write_text(json.dumps(m,ensure_ascii=False,indent=2),'utf8')
print('WD325AS: separate official body/overall datums; refined capsule body and dispenser')
