"""Own W judgments; reuse invariant audit writer, never copy a parent's scores.

Identifier-only binding plus an explicit AST replacement of all32 judgments.
The shared writer independently opens W reports/assets and its frozen checklist.
"""
from pathlib import Path
import ast,json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B053W14.AKOR'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
lineage=json.loads((m/'metadata/lineage.json').read_text('utf8'));assert lineage['variant_derivation_authorized_by_evidence']
for row in lineage['geometry_parent_assets']:assert sha(r/row['path'])==row['sha256']
judgments={
'closed.1.1':(1,'W exact spec/dimension08/type1 manual vs own actual GLB443x501x450.165mm; core395/rear10 retained from newer D/E. Errors below1mm.'),
'closed.1.2':(1,'W02/03/04 vs own closed views: continuous compact full-height square panel and narrow header/perimeter.'),
'closed.1.3':(1,'W03/04: localized top-right pocket/cut/lips inherited from verified common geometry; no generic full-width black handle.'),
'closed.1.4':(1,'W03/04/05 vs own side: case/top/rear return and four dark feet; hidden back-cover proxy remains declared.'),
'closed.2.1':(1,'W06/07: one right-hinged full door, no false split or external sliding drawer.'),
'closed.2.2':(1,'W03/04 and actual geometry: real recessed pocket floor/front lip and side walls beneath upper hinge.'),
'closed.2.3':(1,'W03/04/05: white top-right hinge cover and top/bottom returns are separate retained original parts.'),
'closed.2.4':(1,'W02/03/06: perimeter seam, grey gasket and front-panel edge remain separated on own exports.'),
'closed.3.1':(.5,'Own editable LG lettering exists as geometry; exact emblem contours and very small printing remain simplified.'),
'closed.3.2':(.5,'W03/04: grip/hinge placement and visible features present; exact molded cover/radius profiles are photo estimates.'),
'closed.3.3':(1,'Own W closed/open/detail files: panel edge, seal, lower trim and feet keep distinct structures.'),
'closed.3.4':(1,'Own CAD/BLEND/GLB:99 shared solids and retained12 original components; all three parent source hashes preserved.'),
'closed.4.1':(.5,'W02/03 vs own white renders: nonmetallic enamel color/coat response applied; precise white balance/gloss/roughness are photo estimated.'),
'closed.4.2':(1,'W03/04: white case/trim and smoother white front use separate roughness/coat values, not S metallic/dark-grey exterior.'),
'closed.4.3':(1,'W06 and own open/detail: dark feet/grip/grey seal versus white enclosure/liner with separate material slots.'),
'closed.4.4':(1,'Own actual W closed GLB imported into fresh scene for front/side/threequarter; reflections/lighting not baked into asset.'),
'open.1.1':(1,'W spec Plastic and06/07: one middle plastic shelf/drip pan; lower storage is open space, no invented sliding drawer.'),
'open.1.2':(1,'W06/shared manual9-13 vs own cooling detail: open upper cooling/ice area and shallow manual ice tray, no freezer flap.'),
'open.1.3':(1,'W06/manual12: right white thermostat housing and round dark dial, ticks and temperature/defrost marks retained.'),
'open.1.4':(1,'Own W open files/rays: hollow stepped white liner, lower ribs/floor and separate shelf supports.'),
'open.2.1':(.5,'W06/07 vs own basket detail: upper pocket/egg insert present; integrated smooth three-dimensional mouth and curvature remain simplified.'),
'open.2.2':(1,'W06/07 vs own actual basket: lower bottle floor, raised front and side walls follow main door as separate solids.'),
'open.2.3':(1,'W06 vs own open views: white inner-door surround and hollow perimeter seal; shelf remains fixed.'),
'open.2.4':(.5,'Own W detailed renders: shelf/drip-pan/ice walls and raised rims present; fine molded shelf/rack contours remain simplified.'),
'open.3.1':(1,'W06 broad projected door face compared with own150-degree reconstruction;160 software stop is temporary. Actual W r160 clamping/direction passed.'),
'open.3.2':(1,'Actual W GLB parents checked: liner/upper pocket/egg insert/bottle basket move with door; fixed shelf/cooling/dial do not.'),
'open.3.3':(1,'Actual W clip/controller:0/80/150/160 and quarter-time samples; repeated open/close/reset and14 selected clearance angles passed.'),
'open.3.4':(1,'Actual W file: root placement/yaw0/90/180/270/360 preserved; independent instances and material ownership tested.'),
'open.4.1':(1,'W06 vs own open/cooling detail: white plastics distinguished from grey-blue upper cooling surface.'),
'open.4.2':(1,'Own W exports: plastic shelf, white ice/egg trays and dark dial markings remain separate; no glass-shelf or internal-LED claim.'),
'open.4.3':(.5,'W06/07/manual: tiny typography, ribs/radii and illustrative tray grids remain estimates rather than measured manufacturer profiles.'),
'open.4.4':(.5,'Seven own exported W GLB renders and exact r160 file/HTTP checks. Actual browser bridge failed service_info; UI load/controls/orbit not approved.')}
assert len(judgments)==32
p=Path(__file__).with_name('finalize_b053_delivery.py');code=p.read_text('utf8')
code=code.replace('next untouched model B053W14.AKOR.','next untouched model B103S14.AKOR.').replace('Next untouched inventory:B053W14.AKOR.','Next untouched inventory:B103S14.AKOR.')
code=code.replace('B053S14','B053W14').replace('B051S15','B051W15').replace('6-model','7-model').replace('consolidated6','consolidated7').replace('5cde39347701ecc6b4d6224b78a6717b56c562ef','93c1b9ccdcca433942aae57b4ca09431de457e3b').replace('frozen in5cde393','frozen in93c1b9c')
tree=ast.parse(code);replaced=0
for i,node in enumerate(tree.body):
 if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='judgments' for t in node.targets):tree.body[i]=ast.copy_location(ast.parse('judgments='+repr(judgments)).body[0],node);replaced+=1
assert replaced==1
exec(compile(ast.fix_missing_locations(tree),str(p)+'[own W review]','exec'),{'__file__':str(p),'__name__':'b053w_final_audit'})
p=m/'metadata/delivery-manifest.json';q=json.loads(p.read_text('utf8'));q['geometry_variant_parent']='B053S14.AKOR@ac52ed9';dump(p,q)
p=m/'qa/delivery-audit.json';q=json.loads(p.read_text('utf8'));q.update(geometry_parent_hashes_preserved=True,explicit_common_geometry_variant=True,independent_W_reference_review=True);dump(p,q)
p=r/'docs/modeling/NEXT.md';text=p.read_text('utf8');text=text.replace('Rebuild:revise_b053_blender.py and revise_b053_fusion.py; source/clearance,\nviewer/verify-b053.mjs; render_b053.py closed/open/detail; actual UI; finalizer.','Rebuild only when needed:derive_b053w_blender.py / derive_b053w_fusion.py.\nBind common source/clearance/render utilities through b053w_shared.py. Set\nB053_SKU=B053W14.AKOR for viewer/verify-b053.mjs. Final audit uses\nfinalize_b053w_delivery.py; package uses the W-bound utility. Never invoke\nthe S generators or finalizer to rebuild this W variant.')
p.write_text(text+'\nExplicit white common-geometry derivative of B053S14 ac52ed9; own W source,\nGLB/r160 and32-item reference review. No independent geometry rebuild claimed.\n','utf8')
