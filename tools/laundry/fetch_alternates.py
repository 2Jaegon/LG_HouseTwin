from research import *
for sku in ['FX25GAR','FX25EAR']:
    folder=OUT/sku/'references';url='https://www.lge.co.kr/product/washing-machines/'+sku.lower()+'-akor2'
    source=fetch(url,folder/'product-akor2.html');s=P.rsc((folder/'product-akor2.html').read_text('utf8'))
    d={'source':source,'model_info':P.first(s,'modelInfo',dict),'spec_units':(P.first(s,'initialSpecData',dict) or {}).get('units',[]),'status':P.first(s,'modelStatus',dict),'buttons':P.first(s,'buttonStatus',dict),'blocked':P.first(s,'isSalesBlocked',bool)}
    d['gallery']=[]
    for i,m in enumerate(x for x in (P.first(s,'allMedias',list) or []) if x.get('type')=='IMAGE'):
        image='https://static.lge.co.kr'+m['url'] if m['url'].startswith('/') else m['url']
        d['gallery'].append(fetch(image,folder/'gallery-akor2'/f'{i:02}.jpg'))
    for i,u in enumerate(d['spec_units']):
        if u.get('summaryImageUrl'):fetch('https://static.lge.co.kr'+u['summaryImageUrl'],folder/f'dimensions-akor2-{i}.jpg')
    dump(folder/'alternate-akor2.json',d);print(json.dumps({'sku':sku,'status':d['status'],'gallery':len(d['gallery'])},ensure_ascii=False))
