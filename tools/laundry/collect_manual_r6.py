"""Recreate optional local manual caches from the exact official URLs and recorded hashes."""
import hashlib,json,urllib.request
from pypdf import PdfReader
from expansion_r6 import ROOT,QA

def main():
    for row in json.loads((QA/'manual-evidence.json').read_text(encoding='utf-8')):
        path=ROOT/row['file'];path.parent.mkdir(parents=True,exist_ok=True)
        if not path.exists():
            with urllib.request.urlopen(urllib.request.Request(row['url'],headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as response:data=response.read()
            assert hashlib.sha256(data).hexdigest()==row['sha256'],'Official manual changed: review model rules before updating.'
            path.write_bytes(data)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256']
        text='\f'.join(p.extract_text(extraction_mode='layout') for p in PdfReader(path).pages)
        (QA/(row['sku']+'-manual.txt')).write_text(text,encoding='utf-8',newline='\n')
        print('LOCAL_MANUAL_CACHE_READY',row['sku'])

if __name__=='__main__':main()
