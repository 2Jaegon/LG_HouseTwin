from research import *
for name in ['washer-ranking','dryer-ranking']:
    f=OUT/'shared/references'/(name+'.html');raw=f.read_text('utf8');s=P.rsc(raw)
    print(name,len(raw),len(s));print([k for k in set(re.findall(r'"([a-zA-Z][a-zA-Z0-9]+)":',raw+s)) if any(t in k.lower() for t in ['rank','product','model'])][:70])
    for word in ['FX25','RD20','ajax','categoryId','rankingList']:
        print(word,[raw[max(0,m.start()-80):m.start()+180] for m in list(re.finditer(word,raw))[:2]])
