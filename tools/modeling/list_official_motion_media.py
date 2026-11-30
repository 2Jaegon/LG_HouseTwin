from pathlib import Path
import re,json,html,sys
sys.stdout.reconfigure(encoding='utf-8')
r=Path(__file__).resolve().parents[2]
for key in ['guide','product']:
 s=(r/f'tmp/official-motion-{key}.html').read_text('utf-8')
 print(key)
 if key=='guide':
  for tag in re.findall(r'<img\b[^>]+>',s):
   if 'G646' in tag:print(html.unescape(tag))
 else:
  print('\n'.join(dict.fromkeys(re.findall(r'https?[^\s"<>]+(?:\.mp4|\.pdf)[^\s"<>]*',s))))
  for tag in re.findall(r'<(?:video|source)\b[^>]+>',s):print(tag)
