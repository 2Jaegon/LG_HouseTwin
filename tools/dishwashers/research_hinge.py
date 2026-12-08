"""Fresh official sources, exact support links and bounded negative hinge findings."""
from research import *
from concurrent.futures import ThreadPoolExecutor
DEST=OUT/'shared/references/toe-hinge-20261204'
URLS={
 'guide.html':'https://www.lge.co.kr/story/user-guide/dishwashers-install-guide',
 'faq.html':'https://www.lge.co.kr/story/useful-tip/dishwashers-faq',
 'door-trouble.html':'https://www.lge.co.kr/support/solutions-20150948936664',
 'b2b-20261112.pdf':'https://www.lge.co.kr/kr/ebook/2026/november/b2b/b2b/catImage/668/20261112_b2b_catalogue.pdf',
 'overseas-sliding-hinge.html':'https://www.lg.com/lt/appliances/tips-and-guides/integrated-dishwashers-vs-freestanding-dishwashers',
}
IMAGES=['recommend-list01-08.png','recommend-list04-08-01.png','recommend-list04-08-02.png']
for n in IMAGES:URLS[n]='https://www.lge.co.kr/kr/story/user-guide/images/dishwashers-install-guide/'+n
for sku in ['DUE4BGL1E','DUE6BGL1E','DEE6BGE']:URLS['support-'+sku+'.html']='https://www.lge.co.kr/support/product-'+sku
ids=json.loads((OUT/'shared/references/manuals/extraction.json').read_text('utf8'))
for id in ids:URLS['manual-'+id+'.pdf']='https://gscs-b2c.lge.com/open/downloadFile?fileId='+id

def main():
    DEST.mkdir(parents=True,exist_ok=True)
    def fetch(item):
        name,url=item
        try:
            b,final=get(url);p=DEST/name;p.write_bytes(b)
            if p.suffix=='.pdf':assert b.startswith(b'%PDF'),name
            return {'file':p.relative_to(ROOT).as_posix(),'url':url,'resolved_url':final,'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b),'checked_at':'2026-12-04'}
        except Exception as e:return {'file':None,'url':url,'sha256':None,'error':str(e),'checked_at':'2026-12-04'}
    with ThreadPoolExecutor(max_workers=5) as pool:rows=list(pool.map(fetch,URLS.items()))
    for row in rows:
        if row.get('error'):continue
        p=ROOT/row['file']
        if p.suffix=='.pdf' and p.name.startswith('manual-'):
            old=OUT/'shared/references/manuals'/p.name.removeprefix('manual-')
            row['same_bytes_as_20261202']=hashlib.sha256(old.read_bytes()).hexdigest()==row['sha256']
        elif p.name in IMAGES:
            row['same_bytes_as_20261202']=hashlib.sha256((OUT/'shared/references/guide-images'/p.name).read_bytes()).hexdigest()==row['sha256']
    supports=[]
    for sku in ['DUE4BGL1E','DUE6BGL1E','DEE6BGE']:
        s=(DEST/('support-'+sku+'.html')).read_text('utf8');title=re.search('<title>(.*?)</title>',s,re.S)
        urls=sorted(set(html.unescape(u) for u in re.findall(r'href="([^"]+)"',s) if 'gscs-' in u and any(t in u for t in ['downloadFile','main.html'])))
        supports.append({'sku':sku,'title':html.unescape(title[1]) if title else None,'linked_manuals':urls})
    report={'date':'2026-12-04','official_sources':rows,'support_rechecks':supports,
      'bounded_finding':'No exact-SKU numeric hinge axis, axis-translation curve or angle-indexed lower-door sweep found in reviewed Korean support manuals, guide, help article and catalogue dishwasher pages. This does not assert that no internal LG drawing exists.',
      'hinge_axis_mm':None,'angle_position_curve':None,'actual_maximum_angle_deg':None,
      'usable_evidence':'DU/DE guide color-cell toe cutting chart; height adjustment note; tilted toe troubleshooting.',
      'rejected_transfer':[{'file':'overseas-sliding-hinge.html','reason':'Different market and panel-ready DB273TX example; no exact Korean DUE/DEE linkage. Cannot assign its sliding mechanism or stated angle to these SKUs.'}],
      'queries':['site:lge.co.kr 식기세척기 걸레받이 문 열림 힌지 간섭','site:lge.co.kr 식기세척기 힌지 도면','site:gscs-b2c.lge.com 식기세척기 걸레받이 힌지','site:lge.co.kr DUE6BGL1E 힌지','site:lge.co.kr DEE6BGE 힌지','site:lg.com dishwasher hinge trajectory plinth installation drawing','site:lg.com DB sliding hinge dishwasher installation']}
    dump(DEST/'evidence.json',report)
    print(json.dumps({'official_downloads':sum(not r.get('error') for r in rows),'same_manuals':sum(r.get('same_bytes_as_20261202') is True for r in rows if r.get('file') and '/manual-' in r['file']),'supports':supports},ensure_ascii=False))

if __name__=='__main__':main()
