from research import *
from PIL import Image,ImageDraw
def main():
 rows=[]
 for sku in ORDER:
  m=json.loads((M/sku/'metadata/contract.json').read_text('utf8'));e=json.loads((M/sku/'references/evidence.json').read_text('utf8'));idx=1 if sku in ORDER[:14] else 0
  g=[v for v in e['gallery'] if 'file'in v];src=next((v for v in g if Path(v['file']).stem==f'{idx:02d}'),g[0])
  if sku=='MZ3217BGS':src=next(v for v in g if Path(v['file']).stem=='21')
  im=Image.open(R/src['file']).convert('RGB');w,h=im.size;pix=im.load();spans=[]
  if sku=='MZO38EBT':crop=im.crop((round(w*.08),round(h*.196),round(w*.92),round(h*.835)))
  elif sku=='MZ3217BGS':
   # SKS official spec photo is a combined oven + optional drawer. Crop oven only.
   crop=im.crop((0,0,w,round(h*460/600)))
  else:
   for y in range(int(h*.12),int(h*.82)):
    xs=[x for x in range(int(w*.05),int(w*.95)) if max(pix[x,y])-min(pix[x,y])>20 or min(pix[x,y])<220]
    if xs:spans.append((max(xs)-min(xs),y,min(xs),max(xs)+1))
   maxspan=max(x[0] for x in spans);wide=[x for x in spans if x[0]>=maxspan*.98];top=min(x[1] for x in wide);best=max(wide);left,right=best[2:];width=right-left
   H=m['outer_mm']['h']['value']-(28 if sku in ORDER[:4] else (20 if sku in ORDER[10:14] else (14 if sku in ORDER[:14] else 0)));W=m['outer_mm']['w']['value'];bottom=min(h,round(top+width*H/W));crop=im.crop((left,top,right,bottom))
  out=M/sku/'source/front-photo-texture.jpg';out.parent.mkdir(parents=True,exist_ok=True);crop.save(out,quality=94)
  row={'sku':sku,'source':src,'derived':out.relative_to(R).as_posix(),'method':'cropped official front photograph for markings/finish; geometric surfaces and open interior are separate','sha256':hashlib.sha256(out.read_bytes()).hexdigest()};rows.append(row)
 sheet=Image.new('RGB',(1200,300*5),'#ecebe7');d=ImageDraw.Draw(sheet)
 for i,row in enumerate(rows):
  im=Image.open(R/row['derived']);im.thumbnail((280,260));x=(i%4)*300;y=(i//4)*300;sheet.paste(im,(x+(300-im.width)//2,y+25));d.text((x+10,y+5),row['sku'],fill='black')
 sheet.save(D/'references/front-textures.jpg');dump(D/'texture-provenance.json',rows)
if __name__=='__main__':main()
