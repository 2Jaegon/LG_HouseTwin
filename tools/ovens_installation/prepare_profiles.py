"""Map reviewed exact-SKU official installation instructions to explicit layouts.
Never derives a per-side manufacturer clearance by halving an aperture difference.
"""
from pathlib import Path
import json,hashlib,sys,re,copy
R=Path(__file__).resolve().parents[2];M=R/'models/lg/ovens';D=R/'docs/ovens-installation';DATE='2026-12-04'
sys.path.insert(0,str(R.parent/'tmp/oven-pdf-runtime'));import pymupdf as fitz
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n','utf8')
def main():
 baseline=D/'geometry-baseline.json'
 if not baseline.exists():dump(baseline,{p.relative_to(R).as_posix():sha(p) for p in M.rglob('*') if p.is_file() and p.suffix.lower() in ['.blend','.glb','.f3d','.step']})
 rows=[]
 for path in sorted(M.glob('*/metadata/contract.json')):
  m=json.loads(path.read_text('utf8'));sku=m['sku'];rule=m['installation'];profiles=[]
  if rule['type']=='freestanding':
   evidence=json.loads((path.parent.parent/'references/evidence.json').read_text('utf8'));text=evidence.get('specs',{}).get('설치환경','');assert '20cm' in text and '10cm' in text and '85cm' in text,sku
   source={'url':m['source']['product']['url'],'version':m['source']['product']['checked_at'],'page':None,'raw_sha256':m['source']['product']['sha256']}
   profiles=[{'id':'guide:open','label':'일반형 · 개방 지지대','location':'open_counter','locations':['open_counter'],'configuration':'oven_only','kind':'freestanding','source':source,'clearances_mm':{k:v['value'] for k,v in rule['clearance_mm'].items()},'per_side_official_mm':{'left':100,'right':100},'uncertainties':['지지 발·하중·전원·실물 개폐는 별도 확인'],'datum':'제품 외측과 장애물 사이; 제품 상단부터 상부 장애물'}]
  else:
   if sku in ['MZ385EBTAD','MZ941CLCATD']:
    rec=m['source']['manual'];pdf=R/rec['file'];version=rec['version'];url=rec['url']
   else:
    rec=next(x for x in json.loads((path.parent.parent/'references/manual-evidence-v2.json').read_text('utf8')) if x.get('exact_sku_on_cover') and x.get('file'));pdf=R/rec['file'];doc=fitz.open(pdf);cover=doc[0].get_text();assert sku in ''.join(doc[i].get_text() for i in range(min(3,len(doc))))
    version=' / '.join(x.strip() for x in cover.splitlines() if x.strip().startswith(('MFL','Rev.')));url=rec['url']
   source={'url':url,'version':version,'page':None,'raw_sha256':sha(pdf)}
   if sku=='MZ3217BGS':
    for config,h in [('oven_only',458),('with_LZ8811G',595)]:
     profiles.append({'id':'guide:sks:'+config,'label':'SKS 키큰장 · '+('오븐 단독' if config=='oven_only' else 'LZ8811G 조합'),'location':'tall_cabinet_middle','locations':['tall_cabinet_middle'],'configuration':config,'kind':'builtin','source':{**source,'page':'11-12'},'aperture_mm':{'width':{'min':560,'max':None},'height':{'min':h,'max':None},'depth':{'min':556,'max':None}},'rear_channel_mm':50,'rear_channel_datum':'가구장 뒷면부터 벽까지 공기 순환 통로','front_projection_mm':None,'per_side_official_mm':{'left':None,'right':None},'support_height_min_mm':850,'back_hole_alternative_mm':100,'depth_reference_unresolved':True,'uncertainties':['제품 깊이471/도면559 기준면 미해결','측면 개별 최소값은 미공개; 개구 폭으로 검사','서랍 조합 형상은 별도 LZ8811G 모델 필요'],'datum':'키큰장 유효 개구와 지지면; 하부장/상부 쿡탑 설치 불가'})
   else:
    warmer=bool(rule.get('warmer_combination'));configuration='oven_with_warming_drawer' if warmer else 'oven_only'
    # Exact model is on each source cover. Modern beige/white units therefore
    # use their own drawings rather than inheriting another model's cabinet.
    for loc in ['upper','lower']:
     upper=loc=='upper';height=589 if warmer else 452
     profiles.append({'id':'guide:'+loc+(':+warmer' if warmer else ':oven'),'label':('키큰장·상부장' if upper else '하부장')+(' · 워밍드로어 포함' if warmer else ' · 오븐 단독'),'location':'tall_cabinet_middle' if upper else 'base_cabinet','locations':['tall_cabinet_middle','upper_cabinet'] if upper else ['base_cabinet'],'configuration':configuration,'kind':'builtin','source':{**source,'page':('14-15' if upper else '16-18') if warmer else ('11-12' if upper else '12-14')},'aperture_mm':{'width':{'min':562,'max':566},'height':{'min':height,'max':height+(4 if warmer else 2)} if upper else None,'depth':{'min':550,'max':None}},'rear_channel_mm':45 if upper else 10,'rear_channel_datum':'키큰장 후면 공기 통로' if upper else '오븐장 뒷면부터 벽까지; 제품 뒷면 이격과 다름','front_projection_mm':21,'per_side_official_mm':{'left':None,'right':None},'support_height_min_mm':850 if upper and not warmer else None,'back_hole_alternative_mm':100 if upper else None,'rear_cutout_alternative_mm':None if upper else {'depth':20,'width':540},'depth_reference_unresolved':warmer,'uncertainties':['개별 좌우 최소값 미공개: 삽입 본체560 mm와 유효 개구562~566 mm를 구분','하부장 받침·벤트그릴·판넬 기준은 별도 확인']+(['조합 깊이575와 상세508+21 기준면 미해결'] if warmer else []),'datum':'앞면 테두리595 mm는 삽입 폭이 아님; 장 유효 개구·후면 공기 통로 분리'})
   if sku in ['MZO38EBT','MZL94HBT']:
    rule['resolved_exact_sku_manual_scope']={'source':source,'explanation':'정확 SKU가 표지에 있는 설치 설명서의 장 도면을 확인. 일반형20/10cm PDP 문구를 장 안쪽 최소 이격으로 전용하지 않음.'}
  for p in profiles:
   if p['kind']=='builtin':p['insertion_body_mm']={'w':560,'h':None if rule.get('warmer_combination') else 448,'d':None if rule.get('warmer_combination') else 448} if sku!='MZ3217BGS' else {'w':None,'h':None,'d':None}
  rule['space_profiles']=profiles;rule['space_profile_revision']=1;dump(path,m)
  rows.append({'sku':sku,'type':rule['type'],'profiles':profiles,'official_mechanism_unchanged':True})
 assert len(rows)==22
 dump(D/'guide-audit.json',{'date':DATE,'exact_skus_reviewed':22,'freestanding':14,'builtin':8,'side_policy':'빌트인에 일반형100 mm를 복사하지 않음. 개구·삽입 본체·전면 플랜지를 구분하고 개별 좌우 최소값은 미확인으로 보존.','records':rows})
 print('INSTALLATION_GUIDES_MAPPED',len(rows),sum(len(x['profiles']) for x in rows))
if __name__=='__main__':main()
