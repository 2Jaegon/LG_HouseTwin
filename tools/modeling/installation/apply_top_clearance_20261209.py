"""Apply only the ceiling recommendation visually confirmed on both PDF editions p17."""
from pathlib import Path
import json,hashlib,copy,re,shutil,importlib.util
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/top-clearance-20261209';OLD=R/'docs/modeling/installation-20261204'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists()and p.suffix=='.json'and read(p)==v:return
 p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
def main():
 intake=read(D/'intake.json');pages=read(D/'official-page-retrieval.json');linked=read(D/'linked-source-retrieval.json');reg=read(OLD/'registry.json');found={'B053S14.AKOR','B053W14.AKOR','B103S14.AKOR'};reviews=[]
 for record in pages:
  if not record.get('retrieved'):continue
  raw=R/record['file']
  if raw.suffix!='.html':continue
  safe=D/'references'/(record['label']+'-links.json')
  write(safe,dict(source_url=record['url'],retrieved='2026-12-09',http_status=record['http_status'],source_response_sha256=record['sha256'],download_links=record['download_links'],exact_model=record['label'].replace('-support',''),scope='Exact model support link provenance only; no numeric rule extracted from page scripts.'))
  cache=R/'tmp/top-clearance-html'/raw.name;cache.parent.mkdir(exist_ok=True);assert raw.resolve().is_relative_to((D/'references').resolve());assert not cache.exists();raw.rename(cache);record.update(file=safe.relative_to(R).as_posix(),sha256=sha(safe),raw_response_sha256=record['sha256'],raw_capture_is_temporary=True);record.pop('contexts',None)
 write(D/'official-page-retrieval.json',pages)
 for m in intake['models']:
  sku=m['sku'];model=sku.split('.')[0];canonical=R/m['model_path'];entry=next(x for x in pages if x['label']==model+'-support');assert entry['retrieved'];profile=next(x for x in m['profiles']if x['id']==m['default_profile']);old_pdf=next((x for x in profile['sources']if x['file'].endswith('.pdf')),None)
  source_id='Uh1622XSqisK71yA5nyNA'if sku in found else'E794v6oUVdki3dfQRf3SzQ'if model.startswith('A202')else'RakoXGr3MaBjKpKaELnQ'if '135'in model else'M6RS1JvZBOTYhW7azBmo1g';online=next(x for x in linked if x['url'].endswith(source_id));assert online['retrieved']
  item=dict(sku=sku,date='2026-12-09',status='official_general_recommendation_registered'if sku in found else'needs_verification',top_mm=100 if sku in found else None,exact_support=dict(url=m['support'],file=entry['file'],sha256=entry['sha256']),fresh_online_archive=dict(url=online['url'],sha256=online['sha256'],extracted_HTML=online['extracted_HTML']),installation_guide=dict(url='https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide',exact_SKU_numeric_top_mapping_found=False),physical_installation='needs_verification',full_physical_sweep_verified=False)
  if sku in found:
   pdf=canonical/'references/manual/MZtKFUFDpyYUOg55iw.pdf';assert pdf.is_file()
   remote=next(x for x in linked if x['url'].endswith('MZtKFUFDpyYUOg55iw'));assert sha(pdf)==remote['sha256'];assert remote['url']in entry['download_links'];render=D/'references/pages/2c60096a62aa-p17.png';assert render.is_file()
   source=dict(category='official_exact_support_linked_manual_general_troubleshooting',url=remote['url'],support_url=m['support'],file=pdf.relative_to(R).as_posix(),sha256=sha(pdf),page=17,render=render.relative_to(R).as_posix(),document='MFL69140220 Rev.06_240623',locator='고장 신고 전 확인하기 > 냉장 & 냉동 > 주위 공간',reviewed='2026-12-09',scope='Ceiling100mm recommendation for general cooling; not whole airflow or physical installation approval')
   item.update(source=source,corroborating_old_PDF_page=17,corroborating_online_topic='ko-kr/topics/topic_25.html',corroborating_online_noise_topic='ko-kr/topics/topic_28.html',reason='천장과 좌우 벽면에서 최소10cm를 유지하라는 문구를 두 PDF 판본17쪽에서 직접 확인하고 최신 지원 연결 온라인 설명서와 대조함')
  else:
   assert old_pdf;item['installation_manual']=old_pdf;item['reason']='검토한 정확 모델 지원 연결 PDF·온라인 설치/문제 해결 항목에서 상단 방열 간격의 명시적인 숫자를 찾지 못함. 미발견 범위에 한정하며 제조사 내부 규격 부재를 단정하지 않음.'
   if '135'in model:item['separate_lid_diagram_note']='설치 도해 E1448mm는 뚜껑이 열린 총 높이이며 닫힌 제품 위쪽 방열 간격이 아님. 상단 방열값으로 바꾸거나 경첩을 역산하지 않음.'
   elif not model.startswith('A202'):item['separate_lid_diagram_note']='설치 도해 E1570mm는 뚜껑이 열린 총 높이이며 상단 방열 간격이 아님. 정확한 전체 경로/설치 적합은 별도 확인 필요.'
  reviews.append(item)
  for name in ['installation-layout.json','delivery-manifest.json']:
   before=D/'before'/sku/name
   if not before.exists():before.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(canonical/'metadata'/name,before)
  write(canonical/'metadata/top-clearance-review.json',item);contract=read(R/m['contract']);p=next(x for x in contract['profiles']if x['id']==contract['default_profile'])
  if sku in found:
   assert p['id']=='manual_general'and p['clearances_mm']['top']in[None,100];p['clearances_mm']['top']=100;p['evidence']['top']=copy.deepcopy(item['source'])
   if not any(x.get('sha256')==item['source']['sha256']and x.get('page')==17 for x in p['sources']):p['sources'].append(copy.deepcopy(item['source']))
   if not any(x['id']=='top_general_cooling_recommendation'for x in p['conditions']):p['conditions'].append(dict(id='top_general_cooling_recommendation',label='상단100mm는 정확 모델 설명서의 일반 냉각 문제 해결 권고값 · 전체 환기/현장 설치 승인은 별도'))
   contract['revision']='2026-12-09-top-clearance-supplement';write(R/m['contract'],contract);next(c for c in reg['models']if c['sku']==sku)['contract_sha256']=sha(R/m['contract'])
  else:assert p['clearances_mm']['top']is None
  mf=read(canonical/'metadata/delivery-manifest.json');mf['top_clearance_review']=dict(path='metadata/top-clearance-review.json',sha256=sha(canonical/'metadata/top-clearance-review.json'),status=item['status']);mf['installation_layout']['contract']['sha256']=sha(R/m['contract']);write(canonical/'metadata/delivery-manifest.json',mf)
 write(OLD/'registry.json',reg);write(D/'review.json',dict(date='2026-12-09',reviewed_models=10,registered_top_recommendations=3,remaining_unknown=7,new_global_top_numeric_count=40,physical_installation_verified=0,models=reviews));print('TOP_SUPPLEMENT_APPLIED',len(found),'UNKNOWN',7)
if __name__=='__main__':main()
