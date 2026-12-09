"""Retrieve only links actually exposed by the ten exact LG support pages."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,hashlib,urllib.request,sys,zipfile,io
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/top-clearance-20261209'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
sys.stdout.reconfigure(encoding='utf8')
def main():
 intake=read(D/'intake.json');pages=read(D/'official-page-retrieval.json');known={}
 for m in intake['models']:
  for f in(R/m['model_path']/'references').rglob('*.pdf'):known[hashlib.sha256(f.read_bytes()).hexdigest()]=f.relative_to(R).as_posix()
 links={u for p in pages for u in p.get('download_links',[])if 'gscs-b2c.lge.com/'in u}
 def get(url):
  try:
   with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=40)as q:body=q.read();final=q.url;typ=q.headers.get('Content-Type')
   h=hashlib.sha256(body).hexdigest();file=known.get(h);same=bool(file)
   extracted=[]
   if body.startswith(b'PK'):
    source_id=url.split('fileId=')[-1];archive=R/'tmp/top-clearance-downloads'/(source_id+'.zip');archive.parent.mkdir(exist_ok=True);archive.write_bytes(body);file=None
    with zipfile.ZipFile(io.BytesIO(body))as z:
     for member in z.namelist():
      if not member.endswith('.html'):continue
      assert not member.startswith('/')and '..'not in Path(member).parts and ':'not in member
      p=D/'references'/('online-'+source_id)/member;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(member));extracted.append(p.relative_to(R).as_posix())
   elif not file:
    p=D/'references'/('linked-'+url.split('fileId=')[-1]+('.pdf'if body.startswith(b'%PDF')else'.html'));p.write_bytes(body);file=p.relative_to(R).as_posix()
   result=dict(url=url,final_url=final,content_type=typ,file=file,sha256=h,bytes=len(body),same_as_existing_copy=same,retrieved=True,extracted_HTML=extracted,raw_download_is_temporary=body.startswith(b'PK'))
  except Exception as e:result=dict(url=url,retrieved=False,error=str(e))
  print('LINKED_SOURCE',url.split('fileId=')[-1],result.get('content_type',result.get('error')),flush=True);return result
 with ThreadPoolExecutor(max_workers=4)as pool:result=list(pool.map(get,sorted(links)))
 (D/'linked-source-retrieval.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
if __name__=='__main__':main()
