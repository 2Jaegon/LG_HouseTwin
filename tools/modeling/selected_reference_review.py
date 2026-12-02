"""Record targeted manual/diagram review and keep unsupported physical motion pending."""
from pathlib import Path
import sys,json,re,html,shutil,hashlib
sys.path.insert(0,str(Path(__file__).parent))
from selected_batch import R,QUEUE,read,write,sha,config
pages={x['stem']:x['page'] for x in read(R/'tmp/priority-20261202/manual-install-pages.json')}
for item in QUEUE:
 c=config(item['sku']);m=R/'models/lg/refrigerators'/c['sku'];s=read(m/'references/sources.json');ledger=read(m/'metadata/evidence-ledger.json');rules=[];reviews=[]
 for doc in s['documents']:
  if doc['kind']!='pdf':continue
  p=m/doc['path'];stem=p.stem;text=(R/'tmp/priority-20261202/manual-review'/f'{stem}.txt').read_text('utf8');pg=pages[stem]
  body=dict((int(n),t) for n,t in re.findall(r'PAGE (\d+)\n(.*?)(?=\n\nPAGE \d+\n|\Z)',text,re.S));url=doc['url'];record=dict(file=doc['path'],sha256=sha(p),url=url,manual_id=re.findall(r'MFL\d+',text[:1200]),installation_page=pg,reviewed_scope='installation dimension diagram and stated spacings; selected interior/use sections; optional features filtered by exact model photos',entire_manual_claimed_reviewed=False)
  def rule(id,value,page,datum,conditional=False,level='minimum'):
   rules.append(dict(id=id,value=value,unit='mm',operator='>=',category='official_spec',requirement=level,datum=datum,conditional=conditional,applies_to=c['sku'],profile='general_manual',source=dict(url=url,file=doc['path'],page=page,sha256=sha(p))))
  install=body[pg];rear=25 if '2.5 cm' in install or '2.5cm' in install else 100;rule('rear_wall' if '후면' in install else 'wall_general',rear,pg,'product and stated wall plane; not a door sweep envelope')
  spacing=next((n for n,t in body.items() if '천장과 좌우' in t),None)
  if spacing:
   for id in ['left_wall','right_wall','ceiling']:rule(id,100,spacing,'product to named wall/ceiling; independent from overhead cabinet datum')
  combined=install+body.get(pg+1,'')[:650];overhead=re.search(r'최소\s*(1\.5|2\.5)\s*cm',combined[combined.find('제품 문 위쪽'):] if '제품 문 위쪽' in combined else '')
  if overhead:rule('overhead_cabinet',float(overhead[1])*10,pg,'door top to overhead cabinet',conditional='적용' in install or '적용' in body.get(pg+1,'')[:250])
  if c['model'].startswith('D'):
   record['dimension_datum_note']='Shared PDF F696 does not replace current exact product handleless698 or full709. Other diagram configurations and G/H/I are reference annotations, not linkage calibration.'
   record['rear_recommendation_conflict']='Install page33 rear25; troubleshooting page41 rear100. Preserve both contexts and verify applicable installation profile.'
  if c['model'].startswith('M616'):record['dimension_datum_note']='Shared space-fit drawing distinguishes C675 and F698; use exact product total depth698, do not use C as total depth.'
  dest=m/'qa'/f'manual-install-p{pg}.png';shutil.copyfile(R/'tmp/priority-20261202/manual-review'/f'{stem}-p{pg}.png',dest);record['review_image']=dest.relative_to(m).as_posix();reviews.append(record)
 if c['model']=='T876MQQ1H1':
  ledger['related_model_reference']=[dict(model='T876MEE1H1.CKOR',purpose='verified visible geometry master and shared feature comparison; manual installation values not transferred',source='metadata/lineage.json')]
  reviews.append(dict(exact_support_url='https://www.lge.co.kr/support/product-T876MQQ1H1',status='not accessible through research browser; exact-SKU manual not confirmed',spacing_rules_registered=False))
 selected=[];folder=R/'tmp/priority-20261202'/c['model']/'online'
 for p in sorted(folder.rglob('topic_*.html')):
  t=p.read_text('utf8',errors='replace');match=re.search(r'name="Topic_Title" content="([^"]+)"',t);title=html.unescape(match[1]) if match else ''
  if not any(k in title for k in ['선반','서랍','바구니','바스켓','매직','설치','내부','신선']):continue
  if len(selected)>=10:break
  dest=m/'references/manual/online/topics'/p.name;dest.parent.mkdir(parents=True,exist_ok=True);copied=t.replace('src="./res/','src="../res/');dest.write_text(copied,'utf8');imgs=[]
  for ref in re.findall(r'<img[^>]+src=["\x27]([^"\x27]+)',t):
   rel=ref.split('res/',1)[-1];candidates=list(folder.rglob('res/'+rel));src=candidates[0] if candidates else None
   if src and src.is_file():
    out=m/'references/manual/online/res'/rel;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,out);imgs.append(dict(path=out.relative_to(m).as_posix(),sha256=sha(out)))
  selected.append(dict(original_topic=p.relative_to(folder).as_posix(),title=title,file=dest.relative_to(m).as_posix(),original_sha256=sha(p),normalized_copy_sha256=sha(dest),images=imgs,scope='shared online diagram; apply only exact-gallery-confirmed features'))
 write(m/'qa/manual-review.json',dict(sku=c['sku'],PDFs=reviews,online_topics=selected,official_max_angle_not_inferred_from_diagram=True,no_reverse_fitting=True))
 ledger['manual_review']='qa/manual-review.json';ledger['installation_rules']=rules;write(m/'metadata/evidence-ledger.json',ledger)
 write(m/'metadata/installation-policy.json',dict(sku=c['sku'],rules=rules,door_and_drawer_sweep='needs_verification',use_visualization_for_verdict=False,source_review='qa/manual-review.json',remaining_measurements=ledger['engineering_gaps'],production_installation_tested=False))
 s['manual_review_status']='targeted PDF installation/interior sections and referenced shared online topics; optional parts filtered; not all pages claimed reviewed';s['review_complete']=True;write(m/'references/sources.json',s)
 print(c['sku'],'rules',len(rules),'topics',len(selected),flush=True)
