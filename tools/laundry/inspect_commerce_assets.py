from commerce_research import ROOT,DEST,P,fetch,dump
import json,re,struct
def main():
    for sku in ['FG24EN','RG20GN','KG24E-20G']:
        e=json.loads((DEST/(sku+'.json')).read_text('utf8'));spec=e.get('initialSpecData') or {};print(sku,'SPEC',json.dumps([{ 'label':u['tabLabel'],'items':{i['name']:i['value'] for s in u.get('sections',[]) for i in s['items'] if any(k in i['name'] for k in ['크기','출시','색상'])}} for u in spec.get('units',[])],ensure_ascii=False))
        stream=P.rsc((DEST/(sku+'.html')).read_text('utf8'))
        keys=sorted(set(re.findall(r'"([^"\n]+)"\s*:',stream)))
        print(sku,'KEYS',[k for k in keys if any(t in k.lower() for t in ['price','delivery','component','bundle'])][:65])
        media=e.get('allMedias') or [];folder=DEST/sku;gallery=[]
        for i,m in enumerate([x for x in media if x.get('type')=='IMAGE'][:12]):
            url=m['url'];url='https://static.lge.co.kr'+url if url.startswith('/') else url.replace('www.lge.co.kr/kr/images/','static.lge.co.kr/kr/images/')
            try:gallery.append({**fetch(url,folder/f'{i:02}.jpg'),'alt':m.get('alt')})
            except Exception as exc:print('IMAGE',sku,i,str(exc))
        dump(folder/'gallery.json',gallery)
    base=ROOT.parent/'housetwin-redesign/_reference/LG_P3_digitaltwin/apps/web/models/products'
    for sku in ['FG24EN','RG20KN','RG20VN','RG20WN']:
        data=(base/(sku+'.glb')).read_bytes();n=struct.unpack_from('<I',data,12)[0];g=json.loads(data[20:20+n]);print('BASE',sku,len(data),'NODES',[x.get('name') for x in g.get('nodes',[])][:40],'MATS',[x.get('name') for x in g.get('materials',[])])
if __name__=='__main__':main()
