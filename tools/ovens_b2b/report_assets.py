from common import *
from PIL import Image,ImageOps,ImageDraw,ImageFont
def main():
 out=D/'visual';out.mkdir(exist_ok=True);font=ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',22)
 def fit(im,size):
  if im.mode=='RGBA':bg=Image.new('RGBA',im.size,'white');bg.alpha_composite(im);im=bg.convert('RGB')
  else:im=im.convert('RGB')
  return ImageOps.contain(im,size)
 for sku in ORDER:
  im=Image.open(D/'references'/(sku+'-front.jpg'));box=(269,55,835,689) if sku==ORDER[0] else (247,66,853,665);reference=im.crop(box)
  plate=Image.new('RGB',(1500,920),'white');draw=ImageDraw.Draw(plate)
  for x,title,im in [(0,'정확 SKU 공식 사진',reference),(750,'공식 외형 치수 기준 재구성',Image.open(M/sku/'qa/front.png'))]:
   draw.text((x+25,18),title,font=font,fill='#202d40');im=fit(im,(700,825));plate.paste(im,(x+(750-im.width)//2,65+(825-im.height)//2))
  plate.save(out/(sku+'-closed-comparison.jpg'),quality=95)
  ref=Image.open(D/'references'/(sku+'-manual-0-p18.png')).crop((45,470,356,770));plate=Image.new('RGB',(1500,850),'white');draw=ImageDraw.Draw(plate)
  for x,title,im in [(0,'정확 SKU 설명서 18쪽 구조 도해',ref),(600,'문+서랍 독립 미리보기',Image.open(M/sku/'qa/both-open.png'))]:
   width=600 if x==0 else 900;draw.text((x+20,18),title,font=font,fill='#202d40');im=fit(im,(width-35,755));plate.paste(im,(x+(width-im.width)//2,65+(755-im.height)//2))
  plate.save(out/(sku+'-open-comparison.jpg'),quality=95)
 print('B2B_COMPARISONS_WRITTEN')
if __name__=='__main__':main()
