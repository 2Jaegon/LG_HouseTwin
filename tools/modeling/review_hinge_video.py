"""Read official linked motion media; extracts review frames, no generated images."""
from pathlib import Path
import urllib.request,hashlib,sys,subprocess,json
r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(r/'tmp/motion-media-deps'))
import imageio_ffmpeg
exe=imageio_ffmpeg.get_ffmpeg_exe();out=r/'tmp/hinge-video';out.mkdir(exist_ok=True)
sources={key:'https://static.lge.co.kr/kr/images/refrigerators/md10780841/'+name for key,name in [('zero','ZEROHINGE_SWING.mp4'),('auto','AUTOCLOSING_SWING.mp4')]}
records=[]
for key,url in sources.items():
 p=out/f'{key}.mp4'
 if not p.exists():p.write_bytes(urllib.request.urlopen(url,timeout=60).read())
 probe=subprocess.run([exe,'-hide_banner','-i',str(p)],capture_output=True,text=True,encoding='utf-8',errors='replace');print(key,probe.stderr[:2200])
 subprocess.run([exe,'-y','-i',str(p),'-vf','fps=2,scale=690:-1',str(out/f'{key}-%03d.png')],check=True,capture_output=True)
 records.append({'key':key,'url':url,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size,'scope':'Official exact-model product page links this family demonstration; not an engineering linkage drawing'})
(out/'sources.json').write_text(json.dumps(records,indent=2)+'\n','utf-8');print(json.dumps(records))
