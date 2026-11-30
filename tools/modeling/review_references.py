"""Record the selected local reference review, without changing original inputs."""
from pathlib import Path
import hashlib, json, re, shutil, argparse

repo=Path(__file__).resolve().parents[2]
model=repo/'models/lg/refrigerators/G646GBB341.AKOR'
def dump(p,v): p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf-8')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
refs=json.loads((model/'references/reference-index.json').read_text('utf-8'))
images=[]
notes={
 '00':'Lifestyle closed view; not an open interior despite isInterior tag.',
 '01':'Closed front: four hinged doors, beige panels, black right upper glass.',
 '02':'Dimension perspective: W914 H1860 D709; D698 excludes rear carry handles.',
 '03':'Upper open: 3 baskets per upper door; 2 shelf levels; 2 deep and 2 shallow drawers.',
 '04':'Lower-only open: 3 storage levels per side; no lower door baskets.',
 '05':'All four open; left upper freezer tray; upper left folding cold-air mullion.',
 '06':'KnockOn illuminated: real upper door baskets visible through window.',
 '07':'Closed side/perspective reference, reviewed for exterior envelope.',
 '08':'Closed side/perspective reference, reviewed for exterior envelope.',
 '09':'Closed/back/side gallery reference; use exact viewed content in comparison.',
 '10':'Gallery exterior reference; not a basis for invisible hinge mechanics.',
 '11':'Dimension sheet confirms 911 door overall width versus 914 cabinet width.'}
for p in sorted((model/'references/gallery').glob('*.jpg')):
 idx=int(p.name[:2]); url=refs['gallery'][idx]['url'] if idx<11 else refs['dimension_images'][0]['url']
 images.append({'file':str(p.relative_to(model)),'url':url,'model':'G646GBB341','accessed':'2026-11-30','sha256':sha(p),'review_status':'visually_reviewed' if idx in [1,2,3,4,5,6,11] else 'downloaded_pending_individual_review','finding':notes[p.name[:2]]})
selected=[]
online=repo/'tmp/online-manual'
for p in (online/'ko-kr/topics').glob('topic_*.html'):
 text=p.read_text('utf-8')
 title=re.search(r'<meta id="Topic_Title"[^>]+content="([^"]+)"',text)
 if title and any(x in title[1] for x in ['냉장고의 모습','노크온 사용','냉장실 서랍','냉동실 서랍','바구니 분리','선반 분리','냉장고 치수']):
  dest=model/'references/manual/online'/p.relative_to(online)
  dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,dest)
  for path in re.findall(r'src="\./(res/[^"]+)"',text):
   src=online/'ko-kr'/path
   if src.exists():
    d=model/'references/manual/online/ko-kr'/path; d.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,d)
  selected.append({'archive_entry':str(p.relative_to(online)),'title':title[1],'sha256':sha(p),'review_status':'text_and_linked_illustrations_selected_pending_visual_QA'})
dump(model/'references/sources.json',{'sku':'G646GBB341.AKOR','review_date':'2026-11-30','images':images,'manual':{'file':'references/manual/fXD6ZNaGJ4B1URUz2phiA.pdf','sha256':refs['documents'][0]['sha256'],'url':refs['documents'][0]['url'],'revision':'MFL80588251 Rev.01_060226 (cover requires confirmation)','scope':'Shared manual; exact-model support links it, option-specific parts not automatically applied','visually_reviewed_pages':[1,12,13,14,16,26],'findings':['p12 Zero Clearance hinge; internal geometry undisclosed','p13 upper shelf/folding shelf, vegetable drawers, freshness drawers and baskets','p16 double knock toggles lamp; auto-off after 10 seconds','p26 W914 H1860 D709; D698 excludes rear handle; G1069 H1189 are dimension drawing extents, not maximum hinge angles']},'online_manual':{'archive_url':refs['documents'][1]['url'],'archive_sha256':refs['documents'][1]['sha256'],'archive_not_committed':True,'selected_entries':selected},'online_lookup':{'product_url':refs['product_url'],'date':'2026-11-30','result':'Exact official page title verified through web; support browser request failed; cached 2026-11-30 exact support response retained in handoff'},'not_resolved':['Maximum opening angles and compound hinge trajectory','Exact internal component depths/radii','No exhaustive video review yet; online manual KnockOn Vimeo 996033516 identified','Panel color is photograph estimate, not measured RGB']})
print('Registered',len(images),'images and',len(selected),'online topics')
