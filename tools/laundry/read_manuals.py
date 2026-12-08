from pathlib import Path
import json
import pdfplumber
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry'
for sku in ['FX25GAR','RD20ENER']:
    reader=pdfplumber.open(M/sku/'references/manual-baseline-current.pdf');pages=[p.extract_text() or '' for p in reader.pages]
    (M/sku/'references/manual-pages.txt').write_text('\n'.join('\n--- PDF page '+str(i+1)+' ---\n'+p for i,p in enumerate(pages)),'utf8')
    selected={str(i+1):p for i,p in enumerate(pages) if any(w in p for w in ['설치 장소','설치하기','직렬 설치','접지된'])};(M/sku/'references/installation-excerpts.json').write_text(json.dumps(selected,ensure_ascii=False,indent=2),'utf8')
    print(sku,[(k,t[:160]) for k,t in selected.items()])
