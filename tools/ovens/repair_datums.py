"""Correct the reconstructed front datum without changing any official fact."""
from research import *
def main():
 rows=[]
 for p in (M/'groups').glob('*/recipe.json'):
  r=json.loads(p.read_text('utf8'))
  if r.get('front_datum_repaired'):continue
  builtin=r['kind'].startswith('builtin') or r['kind']=='sks';shift=-21 if builtin else 6.5;original=r['front_mm'];r['front_mm']+=shift;r['pivot_mm'][1]+=shift;r['front_datum_repaired']=True;r['datum_repair_mm']=shift;r['official_envelope_front_mm']=-r['official_mm'][2]/2
  for part in r['parts']:
   if part['parent']=='Door' or part['name']=='Fixed_Control' or part['name'].startswith('Front_Trim'):
    for k in ['lo','hi']:part[k][1]+=shift
  if not builtin:
   w,h,d=r['official_mm'];kx,kz,rad=(w*.405,h*.623,15) if r['kind']=='slim39' else ((w*.145,h*.898,16) if r['kind']=='oven32' else (w*.405,h*.40,15))
   r['parts'].append({'name':'CAD_Dial_Envelope','lo':[kx-rad,original,kz-rad],'hi':[kx+rad,original+7,kz+rad],'material':'charcoal','parent':'Door','bevel_mm':1})
  dump(p,r);rows.append({'group':r['id'],'shift_mm':shift,'official_values_modified':False})
 dump(D/'datum-corrections.json',rows);print('DATUM_RECIPES_CORRECTED',len(rows))
if __name__=='__main__':main()
