from research import *
from PIL import Image,ImageChops,ImageDraw
GROUPS=[('OV01','slim39',ORDER[:4]),('OV02','oven32',ORDER[4:10]),('OV03','old39',ORDER[10:13]),('OV04','black39',[ORDER[13]]),('OV05','builtin941',[ORDER[15]]),('OV06','builtin385',ORDER[16:18]),('OV07','builtinMZO',[ORDER[14]]),('OV08','builtinMZL',[ORDER[18]]),('OV09','sks',[ORDER[19]])]
COLORS={'카밍 에센스 화이트':'#eeefeb','에센스 화이트':'#eeefeb','카밍 베이지':'#e1ddcc','미스트 베이지':'#dcd4bf','카밍 핑크':'#d0b7b2','미스트 크림 화이트':'#e4dfd1','카밍 클레이 민트':'#b7c4b8','카밍 매트 블랙':'#222323','블랙':'#202122','스테인리스 + 블랙글라스':'#95999a','블랙 + 블랙 글라스':'#252627'}
def fact(value,source,datum,unit=None,grade='same_sku_official',page=None):return dict(value=value,unit=unit,evidence=grade,source=source,document_version=DATE if page is None else '2023-08',page=page,datum=datum)
def recipe(gid,kind,meta):
 w,h,d=[meta['outer_mm'][k]['value'] for k in ['w','h','d']];builtin=kind.startswith('builtin') or kind=='sks';parts=[]
 def box(name,lo,hi,mat='shell',parent='Body',bevel=1):
  assert all(b>a for a,b in zip(lo,hi)),name
  parts.append(dict(name=name,lo=lo,hi=hi,material=mat,parent=parent,bevel_mm=bevel))
 fw=w/2;front=-d/2;back=d/2;foot=0 if builtin else 14;face=front+21 if builtin else front;dz=34 if builtin else 28;door_bottom=7 if builtin else foot+4;door_top=h-(78 if builtin else 7)
 # Insertion dimensions are official only for the drawing-covered classic built-ins.
 bw=560 if kind in ['builtin941','builtin385'] else (w-36 if builtin else w);bh=448 if kind in ['builtin941','builtin385'] else h
 box('Shell_Left',[-bw/2,front+30,foot],[-bw/2+3,back,bh],'shell')
 box('Shell_Right',[bw/2-3,front+30,foot],[bw/2,back,bh],'shell')
 box('Shell_Top',[-bw/2,front+30,bh-3],[bw/2,back,bh],'shell')
 box('Shell_Back',[-bw/2,back-4,foot],[bw/2,back,bh],'shell')
 box('Floor_support',[-bw/2,front+30,foot],[bw/2,back,foot+5],'steel')
 cw=(440 if '32'in kind else 395) if not builtin else w-100
 ch=(235 if '32'in kind else 262) if not builtin else 270
 z0=foot+24;z1=min(z0+ch,door_top-15);rear=front+min(d-36,400)
 box('Cavity_Back',[-cw/2,rear,z0],[cw/2,rear+3,z1],'steel')
 box('Cavity_Left',[-cw/2-3,front+34,z0],[-cw/2,rear,z1],'steel')
 box('Cavity_Right',[cw/2,front+34,z0],[cw/2+3,rear,z1],'steel')
 box('Cavity_Floor',[-cw/2,front+34,z0-3],[cw/2,rear,z0],'steel')
 box('Cavity_Ceiling',[-cw/2,front+34,z1],[cw/2,rear,z1+3],'steel')
 for name,lo,hi in [('Mouth_Left',[-bw/2,front+dz,foot],[ -cw/2,front+dz+4,bh]),('Mouth_Right',[cw/2,front+dz,foot],[bw/2,front+dz+4,bh]),('Mouth_Top',[-cw/2,front+dz,z1],[cw/2,front+dz+4,bh]),('Mouth_Bottom',[-cw/2,front+dz,foot],[cw/2,front+dz+4,z0])]:box(name,lo,hi,'steel' if builtin or kind=='oven32' else 'charcoal')
 if builtin:
  box('Fixed_Control',[-fw,face,h-76],[fw,face+20,h],'finish')
  box('Front_Trim_Left',[-fw,face,0],[-fw+10,face+20,h],'finish')
  box('Front_Trim_Right',[fw-10,face,0],[fw,face+20,h],'finish')
  box('Front_Trim_Bottom',[-fw,face,0],[fw,face+20,6],'finish')
 if kind in ['slim39','oven32']:
  window=(-w*.40,w*.25,door_bottom+h*.33,door_top-h*.10)
 elif kind in ['old39','black39']:window=(-w*.41,w*.24,door_bottom+34,door_top-40)
 else:window=(-w*.31,w*.31,door_bottom+h*.22,door_top-h*.18)
 wx0,wx1,wz0,wz1=window
 # Door frame has a real opening and thickness; the glass remains a separate solid.
 for name,lo,hi in [('Door_Left',[-fw+2,face,door_bottom],[wx0,face+dz,door_top]),('Door_Right',[wx1,face,door_bottom],[fw-2,face+dz,door_top]),('Door_Top',[wx0,face,wz1],[wx1,face+dz,door_top]),('Door_Bottom',[wx0,face,door_bottom],[wx1,face+dz,wz0])]:box(name,lo,hi,'finish','Door',2)
 box('Door_Glass',[wx0,face+3,wz0],[wx1,face+7,wz1],'glass','Door',1)
 box('Door_Inner_Left',[-fw+10,face+dz-2,door_bottom+9],[wx0+4,face+dz+1,door_top-9],'charcoal','Door')
 box('Door_Inner_Right',[wx1-4,face+dz-2,door_bottom+9],[fw-10,face+dz+1,door_top-9],'charcoal','Door')
 # Handles are visual estimates and excluded from the official handle-free envelope.
 if builtin and kind!='sks':
  box('Handle_Left',[-w*.34,face-28,door_top-29],[-w*.31,face+1,door_top-11],'handle','Door',3)
  box('Handle_Right',[w*.31,face-28,door_top-29],[w*.34,face+1,door_top-11],'handle','Door',3)
  box('Handle_Grip',[-w*.34,face-31,door_top-27],[w*.34,face-20,door_top-13],'handle','Door',5)
 elif not builtin:box('Recessed_Grip',[-w*.42,face+1,door_top-5],[w*.42,face+17,door_top],'charcoal','Door',2)
 if not builtin:
  for x in [-w*.38,w*.38]:
   for y in [front+55,back-50]:box('Foot_'+str(x)+'_'+str(y),[x-9,y-9,0],[x+9,y+9,foot],'charcoal')
 # Independent datums and preview collision meshes are stored in the contract, not rendered.
 return dict(id=gid,kind=kind,official_mm=[w,h,d],parts=parts,front_mm=face,door_bottom_mm=door_bottom,door_top_mm=door_top,pivot_mm=[0,face+dz-1,door_bottom+2],cavity=dict(width=cw,bottom=z0,top=z1,rear=rear,front=front+34),window_mm=list(window),insertion_visual_mm=[bw,bh,d-21],geometry_evidence='official outer dimensions; photo-derived reconstruction details; physical mechanism unverified')
def main():
 groups=[];catalog=[]
 for gid,kind,skus in GROUPS:
  for sku in skus:
   e=json.loads((M/sku/'references/evidence.json').read_text('utf8'));s=e['specs'];src=e['product']['url'];builtin=sku in ORDER[14:];i=ORDER.index(sku)
   size=next((v for k,v in s.items() if k.startswith('제품 크기')),None)
   if sku=='MZ3217BGS':size='594 x 460 x 471'
   dims=[float(v) for v in re.findall(r'[\d.]+',size or '')[:3]];assert len(dims)==3,(sku,size)
   color=s.get('도어 색상') or s.get('색상') or ('블랙' if sku=='MZ3217BGS' else '미확인')
   suffix=e.get('full_model_code')
   if not suffix:
    raw=(M/sku/'references/support.html').read_text('utf8') if (M/sku/'references/support.html').exists() else ''
    suffix=next(iter(re.findall(sku+r'[.][A-Z0-9]{3,15}',raw)),None)
   month=re.sub(r'[^0-9]','',s.get('동일모델의 출시년월',''))[:6];month=month[:4]+'-'+month[4:] if len(month)==6 else None
   rule={'type':'builtin' if builtin else 'freestanding','placement_datum':'cabinet_front_and_support_plane' if builtin else 'bottom_support_plane','outer_front_is_not_insertion_width':builtin,'opening':None,'configuration':'oven_only','combination_exact_sku_required':True,'review_required':[]}
   if not builtin:rule['clearance_mm']={k:fact(v,src,{'top':'product top to overhead surface','left':'left outer side to obstacle','right':'right outer side to obstacle','rear':'rear outer plane to wall','height':'floor to support plane'}[k],'mm') for k,v in dict(top=200,left=100,right=100,rear=100,height=850).items()}
   elif kind in ['builtin941','builtin385']:
    u=json.loads((M/'shared/references/sources.json').read_text('utf8'))[0]['url'];rule['catalog_opening_mm']=fact([562,452,550],u,'clear opening, support top to aperture top; rear depth from cabinet face','mm',page=23)
    rule['opening']={'width':{'min':562,'max':566},'height':{'min':452,'max':454},'depth':{'min':550,'max':None},'source':u,'page':23,'version':'2023-08','datum':'same upper-cabinet drawing clear aperture; no additive clearance'}
    rule['product_insertion_mm']=fact([560,448,None],u,'inserted body; excludes 595 mm face flange','mm',page=23)
    rule['b2b_conflict']=fact([564,452,550],src,'B2B summary; same datum not verified; never intersect with drawing tolerance','mm');rule['review_required']+=['B2B width 564 vs drawing nominal 562; select exact installation drawing/configuration','lower-cabinet panel/vent-grille 15mm/rear 10mm routes require separate drawing review']
   else:rule['review_required']+=['exact SKU cabinet drawing applicability and reference planes unresolved']
   if sku in ['MZO38EBT','MZL94HBT']:rule['conflicting_pdp_clearance_text']=fact(s.get('설치환경'),src,'PDP text scope unresolved');rule['opening']=None
   if sku=='MZ3217BGS':
    rule.update(forbidden_locations=['base_cabinet'],required_location='tall_cabinet_middle',minimum_height_mm=850,configuration_options={'oven_only':[560,458,556],'with_LZ8811G':[560,595,556]},optional_component='LZ8811G',depth_conflict={'table_product_depth_mm':471,'drawing_product_depth_mm':559,'table_opening_depth_mm':556,'drawing_opening_depth_mm':550,'resolution':None},front_working_space_mm={'value':1500,'requirement':False,'classification':'user-provided catalogue convenience reference; precise page still unverified','source':None})
   unknown=dict(value=None,evidence='unverified',reason='No exact-SKU dimensioned mechanism or same-physical-unit measurement',next_action='Measure floor/front datum, hinge path, handle and tray sweep on exact unit')
   m=dict(schema_version=1,sku=sku,full_model_code=fact(suffix,src,'LG sales suffix (support exact SKU if B2B)'),name=e.get('identity',{}).get('modelDisplayName') or 'LG 광파오븐 '+sku,sequence=i+1,channel=e['channel'],current_consumer_purchase_verified=bool(e.get('identity') and sku!='MZ3217BGS'),release_month=fact(month,src,'same-model release month'),requested_release_month=MONTHS[i],ranking={'rank':RANKS[i],'checked_at':DATE,'basis':'user-supplied LG today ranking, microwave-inclusive, not sales volume','independently_verified':False},geometry_group=gid,visual_kind=kind,outer_mm={k:fact(v,src,'official overall '+k+('; handle excluded' if kind in ['builtin941','builtin385'] else '; handle inclusion unverified'),'mm') for k,v in zip(['w','h','d'],dims)},weight_kg=fact(float(s['무게 (kg)']) if s.get('무게 (kg)') else None,src,'net product weight','kg'),finish={'name':color,'hex_approx':COLORS.get(color,'#262729'),'shell_hex_approx':COLORS.get(s.get('외관 색상','스테인리스'), '#a6aaac'),'evidence':'official color name; screen-estimated RGB'},power={k:fact(s.get(k),src,k) for k in ['정격전압','소비전력 (W)']},door={'type':fact(s.get('도어형태') or ('Pull-Down' if sku=='MZ3217BGS' else None),src,'door opening direction'),'official_max_deg':unknown.copy(),'official_pivot_mm':unknown.copy(),'official_axis_translation_mm':unknown.copy(),'official_front_projection_mm':unknown.copy(),'auto_open_supported':fact(sku=='MZ3217BGS',src,'one-touch automatic initial opening feature')},motion={'preview_only':True,'max_deg':90,'auto_initial_deg':10 if sku=='MZ3217BGS' else None,'states':['closed','manual','fully_open']+(['auto_initial'] if sku=='MZ3217BGS' else []),'evidence':'photo-based preview; never used for real installation pass'},installation=rule,source={'product':e['product'],'specs_locator':'exact SKU PDP spec unit or B2B spec li; original HTML retained'},asset={'file':'lg-ovens/'+sku+'.glb','unit':'m','up':'+Y','front':'+Z','origin':'bottom center'},qa={'appearance_closed_score':None,'appearance_open_score':None,'physical_motion_pass':False,'editor_pass':False})
   dump(M/sku/'metadata/contract.json',m);catalog.append(m)
  representative=skus[0];meta=next(v for v in catalog if v['sku']==representative);rec=recipe(gid,kind,meta);dump(M/'groups'/gid/'recipe.json',rec);groups.append(dict(id=gid,kind=kind,skus=skus,representative=representative,reuse_basis='saved exact-SKU front/oblique/open photos reviewed; visualization family only, not hardware or installation equivalence'))
 dump(M/'shared/geometry-groups.json',groups);dump(R/'integration/ovens/catalog-delta.json',{'products':catalog,'merge_policy':'target keys only; preserve every non-target key'})
 dump(D/'progress.json',{'branch':'oven/20-skus-20261203','stage':'evidence_and_recipes','last_completed_sku':None,'next_sku':'MLJ39HW','unknown_evidence':['all exact hinge paths and maximum angles','SKS depth datum conflict','MZO38EBT/MZL94HBT cabinet rules'],'resume':['python -X utf8 tools/ovens/prepare.py','Fusion execute tools/ovens/fusion_build.py','Blender --background --python tools/ovens/blender_build.py'],'artifacts':'models/lg/ovens'})
 print('CONTRACTS',len(catalog),'VISUAL_GROUPS',len(groups))
if __name__=='__main__':main()
