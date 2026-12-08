"""Review official linked motion media; no factory linkage inferred from pixels."""
from pathlib import Path
import sys, subprocess, urllib.request, hashlib, json
from PIL import Image, ImageOps, ImageDraw
R=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(R/'tmp/motion-media-deps'))
import imageio_ffmpeg
T=R/'tmp/drawer-path-media';T.mkdir(parents=True,exist_ok=True)
D=R/'docs/modeling/motion-self-collision-20261208/geometry-v3';D.mkdir(parents=True,exist_ok=True)
sources={
 'zero':'md10780841/ZEROHINGE_SWING.mp4',
 'storage':'md10780845/26_Subpoint_A_G646_071_pc.mp4',
 'main':'md10780846/26_G646_341_Main_Point.mp4',
}
rows=[]
for name,suffix in sources.items():
 url='https://static.lge.co.kr/kr/images/refrigerators/'+suffix
 p=T/(name+'.mp4')
 if not p.exists():
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=45) as response:p.write_bytes(response.read())
 ff=imageio_ffmpeg.get_ffmpeg_exe()
 subprocess.run([ff,'-y','-i',str(p),'-vf','fps=1,scale=690:-1',str(T/(name+'-%03d.png'))],check=True,capture_output=True)
 frames=sorted(T.glob(name+'-*.png'))
 for offset in range(0,len(frames),12):
  chosen=frames[offset:offset+12];sheet=Image.new('RGB',(1200,((len(chosen)+2)//3)*300),'white');draw=ImageDraw.Draw(sheet)
  for i,f in enumerate(chosen):
   x=(i%3)*400;y=(i//3)*300;im=ImageOps.contain(Image.open(f).convert('RGB'),(396,270));sheet.paste(im,(x+(400-im.width)//2,y+25));draw.text((x+5,y+5),f.name,fill='black')
  sheet.save(D/(name+'-sheet-'+str(offset//12)+'.jpg'),quality=94)
 rows.append(dict(name=name,url=url,cache=p.relative_to(R).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size,reference_product_page='https://www.lge.co.kr/product/refrigerators/g646mee021',applicability='Exact page linked G646 family demonstration; marketing rendering, not engineering measurement or exact freezer maximum',review='Frames extracted; visual review logged separately'))
 print('MEDIA_REVIEW_PREPARED',name,len(frames),p.stat().st_size,flush=True)
(D/'official-media.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n','utf8')
