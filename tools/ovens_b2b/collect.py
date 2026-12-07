"""Recollect public exact-SKU evidence. Existing files are not replaced.
Raw official HTML/PDFs are local research inputs, not included in delivery ZIPs.
"""
from common import *
import urllib.request
from bs4 import BeautifulSoup
def get(url,p):
 if not p.exists():
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as response:data=response.read()
  p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 return {'url':url,'file':p.relative_to(R).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size,'checked_at':DATE,'raw_in_delivery_zip':False}
def main():
 refs=D/'references';rows=[]
 rows.append(get('https://www.lge.co.kr/uploads/kr/business/product/xml/retrieveXmlProductList_CT00020102.xml',refs/'catalog-products.xml'))
 for sku in ORDER:
  m=json.loads((M/sku/'metadata/contract.json').read_text('utf8'))
  rows.append(get(m['source']['product']['url'],refs/(sku+'.html')));rows.append(get('https://www.lge.co.kr/support/product-'+sku,refs/(sku+'-support.html')))
  rows.append(get(m['source']['manual']['url'],refs/(sku+'-manual-0.pdf')))
  soup=BeautifulSoup((refs/(sku+'.html')).read_bytes(),'html.parser')
  img=next(i for i in soup.select('img') if (sku+' 1') in i.get('alt',''));rows.append(get('https://www.lge.co.kr'+img['src'],refs/(sku+'-front.jpg')))
 dump(D/'source-availability.json',{'records':rows,'public_purchase_counter':'Indexed source observation in selection.json; live direct request unavailable, never fabricated from other SKUs','raw_pdfs_html_local_only':True});print('B2B_PUBLIC_EVIDENCE_RECORDED',len(rows))
if __name__=='__main__':main()
