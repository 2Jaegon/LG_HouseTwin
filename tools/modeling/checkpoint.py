"""Update recoverable WIP state from actual on-disk deliverables."""
from pathlib import Path
import sys,json,hashlib
repo=Path(__file__).resolve().parents[2]; sku='G646GBB341.AKOR'
m=repo/'models/lg/refrigerators'/sku
stage=sys.argv[1]
def dump(p,d): p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf-8')
state=json.loads((repo/'docs/modeling/progress.json').read_text('utf-8'))
x=state['models'][sku]; x['status']='WIP: '+stage; x['complete']=False
x['last_completed_stage']=stage; x['scores_are_reference_review_not_physical_accuracy']=True
outputs=[]
for folder in ['source/v2','web']:
 for p in sorted((m/folder).glob('*')):
  if p.suffix in ['.blend','.f3d','.step','.glb']:
   outputs.append({'path':str(p.relative_to(repo)).replace('\\','/'),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
x['outputs']=outputs
if stage=='closed exterior revised':
 x['remaining']=['Hollow liner and model-specific fittings','Independent door and drawer motion','KnockOn lamp states','Fresh GLB import comparison','Fusion re-open parameter edit/revert','Independent viewer controls','90/100 closed and open gates not achieved']
dump(repo/'docs/modeling/progress.json',state)
lineage=json.loads((m/'metadata/lineage.json').read_text('utf-8'))
lineage['changes'].append({'stage':stage,'outputs':outputs})
dump(m/'metadata/lineage.json',lineage)
(repo/'docs/modeling/NEXT.md').write_text('# Resume\n\nCurrent SKU: '+sku+'\n\nLast saved stage: '+stage+'. Status WIP; no completion or physical accuracy claim.\n\nCurrent files are in `models/lg/refrigerators/'+sku+'/source/v2/`; exported files are in `web/`.\n\nNext work:\n\n'+''.join('- '+s+'\n' for s in x['remaining'])+'\nRead `progress.json`, `references/sources.json`, `qa/checklist.json` and Git status before resuming. Do not rerun the exterior builder over interior progress.\n',encoding='utf-8')
print('checkpoint',stage,len(outputs),'saved files')
