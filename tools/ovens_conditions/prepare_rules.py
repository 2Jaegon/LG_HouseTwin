from common import *
import re
sys.path.insert(0,str(R.parent/'tmp/oven-pdf-runtime'));import pymupdf as fitz
def main():
 D.mkdir(exist_ok=True);baseline=R/'docs/ovens-installation/geometry-baseline.json';assert all(sha(R/p)==h for p,h in read(baseline).items())
 rows={}
 for p in sorted(M.glob('*/metadata/contract.json')):
  m=read(p);sku=m['sku'];rec=m['source'].get('manual');series=False
  if not rec:
   candidates=read(p.parent.parent/'references/manual-evidence-v2.json');rec=next((x for x in candidates if x.get('exact_sku_on_cover') and x.get('file')),None)
   if not rec:
    rec=next(x for x in candidates if x.get('file') and sku.startswith('MLJ32') and 'MLJ32 series' in fitz.open(R/x['file'])[0].get_text());series=True
  pdf=R/rec['file'];doc=fitz.open(pdf);assert series or sku in ''.join(doc[i].get_text() for i in range(min(3,len(doc))))
  texts=[x.get_text() for x in doc];cover=texts[0];version=' / '.join(x.strip() for x in cover.splitlines() if x.strip().startswith(('MFL','Rev.')));version=version or rec['version']
  def pages(term):return [i+1 for i,t in enumerate(texts[:20]) if term in t]
  source={'url':rec['url'],'version':version,'sha256':sha(pdf),'sku':sku,'evidence':'explicit_series_on_exact_sku_support' if series else 'exact_sku_official','support_url':rec.get('support_url'),'cover_scope':'MLJ32 series' if series else sku}
  builtin=m['installation']['type']=='builtin';socket=pages('전류 용량이');assert socket and pages('동시에 사용') and pages('220 V 전용')
  heat=pages('90도 이상');heat=heat or pages('90 °C');sks=sku=='MZ3217BGS'
  policy={'builtin':'documented_configurations_only' if builtin else 'prohibited_in_enclosed_storage','open_counter':('prohibited' if sks else 'not_established') if builtin else 'documented','source':{**source,'page':11 if builtin else 4}}
  rows[sku]={'source':source,'installation_policy':policy,'heat_min_c':90 if builtin and heat else None,'heat_pages':heat,'support_load_min_kg':50 if sks else None,'support_load_page':11 if builtin else None,'socket_voltage_v':220,'extension_min_a':int(re.search(r'전류\s*용량이\s*(\d+)\s*A',texts[4]).group(1)),'power_pages':[5,11 if not sks else 12],'simultaneous_high_load_prohibited':True,'simultaneous_page':pages('동시에 사용')[0],'under_cooktop':'prohibited' if sks else ('needs_exact_pair' if builtin else 'not_established'),'cooktop_page':11 if sks else (pages('설치 가능한 쿡탑')[-1] if m['installation'].get('warmer_combination') else pages('설치 가능한 쿡탑')[0]) if pages('설치 가능한 쿡탑') else None,'cooktop_family_candidates_only':['HK6','BG','BH','BHH','BEI3','BEH3','BEF3','BER3G','BEY3'] if builtin and not sks else [],'cooktop_exclusions':['BEY3GWT'] if builtin and not sks and not m['installation'].get('warmer_combination') else [],'unknowns':['official_door_axis_and_swept_path','tray_full_travel','service_extraction_envelope','circuit_breaker_and_concurrent_load','molding_and_toe_kick_geometry']}
 assert len(rows)==22;dump(M/'shared/installation-conditions-v2.json',{'schema_version':2,'date':'2026-12-04','models':rows,'permission_scopes':['cabinet_modification','back_panel_removal','ventilation_modification','electrical_work','support_reinforcement','molding_removal','toe_kick_modification','route_modification'],'evidence_policy':'공식 모델 요구와 현장 관측을 별도 보존. 공사 허용만으로 현재 충족 처리하지 않음.'})
 registry=M/'shared/combination-registry-v1.json'
 if not registry.exists():dump(registry,{'schema_version':1,'pairs':[],'note':'검토된 정확 두 SKU 조합 기록만 등록. 현재 미확인 조합을 허용하지 않음.'})
 dump(D/'source-audit.json',{'exact_skus':22,'models':rows,'raw_manuals_in_delivery':False});print('CONDITION_RULES_PREPARED',len(rows))
if __name__=='__main__':main()
