from research import *
import html
records=[]
items={
 'set-kfg21enr8en':'https://www.lge.co.kr/product/all-in-one-laundry/kfg21enr8en?modelId=MD10805834&pdpType=PURCHASE',
 'fg24en-akor2':'https://www.lge.co.kr/product/washing-machines/fg24en-akor2',
 'washer-category':'https://www.lge.co.kr/product/washing-machines',
 'dryer-category':'https://www.lge.co.kr/product/dryers',
 'washer-ranking':'https://www.lge.co.kr/best-ranking/todays?categoryId=CT50000101',
 'dryer-ranking':'https://www.lge.co.kr/best-ranking/todays?categoryId=CT50000110',
}
for key,url in items.items():
    try:
        dest=OUT/'shared/references'/(key+'.html');row=fetch(url,dest);stream=P.rsc(dest.read_text('utf8'));row['model_info']=P.first(stream,'modelInfo',dict);row['status']=P.first(stream,'modelStatus',dict);row['buttons']=P.first(stream,'buttonStatus',dict);row['spec_units']=(P.first(stream,'initialSpecData',dict) or {}).get('units',[]);records.append({'id':key,**row})
    except Exception as exc:records.append({'id':key,'url':url,'error':str(exc)})
for sku in ['FX25GAR','RD20ENER']:
    try:
        folder=OUT/sku/'references';source=fetch('https://www.lge.co.kr/support/product-'+sku,folder/'support-current.html');raw=(folder/'support-current.html').read_text('utf8');links=list(dict.fromkeys(re.findall(r'https?[^\s"<>]+downloadFile[^\s"<>]*',html.unescape(raw))))
        records.append({'id':sku+'-current-support',**source,'download_links':links});print(sku,'download links',links[:10])
        old=ROOT.parent/'LG-Official-Appliances-20261122/handoffs'/('LG-CONTINUATION-20261124-b27/freestanding/FX25/metadata/FX25GAR.AKOR2.json' if sku=='FX25GAR' else 'LG-CONTINUATION-20261124-b26-r1/freestanding/RD20/metadata/RD20ENER.AKOR.json')
        meta=json.loads(old.read_text('utf8'));manual=meta['installation']['source'];url=manual['reference'];fileid=url.split('fileId=')[-1];linked=fileid in raw
        pdfsource=fetch(url,folder/'manual-baseline-current.pdf');records.append({'id':sku+'-manual',**pdfsource,'current_exact_support_link_verified':linked,'baseline_claim':manual,'baseline_rules':meta['installation']})
    except Exception as exc:records.append({'id':sku+'-manual','error':str(exc)})
dump(OUT/'shared/references/supplement.json',records)
print(json.dumps([{'id':x['id'],'status':x.get('status'),'error':x.get('error'),'current_manual_link':x.get('current_exact_support_link_verified')} for x in records],ensure_ascii=False))
