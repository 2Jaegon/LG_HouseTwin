"""Exact-SKU combinations only; never promotes market counters to LG sales totals."""
from common import *
from bs4 import BeautifulSoup
import copy,re,shutil

def main():
 refs=D/'references';xml=refs/'catalog-products.xml';s=BeautifulSoup(xml.read_bytes(),'xml')
 products={p.find('PRODUCT_NAME').get_text():p for p in s.find_all('PRODUCT') if p.find('PRODUCT_CATEID').get_text()=='CT00020130'}
 existing={p.parent.parent.name for p in M.glob('*/metadata/contract.json') if p.parent.parent.name not in ORDER}
 remaining=sorted(set(products)-existing);assert remaining==sorted(ORDER),remaining
 baseline=D/'preserved-baseline.json'
 if not baseline.exists():dump(baseline,{'base_commit':'ce1969a','files':{p.relative_to(R).as_posix():sha(p) for sku in sorted(existing) for p in (M/sku).rglob('*') if p.is_file() and any(k in p.parts for k in ['source','web','metadata']) and p.suffix not in ['.blend1','.blend2']}})
 ranking_url='https://m.gmarket.co.kr/n/minishop/taeyoungg/list?isShopCategory=false&lcode=100000008'
 selection={'checked_at':DATE,'official_catalog_xml':{'url':'https://www.lge.co.kr/uploads/kr/business/product/xml/retrieveXmlProductList_CT00020102.xml','sha256':sha(xml)},'official_catalog_unique_skus':sorted(products),'excluded_already_modeled':sorted(set(products)&existing),'selected':ORDER,'selection_reason':'All two remaining exact SKUs in the reviewed official B2B category feed. Warming-drawer combinations; not two new oven-only bodies.','purchase_order':{'platform':'Gmarket','seller':'태영가전 / taeyoungg','source_url':ranking_url,'observation':'public search-index snapshot, crawled about 4 days before check; direct live counter unavailable','current_live_counter_verified':False,'industry_sales_rank_verified':False,'comparable_listing_counters':[{'sku':ORDER[0],'purchase_count':10},{'sku':ORDER[1],'purchase_count':2}],'method':'Same storefront listing counters determine work priority only. Do not aggregate listings, equate to national/B2B market sales or imply a measurement period.'}}
 dump(D/'selection.json',selection);groups=[]
 for seq,sku in enumerate(ORDER,21):
  base,bg,gid=BASES[sku];folder=M/sku
  for sub in ['metadata','source','web','qa','references']:(folder/sub).mkdir(parents=True,exist_ok=True)
  raw=refs/(sku+'.html');soup=BeautifulSoup(raw.read_bytes(),'html.parser');specs={}
  for li in soup.select('.spec-info li, .spec-list li'):
   children=[x.get_text(' ',strip=True) for x in li.find_all(recursive=False)]
   if len(children)>=2:specs[children[0]]=children[1]
  # Keep full visible exact-SKU spec text as evidence even if markup changes.
  spec_text=[li.get_text(' ',strip=True) for li in soup.select('.spec-info li, .spec-list li')]
  assert all(any(value in t for t in spec_text) for value in ['595 x 596 x 575','564 x 597 x 580','3,200']),sku
  source='https://www.lge.co.kr/kr/business/product/builtin/cooking-list/lg-'+sku
  manual_id='u3rCWN8x19EEjk8MqvyRQ' if sku==ORDER[0] else 'TNvcSSBiTz4UVwyVB39hw'
  manual_url='https://gscs-b2c.lge.com/open/downloadFile?fileId='+manual_id
  version='MFL67233153 Rev.06_090525' if sku==ORDER[0] else 'MFL67233154 Rev.08_090426'
  m=copy.deepcopy(json.loads((M/base/'metadata/contract.json').read_text('utf8')))
  fact=lambda value,datum,unit=None:{'value':value,'unit':unit,'evidence':'same_sku_official','source':source,'document_version':DATE,'page':None,'datum':datum}
  support=(refs/(sku+'-support.html')).read_text('utf8')
  codes=sorted(set(re.findall(re.escape(sku)+r'\.[A-Z0-9]+',support)))
  m.update(sku=sku,name='LG 디오스 빌트인 광파오븐 '+sku+' · 워밍드로어 포함',sequence=seq,channel='LG B2B exact-SKU warming-drawer combination',geometry_group=gid,visual_kind='builtin_warmer385' if sku==ORDER[0] else 'builtin_warmer941')
  m['full_model_code']=fact(codes[0] if len(codes)==1 else None,'exact support-page model suffix; unresolved if absent/ambiguous')
  m['ranking']={'rank':None,'checked_at':DATE,'basis':'same Gmarket storefront indexed listing counters; work priority only','purchase_priority':seq-20,'observed_listing_purchase_count':10 if sku==ORDER[0] else 2,'source':ranking_url,'independently_verified_live':False,'lg_market_sales_verified':False}
  m['release_month']=fact(None,'Release month not inferred from XML ship date');m['requested_release_month']=None
  m['b2b_feed_ship_date']=products[sku].find('PRODUCT_SHIP_DATE').get_text()
  m['outer_mm']={k:fact(v,'published combination overall '+k+'; depth handle/reference datum not qualified in PDP', 'mm') for k,v in zip('whd',[595,596,575])}
  m['weight_kg']=fact(None,'exact combination net weight unavailable','kg')
  m['power']={'정격전압':fact('220V / 60Hz','정격전압'),'소비전력 (W)':fact('3,200','combination published rated consumption'),'warmer_W':fact(400,'warming drawer rated power','W')}
  m['door']['type']=fact('Pull-Down','oven door direction; lower warming drawer translates separately')
  for key in ['official_max_deg','official_pivot_mm','official_axis_translation_mm','official_front_projection_mm']:assert m['door'][key]['value'] is None
  m['warmer']={'present':fact(True,'exact D SKU includes warming drawer'),'official_travel_mm':{'value':None,'evidence':'unverified','reason':'No exact dimensioned drawer travel or same-unit measurement'},'motion_type':{'value':'pull_out','evidence':'same_sku_official','source':manual_url,'page':15,'document_version':version,'datum':'illustrated drawer direction only'}}
  m['motion'].update(preview_only=True,warmer_preview=True,warmer_preview_travel_mm=200,warmer_travel_is_official=False)
  m['asset']['file']='lg-ovens/'+sku+'.glb'
  m['source']={'product':{'url':source,'resolved_url':source,'file':raw.relative_to(R).as_posix(),'sha256':sha(raw),'bytes':raw.stat().st_size,'checked_at':DATE},'specs_locator':'exact SKU B2B spec-list li','manual':{'url':manual_url,'version':version,'file':(refs/(sku+'-manual-0.pdf')).relative_to(R).as_posix(),'sha256':sha(refs/(sku+'-manual-0.pdf'))}}
  m['installation']={'type':'builtin','configuration':'oven_with_warming_drawer','placement_datum':'combination support plane and cabinet front','outer_front_is_not_insertion_width':True,'combination_exact_sku_required':True,'warmer_combination':True,'summary_opening_mm':fact([564,597,580],'PDP installation summary; not merged with manual upper/lower drawing','mm'),'manual_url':manual_url,'manual_version':version,'drawing_options':{'warmer-manual:upper:p14':{'locations':['upper_cabinet','tall_cabinet_middle'],'page':14,'width':{'min':562,'max':566},'height':{'min':589,'max':593},'depth':{'min':550,'max':None},'air_path_min_mm':45,'datum':'manual upper combination clear aperture from support board; no additive margin'},'warmer-manual:lower:p16-18':{'locations':['base_cabinet'],'page':'16-18','width':{'min':562,'max':566},'height':None,'depth':{'min':550,'max':None},'datum':'lower cabinet width/depth only; 597 mm support-to-countertop arrangement, 48 mm blocks, 645 mm cabinet, grille/panel datums require review'}},'physical_depth_conflict':True,'review_required':['PDP whole combination depth575 versus manual warmer body508+front21: datum unresolved','PDP installation564x597x580 versus upper manual562(+4)x589(+4)xminimum550 are separate datums/configurations','Lower cabinet support/angle, vent grille and decoration geometry must be checked independently','Exact drawer extension and simultaneous oven-door/drawer clearances unverified'],'required_configuration':'oven_with_warming_drawer'}
  m['qa']={'appearance_closed_score':None,'appearance_open_score':None,'physical_motion_pass':False,'editor_pass':False,'installation_complete_pass':False,'appearance_target_pass':False,'depth_physical_basis_confirmed':False}
  m['current_consumer_purchase_verified']=False
  dump(folder/'metadata/contract.json',m)
  dump(folder/'metadata/evidence.json',{'sku':sku,'spec_text':spec_text,'specs':specs,'base_visual_reuse':base,'reuse_basis':'exact manuals list base and D combination together; upper oven visual reconstruction reused, not manufacturer CAD equivalence certification','official_photos':{'file':(refs/(sku+'-front.jpg')).relative_to(R).as_posix(),'sha256':sha(refs/(sku+'-front.jpg'))},'installation_pages_reviewed':[14,15,16,17,18],'official_mechanism_numeric_values_added':0})
  # Published-envelope CAD stage; every shifted or added detail remains reconstructed.
  recipe=copy.deepcopy(json.loads((M/'groups'/bg/'recipe.json').read_text('utf8')))
  recipe.update(id=gid,official_mm=[595,596,575],base_sku=base,base_group=bg,kind=m['visual_kind'],front_mm=-287.5)
  for p in recipe['parts']:
   for k in ['lo','hi']:p[k]=[p[k][0],p[k][1]-53,p[k][2]+137]
  recipe['pivot_mm']=[recipe['pivot_mm'][0],recipe['pivot_mm'][1]-53,recipe['pivot_mm'][2]+137]
  recipe['door_bottom_mm']+=137;recipe['door_top_mm']+=137
  def box(name,lo,hi,parent='WarmerHousing',mat='shell'):recipe['parts'].append({'name':name,'lo':lo,'hi':hi,'parent':parent,'material':mat,'bevel_mm':.6})
  box('Warmer_case_bottom',[-278.5,-266.5,0],[278.5,287.5,2])
  for side in [-1,1]:
   x=-278.5 if side<0 else 276.5;box('Warmer_case_side_'+str(side),[x,-266.5,2],[x+2,287.5,137])
  box('Warmer_case_rear',[-278.5,285.5,2],[278.5,287.5,137])
  box('Warmer_case_top',[-278.5,-266.5,135],[278.5,287.5,137])
  box('Warmer_front',[-297.5,-287.5,0],[297.5,-266.5,133],'WarmerDrawer','finish')
  box('Warmer_pan_bottom',[-259,-266.5,13],[259,185,15],'WarmerDrawer','steel')
  for side in [-1,1]:
   x=-261 if side<0 else 259;box('Warmer_pan_side_'+str(side),[x,-266.5,15],[x+2,187,90],'WarmerDrawer','steel')
  box('Warmer_pan_back',[-259,185,15],[259,187,90],'WarmerDrawer','steel')
  for side in [-1,1]:
   x=-273 if side<0 else 267;box('Warmer_runner_'+str(side),[x,-230,25],[x+6,230,39],mat='steel')
  recipe['reconstruction_note']='Published envelope595x596x575; depth reference conflict retained. Reused oven CAD shifted137up/53forward, novel warming housing/drawer. Detail positions are visual estimates.'
  dump(M/'groups'/gid/'recipe.json',recipe);groups.append({'id':gid,'skus':[sku],'representative':sku,'kind':m['visual_kind'],'base_group_reused':bg,'new_combination_geometry':True})
 dump(D/'groups.json',groups)
 dump(D/'progress.json',{'branch':'oven/b2b-20261204','stage':'exact_sku_evidence_and_recipes_ready','selected':ORDER,'existing_skus_remodeled':0,'official_mechanism_confirmed':0,'next':'Fusion native exports then Blender combination reconstruction','base_checkpoint':'ce1969a'})
 print('B2B_PREPARED',ORDER)
if __name__=='__main__':main()
