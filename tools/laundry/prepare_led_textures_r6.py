"""Exact FG/RG static LED crops plus a generated radial dial finish, with provenance."""
import json,math
from PIL import Image
from expansion_batch12 import ROOT,MODELS,QA,SKUS,GROUPS,dump,digest
def main():
 rows=[]
 for s in SKUS:
  cp=MODELS/s/'metadata/contract.json';c=json.loads(cp.read_text(encoding='utf-8'));src=MODELS/'shared/references/commerce-r3'/s/'10.jpg';box=[650,430,882,500] if s=='FG24EN' else [650,428,880,499];im=Image.open(src).crop(box);dest=MODELS/'groups'/GROUPS[s]/'source'/('control-'+s+'.png');im.save(dest)
  ref={'source_file':src.relative_to(ROOT).as_posix(),'source_sha256':digest(src),'official_url':c['sources']['product']['url'],'source_checked_at':c['sources']['product']['checked_at'],'crop_px':box,'source_image_size_px':list(Image.open(src).size),'texture_size_px':list(im.size),'texture_file':dest.relative_to(ROOT).as_posix(),'texture_sha256':digest(dest),'aspect_preserved':True,'static_reference_display':True,'engineering_dimensions_verified':False}
  c.setdefault('appearance_interface',{}).update(control_profile='plain_dial_right_led',source={'file':src.relative_to(ROOT).as_posix(),'sha256':digest(src)},control_texture=ref,additional_required_render_views=['door-inner-detail.png','latch-detail.png']);c['finish']['cabinet_hex_approx']='#15191b';c['qa'].update(appearance_revision='r6-batch12',appearance_closed_score=None,appearance_open_score=None,editor_verified=False,physical_installation_approved=False,release_gate='legacy_appearance_improvement_in_review');dump(cp,c);rows.append(ref|{'sku':s})
 im=Image.new('RGB',(512,512));px=im.load()
 for y in range(512):
  for x in range(512):
   r=math.hypot(x-255.5,y-255.5);a=math.atan2(y-255.5,x-255.5);v=int(17+8*(.5+.5*math.cos(3*a))**8+2*math.sin(r*12));px[x,y]=(v,v+1,v+2)
 for gid in GROUPS.values():im.save(MODELS/'groups'/gid/'source'/'mechanical-dial-brush.png')
 dump(QA/'control-texture-evidence.json',{'rows':rows,'dial_finish':'Generated radial brush bitmap, display estimate; no measured LG material claim.','cad_files_modified':False});print('TWO_EXACT_LED_TEXTURES_PREPARED')
if __name__=='__main__':main()
