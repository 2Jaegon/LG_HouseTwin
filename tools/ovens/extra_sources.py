from research import *
from bs4 import BeautifulSoup
from PIL import Image,ImageDraw
def main():
 sku='MZ3217BGS';f=M/sku/'references';url='https://www.lge.co.kr/kr/business/sks/lightwave-oven.do'
 e=json.loads((f/'evidence.json').read_text('utf8'));e['product']=get(url,f/'sks.html');s=BeautifulSoup((f/'sks.html').read_text('utf8'),'html.parser');e['classic_text']=s.get_text(' ',strip=True);e['identity_verified']=sku in e['classic_text'];e['gallery']=[];e.pop('error',None)
 for i,img in enumerate(s.select('img')):
  src=img.get('src','');alt=img.get('alt','')
  if 'lightwave' in src.lower() or any(x in alt for x in ['광파','도어','오븐','스펙','치수']):
   try:e['gallery'].append({**get(urljoin(url,src),f/'gallery'/f'{i:02d}.jpg'),'alt':alt})
   except Exception:pass
 dump(f/'evidence.json',e)
 for sku in ORDER[15:18]:
  f=M/sku/'references';e=json.loads((f/'evidence.json').read_text('utf8'));s=BeautifulSoup((f/'product.html').read_text('utf8'),'html.parser');spec={}
  for dl in s.select('dl'):
   dt=dl.find('dt');dd=dl.find('dd')
   if dt and dd:spec[dt.get_text(' ',strip=True)]=dd.get_text(' ',strip=True)
  for tr in s.select('tr'):
   a=tr.find(['th','dt']);b=tr.find(['td','dd'])
   if a and b:spec[a.get_text(' ',strip=True)]=b.get_text(' ',strip=True)
  for li in s.select('li'):
   divs=li.find_all('div',recursive=False)
   if len(divs)==2:spec[divs[0].get_text(' ',strip=True)]=divs[1].get_text(' ',strip=True)
  e['specs']=spec;e['identity_verified']=sku in s.get_text(' ',strip=True);dump(f/'evidence.json',e)
 for sku in ORDER:
  e=json.loads((M/sku/'references/evidence.json').read_text('utf8'));gallery=[x for x in e['gallery'] if 'file'in x]
  if not gallery:continue
  sheet=Image.new('RGB',(1200,300*((len(gallery)+3)//4)),'#e9e8e5');d=ImageDraw.Draw(sheet)
  for j,x in enumerate(gallery):
   try:im=Image.open(R/x['file']).convert('RGB');im.thumbnail((292,270));xx=(j%4)*300;yy=(j//4)*300;sheet.paste(im,(xx+(300-im.width)//2,yy+20));d.text((xx+8,yy+3),sku+' '+Path(x['file']).name,fill='black')
   except Exception:pass
  dest=D/'references'/f'{sku}.jpg';dest.parent.mkdir(parents=True,exist_ok=True);sheet.save(dest)
if __name__=='__main__':main()
