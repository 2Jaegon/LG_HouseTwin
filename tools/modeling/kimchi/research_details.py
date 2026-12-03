"""Exact-SKU omitted accessory and surface-print evidence; retain previous delivery."""
from pathlib import Path
import json,re,hashlib,urllib.request,concurrent.futures
from PIL import Image,ImageDraw,ImageOps
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/kimchi-20261203';V=D/'details-v2';V.mkdir(exist_ok=True)
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def write(p,q):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
items=read(D/'selection.json')['models'];baseline=V/'baseline.json'
if not baseline.exists():write(baseline,dict(base_commit='f6dca406b9a6a4ba968133d68079a781d40c2811',models=[dict(sku=c['sku'],manifest=read(R/'models/lg/kimchi-refrigerators'/c['sku']/'metadata/delivery-manifest.json'),motion=read(R/'models/lg/kimchi-refrigerators'/c['sku']/'metadata/parts-motion.json')) for c in items]))
allrows=[];jobs=[]
for c in items:
 m=R/'models/lg/kimchi-refrigerators'/c['sku'];p=read(m/'references/official-product.json');val=next((f['value'] for f in p['fields'] if f['label']=='소형 김치통 개수'),None);small=int(re.search(r'\d+',val)[0]) if val else 0
 html=(R/p['html_cache_local']).read_text('utf8');urls=['https://www.lge.co.kr'+u for u in dict.fromkeys(re.findall(r'/kr/images/[^"\\\s<>]+/gallery/large[^"\\\s<>]+',html))]
 selected=[u for u in urls if re.search(r'large-m0[1-6]\.jpg$',u)]
 assert len(selected)>=4,(c['sku'],urls)
 row=dict(sku=c['sku'],product_url=c['official_url'],small_container_count=small,official_small_count_text=val,small_location='right chamber' if small and '뚜껑' in c['product_type'] else 'upper chamber' if small else None,reference_status='downloaded_pending_visual_review',images=[])
 for u in selected:
  file=m/'references/details-v2'/u.rsplit('/',1)[-1];jobs.append((u,file,row))
 allrows.append(row)
def download(job):
 u,p,row=job;p.parent.mkdir(parents=True,exist_ok=True)
 if not p.exists():
  req=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'});p.write_bytes(urllib.request.urlopen(req,timeout=60).read())
 im=Image.open(p);return row,dict(url=u,path=p.relative_to(R/'models/lg/kimchi-refrigerators'/row['sku']).as_posix(),sha256=sha(p),pixels=list(im.size),source='URL explicitly present in saved exact-SKU official gallery JSON; not guessed')
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
 for row,image in pool.map(download,jobs):row['images'].append(image)
for row in allrows:
 row['images'].sort(key=lambda x:x['path']);m=R/'models/lg/kimchi-refrigerators'/row['sku'];write(m/'references/details-v2/evidence.json',row)
 canvas=Image.new('RGB',(1200,800),'#e7ebee');draw=ImageDraw.Draw(canvas);draw.text((10,6),row['sku']+' | official large originals | small='+str(row['small_container_count']),fill='black')
 for i,x in enumerate(row['images'][:6]):
  im=ImageOps.contain(Image.open(m/x['path']).convert('RGB'),(390,365));xx=(i%3)*400;yy=30+(i//3)*385;canvas.paste(im,(xx+(400-im.width)//2,yy+15));draw.text((xx+7,yy),Path(x['path']).name,fill='black')
 canvas.save(R/'tmp/kimchi-20261203'/('detail-official-'+row['sku']+'.png'))
write(V/'official-evidence.json',dict(models=allrows,small_models=sum(x['small_container_count']>0 for x in allrows),small_count=sum(x['small_container_count'] for x in allrows)))
print('DETAIL_REFERENCES',len(jobs),'SMALL',sum(x['small_container_count'] for x in allrows))
