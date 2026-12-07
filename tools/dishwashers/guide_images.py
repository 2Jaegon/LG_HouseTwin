from research import *

def main():
    shared=OUT/'shared/references';raw=(shared/'guide.html').read_text('utf8')
    paths=sorted(set(re.findall(r'(?:src|data-src)="([^"]*dishwashers-install-guide[^"?]+\.(?:png|jpg|svg))',raw)))
    wanted=[p for p in paths if any(v in p for v in ['detail0','recommend-list01-0','recommend-list04-0']) and '/m-' not in p]
    def one(p):
        u=urljoin('https://www.lge.co.kr',p)
        try:return download(u,shared/'guide-images'/Path(p).name)
        except Exception as exc:return {'url':u,'error':str(exc)}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:records=list(pool.map(one,wanted))
    dump(shared/'guide-images/index.json',records);print(len(records),'official guide diagrams archived')

if __name__=='__main__':main()
