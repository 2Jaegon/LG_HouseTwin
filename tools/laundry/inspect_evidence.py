from research import *
for sku in ['RD20ENER','FX25GAR','KX25GA20ENR','KX25EA20ENR','RG18EN','KX24KN-20KR','KG24E-20G']:
    s=P.rsc((OUT/sku/'references/product.html').read_text('utf8'));print(sku)
    print([(k,len(list(P.values(s,k)))) for k in set(re.findall(r'"([a-zA-Z][a-zA-Z0-9]+)":',s)) if any(t in k.lower() for t in ['sale','order','stock','status','release','kit','bundl','productinfo'])])
    for t in ['modelStatusCode','WMKIT','modelReleaseDate']:
        print(t,[s[max(0,m.start()-100):m.start()+190] for m in list(re.finditer(t,s))[:3]])
