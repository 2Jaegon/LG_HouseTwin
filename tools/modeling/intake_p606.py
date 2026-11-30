"""Preserve the actual catalogue-only P606 inputs; freeze review before editing."""
from pathlib import Path
import shutil,json,hashlib
r=Path(__file__).resolve().parents[2];h=r.parent/'output/lg-fridge-continuation-20261130/LG-Refrigerator-Continuation-20261130';sku='P606GBB092.CKOR';m=r/'models/lg/refrigerators'/sku
assert not (m/'metadata/lineage.json').exists(),'Intake is one-time; do not overwrite revisions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
for name in ['source/baseline','source/v2','web','metadata','references/gallery','references/manual','qa','integration']:(m/name).mkdir(parents=True,exist_ok=True)
t=next(x for x in json.loads((h/'inventory/targets.json').read_text('utf-8')) if x['sku']==sku);rows=[]
for path in t['baseline_files']:
 src=h/path;dest=m/'source/baseline'/src.name;shutil.copyfile(src,dest);assert sha(src)==sha(dest);rows.append({'repo_path':dest.relative_to(r).as_posix(),'handoff_relative_path':path,'sha256':sha(src)})
for src in (h/'sources/pilot-images'/sku).glob('*.jpg'):shutil.copyfile(src,m/'references/gallery'/src.name)
ref=json.loads((h/'sources/products'/sku/'reference-index.json').read_text('utf-8'));shutil.copyfile(h/'sources/products'/sku/'reference-index.json',m/'references/reference-index.json')
shutil.copyfile(h/'sources/products'/sku/'existing-metadata.json',m/'references/existing-metadata.json')
dump(m/'metadata/lineage.json',{'sku':sku,'selected_source':'original_catalog_only / catalogue-20261120','not_b125_or_b36_family_source':True,'inputs':rows,'input_handoff_preserved':True})
gallery=[]
for i,g in enumerate(ref['gallery']):
 p=next((m/'references/gallery').glob(f'{i:02}_*'));gallery.append({'path':p.relative_to(m).as_posix(),'url':g['url'],'sha256':sha(p),'review_status':'visually_reviewed' if i in [1,5,6,7,8] else 'pending_individual_review'})
p=m/'references/gallery/12_p616gbb092.akor_2p.jpg'
gallery.append({'path':p.relative_to(m).as_posix(),'url':ref['dimension_images'][0]['url'],'sha256':sha(p),'review_status':'visually_reviewed','numeric_application':'P616 height1860 rejected for P606; only independently matching fields corroborate'})
dump(m/'references/sources.json',{'sku':sku,'product_url':t['product_url'],'accessed':'2026-11-30','official_text_whd_mm':[914,1863,709],'official_without_rear_handle_whd_mm':[914,1863,698],'official_upper_max_deg':110,'gallery':gallery,'manual_search_status':'Exact P606 and candidate P616 support URLs unavailable/redirect; official manual discovery continuing','dimension_application':'Use P606 exact product text. P616-named diagram gives1860mm height and cannot override P6061863mm. Full diagram/hidden mechanism identity unconfirmed.'})
closed=[['914x1863x709 official P606 envelope','Upper paired doors and two full-width drawer proportions','Dark case, rear handle exclusion698 vs overall709','Feet/base and top profile'],['Two upper hinged doors plus convertible/freezer linear drawer fronts','Square recessed grips and inter-panel gaps','Inset left dispenser aperture/cavity','Dispenser nozzle, paddle, tray and screen'],['External temperature/control layout','Upper hinge covers and edge returns','Door and drawer gaskets','Beige glass and dark dispenser separation'],['Beige glossy glass finish','Dark case and matte trims','Glass/metal/liner material separation','Unbaked changing reflections and readable surface detail']]
opened=[['Upper shelf planes and folding shelf configuration','Paired produce plus paired fresh compartments','Convertible full-width shallow drawer','Deep freezer drawer, upper tray and partitions'],['Left ice/dispenser inner housing without copied right baskets','Three right door baskets','Upper liners, folded mullion and gaskets','Drawer liners, rims, rails and basket hierarchy'],['Upper mirrored0..110 official motion','Two lower drawers translate and close independently','Intermediate/multiple states and placement preserved','Drawer limits explicit provisional and inner-tray relation'],['Metal rear, UV module and cooling vents','Clear shelves/baskets and translucent drawer fronts','Lighting, dispenser/ice/control details','Actual GLB reimport renders and actual r160 controls']]
items=[]
for state,groups,weights in [('closed',closed,[25,30,20,25]),('open',opened,[40,25,20,15])]:
 for g,(criteria,weight) in enumerate(zip(groups,weights),1):
  for j,c in enumerate(criteria,1):items.append({'id':f'{state}.{g}.{j}','state':state,'weight':weight/4,'criterion':c,'fulfillment':None,'evidence':'Pending actual revised source/GLB review'})
dump(m/'qa/checklist.json',{'frozen_before_revision':'2026-11-30','items':items,'scores':{'closed':None,'open':None},'target_each':90,'physical_accuracy_percent':None,'status':'WIP intake; no visual approval','hard_gates':{'exact_sku':False,'dimensions_1mm':False,'editable_source_reopen':False,'shared_CAD_Blend_GLb_bounds':False,'correct_motion_types':False,'actual_r160_viewer':False,'closed_visual90':False,'open_visual90':False}})
p=json.loads((r/'docs/modeling/progress.json').read_text('utf-8'));p['active_model']=sku;p['models'][sku]={'status':'intake_reference_review_WIP','complete':False,'delivery_complete':False,'active_work':True,'closed_score':None,'open_score':None,'physical_accuracy_percent':None,'baseline_revision':'catalogue-20261120','installation_type':'Fit & Max','dimensions_mm':[914,1863,709],'remaining':['Exact-model manual and P616 diagram applicability research','Inspect and modify actual catalogue F3D/BLEND','Detail exterior/interior and correct upper-hinged/lower-linear motion','Actual final GLB/r160 and frozen32-item review'],'next_resume':'Continue through all WIP to final handoff in this request; preserve temporary limits for unknown values.','lineage':(m/'metadata/lineage.json').relative_to(r).as_posix()};dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('''# Active P606GBB092.CKOR — intake WIP

Actual catalogue-only F3D/STEP/BLEND/GLB copied with input hashes; no b125 family
substitution. Original handoff is unchanged. P606 exact product text gives
914x1863x709mm,698mm without rear handles; upper refrigerator maximum110deg.
Linked P616-named diagram has1860mm height: do not apply that height to P606.
Resolve source scope explicitly; continue exact manual/installation review.
Actual structure is2 upper hinged doors+2 lower full-width pullout drawers.
Frozen32-item rubric is in the model qa/checklist.json, before geometry changes.
Continue all WIP through final detail/material/r160 review and stagewise push.
G646/M876 accepted deliveries stay parked and unchanged.
''','utf-8');print(json.dumps({'sku':sku,'copied_inputs':len(rows),'gallery_files':len(gallery),'frozen_items':len(items)}))
