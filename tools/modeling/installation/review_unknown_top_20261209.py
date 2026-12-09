"""Read exact support pages and search complete stored manuals without inventing gaps."""
from pathlib import Path
from html import unescape
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor
import json,hashlib,re,sys,urllib.request

R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/top-clearance-20261209'
sys.path.append(r'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\python\Lib\site-packages')
from pypdf import PdfReader
sys.stdout.reconfigure(encoding='utf8')
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def write(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class Plain(HTMLParser):
 def __init__(self):super().__init__();self.parts=[];self.skip=0
 def handle_starttag(self,tag,attrs):
  if tag in ['script','style']:self.skip+=1
 def handle_endtag(self,tag):
  if tag in ['script','style']:self.skip=max(0,self.skip-1)
 def handle_data(self,data):
  if not self.skip:self.parts.append(data)
def plain(s):
 p=Plain();p.feed(s);return ' '.join(' '.join(p.parts).split())
def fetch(entry):
 label,url=entry;target=D/'references'/f'{label}.html';target.parent.mkdir(parents=True,exist_ok=True)
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
  with urllib.request.urlopen(req,timeout=30)as response:body=response.read();final=response.url;status=response.status
  target.write_bytes(body);s=body.decode('utf-8','replace');links=sorted(set(unescape(x)for x in re.findall(r'https?[^\s"\'<>]+(?:downloadFile|\.pdf)[^\s"\'<>]*',s)))
  contexts=[]
  for match in re.finditer(r'downloadFile|MFL\d+|[Mm]anual|설치장|상단|천장',s):
   segment=plain(s[max(0,match.start()-120):match.end()+400])
   if segment not in contexts:contexts.append(segment)
  result=dict(label=label,url=url,final_url=final,http_status=status,file=target.relative_to(R).as_posix(),sha256=sha(target),download_links=links,contexts=contexts[:80],retrieved=True)
 except Exception as e:result=dict(label=label,url=url,retrieved=False,error=str(e),absence_of_official_value_not_inferred_from_retrieval_failure=True)
 print('OFFICIAL_PAGE',label,result.get('http_status',result.get('error')),flush=True);return result
def main():
 intake=read(D/'intake.json');jobs=[(m['sku'].split('.')[0]+'-support',m['support'])for m in intake['models']]
 jobs.append(('LG-installation-guide','https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide'))
 with ThreadPoolExecutor(max_workers=4)as pool:pages=list(pool.map(fetch,jobs))
 write(D/'official-page-retrieval.json',pages);docs={};models=[]
 for m in intake['models']:
  files=list((R/m['model_path']/'references').rglob('*.pdf'));online=R/m['model_path']/'references/manual/online/topics';sources=[]
  for file in files:
   digest=sha(file)
   if digest not in docs:
    reader=PdfReader(file);texts=[page.extract_text()or''for page in reader.pages];hits=[]
    for num,t in enumerate(texts,1):
     flat=' '.join(t.split())
     for match in re.finditer(r'천장|상단|상부|위쪽|벽면|간격|여유\s*공간|뚜껑.{0,12}열',flat):
      hits.append(dict(page=num,keyword=match[0],context=flat[max(0,match.start()-100):match.end()+210]))
    docs[digest]=dict(file=file.relative_to(R).as_posix(),sha256=digest,pages=len(texts),title=plain(texts[0]),full_text_searched=True,full_manual_visual_review_claimed=False,hits=hits)
   sources.append(dict(file=file.relative_to(R).as_posix(),sha256=digest,pages=docs[digest]['pages']))
  topics=[]
  for file in sorted(online.glob('*.html')):
   t=plain(file.read_text('utf-8-sig'))
   if re.search(r'천장|상단|상부|위쪽|벽면|간격|여유\s*공간',t):topics.append(dict(file=file.relative_to(R).as_posix(),sha256=sha(file),text=t))
  models.append(dict(sku=m['sku'],pdf_sources=sources,online_topic_count=len(list(online.glob('*.html'))),relevant_online_topics=topics,top_mm=None,status='review_pending_no_numeric_value_registered',physical_installation='needs_verification'))
 write(D/'manual-search.json',dict(documents=list(docs.values()),models=models,scope='Whole extracted text/topic search; candidate excerpts are not numeric rules or complete visual review.'))
 print('MANUAL_SEARCH',len(models),'models',len(docs),'unique_PDFs',flush=True)
 for doc in docs.values():
  relevant=[h for h in doc['hits']if h['keyword']in['천장','상단','상부','위쪽','벽면','간격']]
  print('PDF',doc['sha256'][:12],doc['pages'],'pages','candidate_pages',sorted({h['page']for h in relevant}),flush=True)

if __name__=='__main__':main()
