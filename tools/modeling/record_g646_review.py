"""Record an explicit conservative WIP review of the fixed source-linked rubric.
No automatic image similarity score or physical accuracy is computed.
"""
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw
import json,hashlib
repo=Path(__file__).resolve().parents[2];m=repo/'models/lg/refrigerators/G646GBB341.AKOR'
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf-8')
q=json.loads((m/'qa/checklist.json').read_text('utf-8'))
partial={
 'closed.upper_edges':'Top cover and sensor/hinge trim still simplified versus 01/03.',
 'closed.handles':'Recessed grip exists; lip cross-section and finish need closer 04 comparison.',
 'closed.window':'True window opening is present; tint/frame reflections differ from 06.',
 'closed.knockon':'Real fittings behind transmissive glass and timed light work; clarity differs from 06.',
 'closed.inner_control':'Control face and screen are present, fine controls/markings still simplified.',
 'closed.beige':'Panel color is too neutral/white in current comparison; needs controlled light matching.',
 'closed.black':'Dark side and black glass are separated; glass reflects too gray in QA render.',
 'closed.glass':'Transmission extension exists; current material makes the view too cloudy.',
 'closed.surface':'Distinct materials exist, roughness/reflection tuning remains.',
 'open.shelves':'Two levels and support edges match; folding-shelf seams/mechanism missing.',
 'open.freezer':'Three levels each side match; front profiles and tray presentation differ.',
 'open.baskets':'Three baskets each upper door match; actual clear-wall profile/transparency insufficient.',
 'open.gaskets':'Perimeter seals exist and follow doors; cross-section is a simplified reconstruction.',
 'open.upper_pose':'Upper-only state is limited to official 110 degrees; compound hinge/camera alignment remains reconstructed.',
 'open.all_pose':'Upper doors use official 110 degrees; lower doors use provisional 110-degree software caps pending exact maximum evidence.',
 'open.transparent':'Glass/smoke/frosted distinction exists; visible reference transparency not matched.',
 'open.lighting':'Ceiling emitter exists; reference diffuse interior lighting not yet matched.',
 'open.vents':'Rear/ceiling vents and control location exist; shapes and markings simplified.',
 'open.ice':'Left freezer tray exists; rim and cell detail/presentation need refinement.'}
for item in q['items']:
 item['fulfillment']=.5 if item['id'] in partial else 1
 item['evidence']=partial.get(item['id'],'Visible part arrangement present in actual GLB reimport renders and/or independently exercised viewer. Compare linked gallery prefix; detailed physical dimensions remain unverified.')
scores={state:sum(x['weight']*x['fulfillment'] for x in q['items'] if x['state']==state) for state in ['closed','open']}
q['review_date']='2026-11-30';q['scores']=scores;q['target_each']=90;q['status']='WIP: target not reached'
q['hard_gates']={'exact_sku':True,'dimensions_1mm':True,'door_types_features':True,'editable_sources':True,'final_glb_motion':True,'independent_viewer':True}
q['hard_gate_limits']=['Upper-door angular limit is officially 110 degrees; lower-door 110-degree software cap and drawer travel remain provisional. Actual Zero Clearance mechanics are not validated.','Interior CAD solids are editable base features, not fully dimension-driven manufacturing CAD.','Passing file gates does not override either visual score below 90.','Viewer direction is checked against real GLB clips by viewer/verify-door-motion.mjs; no deployment performed.']
dump(m/'qa/checklist.json',q)
# Side-by-side comparison normalizes only displayed product height. Never a metric.
def product(p,alpha):
 im=Image.open(p).convert('RGBA')
 if alpha:
  bbox=im.getchannel('A').getbbox();im=im.crop(bbox)
 else:
  rgb=im.convert('RGB');mask=ImageChops.difference(rgb,Image.new('RGB',rgb.size,'white')).convert('L').point(lambda x:255 if x>25 else 0);im=im.crop(mask.getbbox())
 factor=min(850/im.width,840/im.height)
 im=im.resize((round(im.width*factor),round(im.height*factor)),Image.Resampling.LANCZOS)
 return im
for state,ref in [('closed','01_medium01.jpg'),('open','05_medium05.jpg')]:
 canvas=Image.new('RGB',(1800,1000),'white');draw=ImageDraw.Draw(canvas)
 for x,label,p,alpha in [(0,'LG official '+ref,m/'references/gallery'/ref,False),(900,'Actual exported GLB reimport - WIP',m/'qa'/f'{state}-front.png',True)]:
  im=product(p,alpha);canvas.paste(im,(x+(900-im.width)//2,65+(840-im.height)//2),im)
  draw.text((x+35,25),label,fill='black')
 draw.text((35,950),f'Reference review: {scores[state]:.2f}/100; target >=90 each. Height-normalized display only; no physical-accuracy or pixel-similarity claim.',fill='black')
 canvas.save(m/'qa'/f'{state}-comparison.png')
source=json.loads((m/'references/sources.json').read_text('utf-8'));source['manual']['revision']='MFL05882501 Rev.01_060226 (visually confirmed cover p1)';dump(m/'references/sources.json',source)
viewer={'date':'2026-11-30','url':'http://127.0.0.1:8766/tools/modeling/viewer/','engine':'Three.js 0.180.0, actual local GLB via browser','observed':['Four independent door sliders at half-open','All four doors open with baskets and inner liners following','Upper left produce drawer half pullout','Lower right freezer drawer full pullout','All controls reset to closed','Switch to static upper-open GLB and back to interactive GLB','KnockOn on/off and automatic off after timer elapsed'],'not_claimed':['Full continuous collision-proof mechanism','Every one of the ten drawers manually exercised in UI','Exact time measurement of timer; configured 10 seconds and automatic off observed'],'exported_clip_tests':'qa/reimport-motion.json: all 14 independent door/drawer clips sampled closed/mid/open'}
dump(m/'qa/viewer-review.json',viewer)
progress=json.loads((repo/'docs/modeling/progress.json').read_text('utf-8'));s=progress['models']['G646GBB341.AKOR']
s.update(status='WIP: actual source/GLBs saved and file/motion QA passed; visual target unmet',closed_score=scores['closed'],open_score=scores['open'],complete=False,verified_operations=viewer['observed'],remaining=list(partial.values())+['Inspect all selected online manual illustrations and exact-model feature video','Sample intermediate geometric interference; physical compound hinge remains unknown'])
s['next_resume']='Tune glass/basket transmission and reference lighting, then refine shelf/ice-tray/gasket profiles. Keep all fixed rubric items.'
dump(repo/'docs/modeling/progress.json',progress)
(repo/'docs/modeling/NEXT.md').write_text('''# Resume G646GBB341.AKOR

Last checkpoint: revised F3D/STEP/BLEND and four real GLBs; editable-source reopen,
nominal dimensions, imported door/drawer clips and independent viewer checked.
WIP: closed '''+str(scores['closed'])+' / open '+str(scores['open'])+''' out of 100; both must reach 90.

Current editable file: `models/lg/refrigerators/G646GBB341.AKOR/source/v2/G646GBB341-v2.blend`.
Corresponding F3D/STEP and geometry metadata are beside it / in metadata.
Do not rerun the exterior builder over this interior checkpoint.

Next concrete work:

1. Read `qa/checklist.json`, the two comparison images and `references/sources.json`.
2. Tune glass/basket transmission, warmer beige and reference lighting first.
3. Refine folding shelf, top freezer bin/ice tray, gasket and concealed grip profiles.
4. Review remaining manual illustration variants and official feature video.
5. Check intermediate door/basket interference, then repeat current-source export
   and actual GLB reimport QA. Update scores without removing rubric items.
6. Finish this representative model before M876GBB582 and P606GBB092.

Commands (repository root, PowerShell):

```powershell
git status --short --branch
git log -5 --oneline
& 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' --background --python tools/modeling/export_g646_current.py
python tools/modeling/inspect_g646_glb.py
& 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' --background --python tools/modeling/verify_g646_motion.py
& 'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe' --background --python tools/modeling/render_g646_qa.py -- open
cd tools/modeling/viewer
npm install
cd ../../..
python -m http.server 8766 --bind 127.0.0.1
```

Viewer: http://127.0.0.1:8766/tools/modeling/viewer/ . Dependencies are pinned;
node_modules is excluded. This is local-only QA, with no web deployment.

The full input handoff remains untouched outside the repository. Exact input
paths and SHA256 are in metadata/lineage.json. The 247-SKU queue is not a list
of completed products or a claim about the entire current LG catalog.
''','utf-8')
print(json.dumps(scores))
