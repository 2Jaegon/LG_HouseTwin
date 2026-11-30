"""Record explicit visual findings against the previously frozen rubric.
No similarity algorithm or measured physical-accuracy percentage is used.
Run only after inspecting the actual GLB reimport renders and independent UI.
"""
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR'
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
q=json.loads((m/'qa/checklist.json').read_text('utf-8'))
definitions=lambda items:[{k:x[k] for k in ['id','state','group','weight','criterion','reference_image_prefix']} for x in items]
frozen=definitions(q['items']);assert len(frozen)==32
partial={
 'closed.handles':'Rounded concealed recesses now follow each door; the undocumented exact lip cross-section is still reconstructed (gallery04).',
 'closed.inner_control':'Control location/screen and UV/freshness markings exist; fine button icons and sensor marks remain simplified (03/05).',
 'closed.glass':'Full-transmission pane reveals real shelf/bin depth; tint and studio reflections still differ from official 01/06.',
 'open.upper_pose':'Upper-only zero/110-degree states agree with the official upper range. The compound hinge translation and exact photo camera are unverified.',
 'open.all_pose':'Four outward hinges and zero closed pose verified; lower 110-degree cap is provisional, so complete official pose agreement is not claimed.',
 'open.vents':'UV panel, ceiling vents, vertical duct and side control positions match 03/05; fine vent profiles/icons are simplified.',
 'open.ice':'Tray is in the left upper freezer bin with two-row cell geometry; cell count/radii and fine lip details are photo reconstruction estimates.'}
evidence={
 'closed.upper_edges':'Added two rounded upper hinge covers and seams; top/perimeter arrangement checked in closed-front/threequarter against 01/03.',
 'closed.window':'Tall inset pane, real opening and black frame preserved; current actual GLB reimport shows the interior through the pane (01/06).',
 'closed.knockon':'Delivered controller isolates lamp/window materials, toggles actual cavity light and auto-offs after 10 seconds; on/off observed in independent viewer.',
 'closed.beige':'Warm satin linear shader input is photo-estimated; closed actual-GLB studio comparison against 01. No measured RGB claim.',
 'closed.black':'Black glass frame and rougher dark case have distinct PBR response; dark reflection card is lighting only and is not exported (01/02).',
 'closed.surface':'Separate liner, painted case, satin panel, clear plastic, glass, trim and gasket materials; no photo or studio reflection baked into product faces.',
 'open.shelves':'Two full-width levels plus produce covers; front/rear split, joining rail and folding center tab are actual geometry (03/05).',
 'open.upper_drawers':'Two deep smoky produce bins, two shallow satin-front freshness drawers, rounded fronts and sloped sides (03/05).',
 'open.freezer':'Three independently pullable bins per side; lowered top/middle fronts, clear lips, runners and deeper bottom bins (04/05).',
 'open.baskets':'Three clear-walled bins per upper door; exposed front corrected away from liner, sloped sides, corner curves, mounts and full mouth rim (03/05).',
 'open.gaskets':'Four independent perimeter seals now include a second inner bead; they remain parented to the corresponding doors (03/05).',
 'open.transparent':'Physical transmissive door bins and shelves, smoky produce bins, translucent freezer bins and satin freshness fronts remain distinct in actual GLB (03/05).',
 'open.lighting':'Cool-white linear ceiling emitter and separate light liner; actual GLB neutral-light reimport and runtime lamp control (03/05).'}
for x in q['items']:
 x['fulfillment']=.5 if x['id'] in partial else 1
 x['evidence']=partial.get(x['id'],evidence.get(x['id'],'Existing nominal geometry/part relationship retained and checked in current actual-GLB renders and motion/controller regression; see linked official gallery prefix.'))
assert definitions(q['items'])==frozen
scores={s:sum(x['weight']*x['fulfillment'] for x in q['items'] if x['state']==s) for s in ['closed','open']}
assert all(sum(x['weight'] for x in q['items'] if x['state']==s)==100 for s in scores)
q.update(scores=scores,review_date='2026-11-30',target_each=90,status='Visual checklist >=90 each; WIP official lower-angle/compound-hinge evidence outstanding',review_method='Agent visual checklist assessment against official photos; not independent certification, pixel similarity or measured physical accuracy')
q['hard_gates']['official_all_door_ranges']=False
q['hard_gates']['independent_viewer']=False
cad=json.loads((m/'qa/cad-sync-status.json').read_text('utf-8')) if (m/'qa/cad-sync-status.json').exists() else {}
q['hard_gates']['source_detail_parity']=cad.get('cad_profile_parity_verified',False)
q['hard_gate_limits']=['Upper limit is officially 110 degrees; lower 110 is a provisional software cap. Complete official opening-angle agreement is not verified.','Actual Zero Clearance compound hinge translation is unverified.','Small edge radii, drawer travel and material RGB are photo estimates.','Visual scores do not override the unresolved official-angle gate or imply physical manufacturing accuracy.']
q['hard_gate_limits'].append('Browser door/drawer/KnockOn controls were observed at r180 before the final freezer-front material change. Current r160 Node asset/controller checks pass, but its final browser screen recheck was blocked by the computer-use helper timeout.')
dump(m/'qa/checklist.json',q)
def product(p,alpha):
 im=Image.open(p).convert('RGBA')
 if alpha:box=im.getchannel('A').getbbox()
 else:
  rgb=im.convert('RGB');box=ImageChops.difference(rgb,Image.new('RGB',rgb.size,'white')).convert('L').point(lambda x:255 if x>25 else 0).getbbox()
 im=im.crop(box);scale=min(850/im.width,840/im.height)
 return im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.LANCZOS)
for state,ref in [('closed','01_medium01.jpg'),('open','05_medium05.jpg')]:
 canvas=Image.new('RGB',(1800,1000),'white');draw=ImageDraw.Draw(canvas)
 for x,label,p,alpha in [(0,'LG official '+ref,m/'references/gallery'/ref,False),(900,'Actual exported GLB reimport - WIP official angle gate',m/'qa'/f'{state}-front.png',True)]:
  im=product(p,alpha);canvas.paste(im,(x+(900-im.width)//2,65+(840-im.height)//2),im);draw.text((x+25,25),label,fill='black')
 draw.text((25,950),f'Fixed visual checklist: {scores[state]:.3f}/100. Height-normalized display only; not physical accuracy. Lower official maximum unconfirmed.',fill='black')
 canvas.save(m/'qa'/f'{state}-comparison.png')
assets={str(p.relative_to(m)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in [m/'web/G646GBB341-interactive.glb',m/'qa/closed-front.png',m/'qa/open-front.png']}
dump(m/'qa/refinement-review.json',{'scores':scores,'definition_sha256':hashlib.sha256(json.dumps(frozen,sort_keys=True).encode()).hexdigest(),'criterion_count':32,'denominators':{'closed':100,'open':100},'method':q['review_method'],'partial_items':partial,'assets_sha256':assets,'overall_complete':False,'reason':'All-door official angle gate unresolved; lower maximum and compound hinge are not established'})
p=json.loads((r/'docs/modeling/progress.json').read_text('utf-8'));x=p['models']['G646GBB341.AKOR']
x.update(closed_score=scores['closed'],open_score=scores['open'],complete=False,status='WIP: visual checklist >=90 each; official lower angle and compound hinge unresolved',remaining=list(partial.values()),next_resume='Resolve exact lower official opening range and compound hinge evidence; retain SDK bounds and improve partial control/grip/glass/vent/ice details.')
if not q['hard_gates']['source_detail_parity']:x['remaining'].append('Final F3D/STEP detail parity and archive reopen pending after Fusion timed-out operation; BLEND/GLBs are saved and tested.')
dump(r/'docs/modeling/progress.json',p);print(json.dumps(scores))
