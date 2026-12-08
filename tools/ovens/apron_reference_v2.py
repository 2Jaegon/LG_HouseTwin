from research import *
from PIL import Image
for sku in ORDER[4:10]:
 p=M/sku/'references/gallery/07.jpg';im=Image.open(p).convert('RGB');w,h=im.size;out=M/sku/'source/inner-apron-label.jpg';im.crop((round(w*.108),round(h*.229),round(w*.892),round(h*.282))).save(out,quality=95)
 e=json.loads((M/sku/'references/evidence.json').read_text('utf8'));ref=next(v for v in e['gallery']if v.get('file','').endswith('/07.jpg'))
 dump(M/sku/'metadata/inner-label-reference-v2.json',{'sku':sku,'source':ref,'crop_fraction':[.108,.229,.892,.282],'derived_file':out.relative_to(R).as_posix(),'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'use':'visible exact-SKU inner instruction label; no mechanism measurements inferred'})
 print('INNER_LABEL_EXTRACTED',sku)
