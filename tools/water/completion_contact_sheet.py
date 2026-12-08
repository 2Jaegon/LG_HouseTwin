from pathlib import Path
import json
from PIL import Image,ImageDraw,ImageFont
R=Path(__file__).resolve().parents[2];D=R/'docs/water/completion-30';M=R/'models/lg/water-purifiers'
rows=json.loads((D/'material-results.json').read_text('utf8'));assert len(rows)==30
sheet=Image.new('RGB',(1200,1200),'white');draw=ImageDraw.Draw(sheet);font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16)
for i,r in enumerate(rows):
 s=r['sku'];p=M/s/'qa/completion-30'/('upper.png' if s.startswith('WU') else 'threequarter.png');im=Image.open(p).convert('RGB');im.thumbnail((200,212));x=(i%6)*200;y=(i//6)*240;sheet.paste(im,(x,y));draw.text((x+8,y+215),s,fill='black',font=font)
sheet.save(D/'30-model-preview.jpg',quality=92)
print('30 rendered final GLBs assembled; not an appearance acceptance sheet')
