from pathlib import Path
import json,hashlib,base64,html,zipfile
R=Path(__file__).resolve().parents[2];D=R/'docs/water/WU923ACB-review'
score=json.loads((D/'appearance-score.json').read_text('utf8'))
refs={}
parts=['<!doctype html><meta charset="utf-8"><title>WU923ACB 외관 비교</title><style>body{font:16px sans-serif;max-width:1200px;margin:auto}table{width:100%;border-collapse:collapse}td,th{border:1px solid #aaa;padding:8px}img{width:100%;background:white}h2{margin-top:36px}</style><h1>WU923ACB 공식 사진 / v9 / 인쇄 수정 후</h1><p>47.5/100점 확보 · 15점 미검수 · 외관 불합격. 사진 방향 및 암 자세 근사이며 제조사 카메라·조명 보정값은 미공개입니다. 설치 정확도 비율이 아닙니다.</p>']
def embed(p):return '<img src="data:image/'+('jpeg' if p.suffix=='.jpg' else 'png')+';base64,'+base64.b64encode(p.read_bytes()).decode()+'">'
for view,n in [('front','06'),('side','02'),('threequarter','01'),('controls','05')]:
 p=R/'docs/water/references-v9'/f'WU923ACB-{view}.jpg';url=f'https://static.lge.co.kr/kr/images/water-purifiers/md10017839/gallery/medium{n}.jpg';refs[view]=dict(url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
 parts+=['<h2>'+view+'</h2><p><a href="'+url+'">LG 공식 사진</a></p><table><tr><th>공식</th><th>v9</th><th>수정 후</th></tr><tr>'+''.join('<td>'+embed(x)+'</td>' for x in [p,D/'before'/f'{view}.png',D/'after'/f'{view}.png'])+'</tr></table>']
parts+=['<h2>하부 본체</h2><p>170×420×410mm 유지. 비교할 공식 외관 사진 미확보. 연결부를 확인한 형상으로 취급하지 않습니다.</p><div style="width:400px">'+embed(D/'after/lower.png')+'</div><h2>고정 배점 채점</h2><table><tr><th>항목</th><th>점수 / 5</th><th>근거</th></tr>']
for r in score['rows']:parts+=['<tr><td>'+r['criterion']+'</td><td>'+str(r['points'] if r['points'] is not None else '미검수')+'</td><td>'+html.escape(r['reason'])+'</td></tr>']
parts+=['</table><p>최종 GLB SHA256: '+score['changes']['new_glb_sha256']+'</p>']
(D/'comparison.html').write_text('\n'.join(parts),'utf8');(D/'official-gallery.json').write_text(json.dumps(refs,indent=2),'utf8')
# Complete the two newly created, not-yet-delivered archives with portable comparison evidence.
deliveries=json.loads((D/'delivery.json').read_text('utf8'))
for entry in deliveries:
 p=Path(entry['path']);assert p.parent==R.parent and p.name.startswith('HouseTwin-WU923ACB-')
 with zipfile.ZipFile(p) as z:contents={n:z.read(n) for n in z.namelist() if n!='manifest.json'}
 for name in ['comparison.html','official-gallery.json']:contents['qa/'+name]=(D/name).read_bytes()
 manifest=[dict(path=n,bytes=len(b),sha256=hashlib.sha256(b).hexdigest()) for n,b in contents.items()]
 temp=p.with_suffix('.pending.zip')
 with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
  for n,b in contents.items():z.writestr(n,b)
  z.writestr('manifest.json',json.dumps(manifest,indent=2))
 with zipfile.ZipFile(temp) as z:
  assert z.testzip() is None
  for row in manifest:assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256']
 temp.replace(p);entry.update(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),files=len(manifest))
(D/'delivery.json').write_text(json.dumps(deliveries,ensure_ascii=False,indent=2),'utf8')
print('comparison and ZIP manifests verified')
