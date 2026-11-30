"""Register source review and the user's narrowed completion scope."""
from pathlib import Path
import json,hashlib,shutil,datetime
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR';folder=m/'references/installation'
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for src,name in [('zero-001.png','zero-hinge-start.png'),('zero-003.png','zero-hinge-close.png'),('auto-001.png','upper-auto-closing.png')]:shutil.copy2(r/'tmp/hinge-video'/src,folder/name)
sources={
 'exact_product':{'url':'https://www.lge.co.kr/product/refrigerators/g646gbb341','html_sha256':sha(r/'tmp/official-motion-product.html'),'findings':['Fit & Max, 4 hinged doors, W914 H1860 D709','Upper refrigerator maximum 110 degrees explicitly scoped to refrigerator compartment','Auto closing applies to upper doors only','Exact page links ZEROHINGE_SWING and AUTOCLOSING_SWING family demonstration media']},
 'installation':{'url':'https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide','section':'26-year G646 single product','html_sha256':sha(r/'tmp/official-motion-guide.html'),'images':[{'file':str(p.relative_to(m)).replace('\\','/'),'sha256':sha(p)} for p in sorted(folder.glob('G646_*.png'))],'findings':['G646_01: door width911, installation width919, top9 and side4mm; drawing measurement excludes small case protrusions','G646_02: rear-handle-excluded depth698, minimum cabinet depth700','G646_03: 110-degree plan pose, side clearance135, door thickness66 and forward door projection442 from rear door line','The top plan does not independently identify a freezer maximum angle; retain official_lower_max=null','Nearby M625 22mm/108degree comparison is a specific legacy built-in example, not a rule for all built-in or freestanding products']},
 'dual_axis_explanation':{'url':'https://www.lge.co.kr/story/buying-guide/choicecrossroad-fit-and-max-refrigerator','scope':'Earlier Fit & Max family explanation, not G646 manufacturing geometry','findings':['Official-hosted comparison explains one hinge axis for conventional refrigerators and two axes/inward turning for Fit & Max','Older family top15mm guidance is not copied onto G646: exact G646 guide specifies9mm']},
 'engineer_interview':{'url':'https://www.lge.co.kr/story/tech-insight/designlg-fit-and-max','scope':'Family path-hinge design explanation; internal axis spacing not published','findings':['Engineer describes a path hinge that turns the door inward to avoid furniture side contact','No numerical pivot spacing, linkage lengths or freezer stop angle disclosed']},
 'videos':json.loads((r/'tmp/hinge-video/sources.json').read_text('utf-8')),
 'reviewed_video_frames':[{'file':str(p.relative_to(m)).replace('\\','/'),'sha256':sha(p)} for p in folder.glob('*hinge*.png')]+[{'file':'references/installation/upper-auto-closing.png','sha256':sha(folder/'upper-auto-closing.png')}],
 'lower_maximum':{'official_deg':None,'software_cap_deg':110,'status':'Exact product, PDF44pages, online manual and G646 installation plan do not independently disclose lower maximum; no unrelated model substituted'},
 'implementation_rule':'Use a G646-only, guide-constrained translating/rotating display trajectory. Derived virtual axes/angle law remain reconstruction parameters, never factory measurements or installation approval.',
 'scope_override':{'internal_design':'User accepted prior 0cab1f2 level; preserve current finer source but do not continue interior micro-detail work','rollback':False,'remaining_work':['official opening/hinge source review','bounded motion and serialized GLB/source parity','actual r160 browser open/close and rotate','web handoff and staged commit/push']}}
dump(folder/'motion-research.json',sources)
p=json.loads((r/'docs/modeling/progress.json').read_text('utf-8'));x=p['models']['G646GBB341.AKOR']
x.update(status='WIP: official installation/dual-axis sources reviewed; motion update and r160 browser QA in progress',scope_override=sources['scope_override'],remaining=sources['scope_override']['remaining_work'],next_resume='Apply G646 guide-constrained motion; retain lower official maximum as unconfirmed unless a direct source is found. No further interior design refinement.')
dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('''# G646 motion completion

User narrowed scope: prior 0cab1f2 level is sufficient for internal design.
Keep the current refined source; do not roll it back or continue micro-detail work.

Read references/installation/motion-research.json and the three G646 diagrams.
Upper official max110; lower official max remains null, temporary cap110.
Fit & Max uses inward path motion; do not apply a generic rear-fixed hinge to
this model or generalize a legacy M625 built-in 108-degree example to every SKU.

Next: guide-constrained movement in BLEND/GLB/controller; exact current GLB r160
UI open/close, rotation and reset. Check static and animated transform parity.
Use python tools/modeling/serve_viewer.py --port8767 (host-visible execution) to
avoid stale r180 modules cached on the earlier 8766 origin. No live deployment.
Commit and push meaningful stages to origin/jiyeonson; verify remote/LFS bytes.
''','utf-8')
print('Registered G646-specific guide, family hinge explanation, reviewed media and accepted scope')
