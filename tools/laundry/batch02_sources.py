"""Exact-source audit for the next dryer batch; never registers models by photo count."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,urllib.request,hashlib,re
from expansion_r6 import ROOT,MODELS,dump
QA=ROOT/'docs/laundry/expansion-60/batch-02'
SKUS=['RD25VSR','RD25ESER','RD25TSR','RD20WNR','RD21GSGR','RD25GSGR','RD20GNGR','RD20KNR','RD25ASR','RD25ISR','RD25IS']

def get(sku):
    base=MODELS/'shared/references/expansion-60-20261207/products'
    candidates=list(base.glob(sku+'.*'))
    assert len(candidates)==1,(sku,'Exact full sales-code directory must resolve uniquely')
    directory=candidates[0]
    url='https://www.lge.co.kr/support/product-'+sku
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as h:data=h.read();resolved=h.url
    support=directory/'support-current.html';support.write_bytes(data)
    links=sorted(set(re.findall(r'https://gscs-b2c\.lge\.com/open/downloadFile\?fileId=[A-Za-z0-9_-]+',data.decode('utf-8'))))
    if not links:return {'sku':sku,'support_url':url,'manual_verified':False,'reason':'No exact-model current manual download link found'}
    manual=directory/'manual-current.pdf'
    with urllib.request.urlopen(urllib.request.Request(links[0],headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as h:pdf=h.read()
    assert pdf.startswith(b'%PDF');manual.write_bytes(pdf)
    return {'sku':sku,'url':links[0],'file':manual.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(pdf).hexdigest(),'checked_at':'2026-12-07','exact_support_link_verified':True,'support_source':{'url':url,'resolved_url':resolved,'file':support.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(data).hexdigest(),'checked_at':'2026-12-07'},'model_rules_reviewed':False}

def main():
    QA.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=5) as pool:rows=list(pool.map(get,SKUS))
    dump(QA/'manual-evidence.json',rows)
    print('BATCH02_EXACT_MANUALS',len(rows),'missing',sum(not r.get('exact_support_link_verified') for r in rows))

if __name__=='__main__':main()
