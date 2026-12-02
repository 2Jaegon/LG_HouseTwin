"""Continue all existing handoffs; freeze the before-state for the added criteria."""
from pathlib import Path
import json,hashlib,re,urllib.request,concurrent.futures
R=Path(__file__).resolve().parents[2]
def read(p):return json.loads(p.read_text('utf8'))
def write(p,q):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
progress=read(R/'docs/modeling/progress.json');skus=list(progress['models']);order=['G646GBB341.AKOR','T876MEE1H1.CKOR','M876GBB582.AKOR'];skus=order+[s for s in skus if s not in order]
SHARED=R/'docs/modeling/inspection-references';SHARED.mkdir(exist_ok=True)
URLS={'installation-guide.html':'https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide','hinge-principle.html':'https://www.lge.co.kr/story/tech-insight/designlg-fit-and-max','type-comparison.html':'https://www.lge.co.kr/story/buying-guide/choicecrossroad-fit-and-max-refrigerator','integrated-example.pdf':'https://www.lge.co.kr/kr/ebook/2025/june/Built-In/catImage/580/202506_catalogue_DIOS_Built-In.pdf'}
def download(pair):
 name,url=pair;p=SHARED/name
 if not p.exists():
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as f:p.write_bytes(f.read())
 return dict(file=p.relative_to(R).as_posix(),url=url,sha256=sha(p),accessed='2026-12-02',status='reviewed targeted sections; not every linked document',applicability='exact family/year/configuration only; not a generic SKU rule')
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  refs=list(pool.map(download,URLS.items()))
 write(SHARED/'sources.json',dict(documents=refs,blog_topics_only='https://bllap.tistory.com/35',integrated_example='Not a selected integrated-panel product; no geometry or rules transferred',revision_dates='Web page revision not declared; retrieval date recorded. PDF2025 S/S; example only.'))
 items=[]
 for sku in skus:
  m=R/'models/lg/refrigerators'/sku;s=read(m/'metadata/parts-motion.json');model=sku.split('.')[0];controller=next((m/'integration').glob('*controller.mjs'));exports=re.findall(r'export function (\w+)',controller.read_text('utf8'));factory=next(x for x in exports if x.startswith('create'))
  before=m/'qa/inspection-v1/before.json'
  if not before.exists():write(before,dict(sku=sku,base_commit='648ef04e76ee7cab3c2499d621307281cbf0ed8a',source_files=[dict(path=p.relative_to(m).as_posix(),sha256=sha(p)) for p in (m/'source/v2').iterdir() if p.suffix.lower() in ['.f3d','.step','.blend']],assets=[dict(path=p.relative_to(m).as_posix(),sha256=sha(p)) for p in (m/'web').glob('*.glb')],motion_sha256=sha(m/'metadata/parts-motion.json'),original_review_scores={k:progress['models'][sku].get(k) for k in ['closed_score','open_score']}))
  existing=[]
  for f in ['README-KO.md','README.md','metadata/delivery-manifest.json','integration/README-KO.md','integration/README.md']:
   p=m/f
   if p.exists():p.read_text('utf8');existing.append(dict(path=f,sha256=sha(p)))
  qa=[]
  for p in (m/'qa').glob('*.json'):
   if p.is_file():q=read(p);qa.append(dict(path=p.relative_to(m).as_posix(),keys=list(q)[:8]))
  doors=s.get('hinges') or {s['door']['node']:s['door']}
  items.append(dict(sku=sku,model=model,controller=controller.relative_to(R).as_posix(),factory=factory,asset='web/'+model+'-interactive.glb',nominal_whd_mm=s.get('nominal_whd_mm') or [914,1860,709],door_count=len(doors),drawer_count=len(s.get('drawers',{})),existing_read=existing,qa_index=qa))
  write(m/'qa/inspection-v1/delta-review.json',dict(sku=sku,review_scope='Additional spatial/whole-path/developer contract criteria; accepted interior detail preserved',existing_geometry='preserve unless an actual new defect is demonstrated',gaps=['Independent cabinet/obstacle geometry and finish-plane datums absent or incomplete','No complete conservative continuous enclosure of visualization path','Missing six-scene fixture, twelve regression cases and two-clone UI check','Product type and installation situation/provenance/tolerance contract incomplete','Version/hash coupling and stale-result invalidation need explicit proof'],status='WIP additional inspection criteria',original_scores_preserved=True,source_before='before.json'))
  progress['models'][sku]['additional_inspection']=dict(revision='inspection-v1',status='WIP',delivery_complete=False,production_connected=False,site_verified=False)
 write(R/'docs/modeling/inspection-models.json',dict(revision='inspection-v1',base_commit='648ef04',models=items,canonical_count=len(items),scene_values_are_synthetic=True))
 write(R/'docs/modeling/progress.json',progress)
 (R/'docs/modeling/NEXT.md').write_text('# 추가 공간·개폐 검수 진행 — 2026-12-02\n\n붙여넣은 최신 지시에 따라 기존27개 전달본의 추가 기준을 점검한다. 일반형 T876/M876과 밀착형 G646을 먼저 확인한다. 이전 형상·원본·점수는 보존하고, 독립 장/장애물, 앞면 기준, 보수적 전체경로, 복제2대, 근거/공차/실측 계약과12회귀를 추가한다. 현재 추가 검수는 WIP이며 기존 전달 완료와 별도다. 운영 배포/현장 검증은 하지 않는다.\n','utf8')
 print('INTAKE_RECORDED',len(items))
