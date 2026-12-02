"""Index exact support copies by page; distinguish extracted context from review."""
from pathlib import Path
from pypdf import PdfReader
import json,hashlib,re
R=Path(__file__).resolve().parents[2]
def read(p):return json.loads(p.read_text('utf8'))
def write(p,q):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
topics={'power_grounding':['전용 콘센트','220 V','220V','접지'],'water':['급수관','수도관'],'ventilation':['벽면','방열','환기'],'transport':['운반','반입'],'maintenance':['청소','탈취필터'],'kit_fixing':['설치 키트','페어','설치키트']};cache={};summary=[]
for item in read(R/'docs/modeling/inspection-models.json')['models']:
 m=R/'models/lg/refrigerators'/item['sku'];docs=[]
 for p in (m/'references').rglob('*.pdf'):
  digest=hashlib.sha256(p.read_bytes()).hexdigest()
  if digest not in cache:
   reader=PdfReader(p);pages=[x.extract_text() or '' for x in reader.pages];contexts=[]
   for topic,words in topics.items():
    found=False
    for i,t in enumerate(pages):
     for word in words:
      k=t.find(word)
      if k>=0:contexts.append(dict(topic=topic,page=i+1,text=' '.join(t[max(0,k-70):k+210].split()),keyword=word));found=True;break
     if found:break
    if not found:contexts.append(dict(topic=topic,page=None,text=None,status='not found by text extraction; may be diagram or absent'))
   cache[digest]=dict(pages=len(pages),document_info={k:str(v) for k,v in (reader.metadata or {}).items() if k in ['/Title','/CreationDate','/ModDate']},printed_revision_not_inferred_from_PDF_metadata=True,contexts=contexts);summary.append(dict(file=p.relative_to(R).as_posix(),sha256=digest,**cache[digest]))
  docs.append(dict(file=p.relative_to(m).as_posix(),sha256=digest,related_reference_only='related' in p.name.lower(),**cache[digest],review_status='candidate topic contexts extracted; source applicability and reviewed installation pages remain in existing manual-review/source register; not an entire-manual review claim',values_registered_from_these_automatic_excerpts=False))
 write(m/'qa/inspection-v1/manual-topic-index.json',dict(sku=item['sku'],documents=docs,full_manual_human_review_claimed=False,unconfirmed_conditions_not_filled_with_defaults=True))
write(R/'docs/modeling/inspection-manual-topics.json',dict(unique_documents=summary,scope='Topic discovery and page index, not automatic installation rules'))
print('MANUAL_TOPIC_INDEXED',len(cache),'unique support documents')
