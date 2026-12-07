"""Download unaltered official reference photos and assemble labeled QA contact sheets."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import json,hashlib,urllib.request
from PIL import Image,ImageOps,ImageDraw,ImageFont
R=Path(__file__).resolve().parents[2];Q=R/'docs/laundry/expansion-60';D=R/'models/lg/laundry/shared/references/expansion-60-20261207';plan=json.loads((Q/'PLAN-56.json').read_text('utf8'))
def get(row):
 full,index,url=row;url='https://static.lge.co.kr'+url if url.startswith('/') else url
 path=D/'products'/full/'gallery'/f'{index:02}.jpg';path.parent.mkdir(parents=True,exist_ok=True)
 if not path.exists():
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=40) as f:path.write_bytes(f.read())
 with Image.open(path) as im:im.verify()
 return full,{'index':index,'url':url,'file':path.relative_to(R).as_posix(),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'checked_at':'2026-12-07','content_modified':False}
def main():
 jobs=[];records={}
 for rows in plan['selected'].values():
  for r in rows:
   records[r['full_sales_code']]=[]
   for i,m in enumerate(x for x in r['media'] if x.get('type')=='IMAGE'):jobs.append((r['full_sales_code'],i,m['url']))
 errors=[]
 with ThreadPoolExecutor(max_workers=6) as pool:
  for n,f in enumerate(as_completed([pool.submit(get,row) for row in jobs])):
   try:full,record=f.result();records[full].append(record)
   except Exception as e:errors.append(str(e))
   if n%50==0:print('REFERENCE_PHOTOS',n+1,'/',len(jobs),flush=True)
 for rows in records.values():rows.sort(key=lambda x:x['index'])
 out=Q/'reference-sheets';out.mkdir(parents=True,exist_ok=True);font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',19)
 for category,rows in plan['selected'].items():
  for start in range(0,len(rows),4):
   group=rows[start:start+4];sheet=Image.new('RGB',(2000,len(group)*440),'#eeeeee');draw=ImageDraw.Draw(sheet)
   for y,row in enumerate(group):
    draw.text((12,y*440+8),row['full_sales_code']+' / '+row['nominal_dimensions_text'],fill='black',font=font)
    for x,ref in enumerate(records[row['full_sales_code']][:5]):
     with Image.open(R/ref['file']) as im:pic=ImageOps.contain(im.convert('RGB'),(388,388))
     sheet.paste(pic,(x*400+(400-pic.width)//2,y*440+38));draw.text((x*400+12,y*440+420),str(ref['index']),fill='black',font=font)
   sheet.save(out/f'{category}-{start//4+1:02}.jpg',quality=91)
 (Q/'photo-manifest.json').write_text(json.dumps({'date':'2026-12-07','original_photos':records,'errors':errors,'contact_sheets_are_layout_only_originals_unmodified':True,'geometry_or_appearance_approval':False},ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('REFERENCE_ACQUISITION_DONE',len(jobs),len(errors),flush=True)
if __name__=='__main__':main()
