from pathlib import Path
import json,time
R=Path(__file__).resolve().parents[2]
def run(context):
 import adsk.core
 app=adsk.core.Application.get();done=[]
 for sku in JOB['skus']:
  scope={'__file__':str(R/JOB.get('verification_script','tools/modeling/revise_selected_fusion.py')),'JOB':dict(sku=sku,exterior=JOB.get('exterior',False))}
  p=R/JOB.get('verification_script','tools/modeling/revise_selected_fusion.py');exec(compile(p.read_text('utf8'),str(p),'exec'),scope);scope['run']('')
  done.append(sku);(R/'tmp/priority-20261202/selected-cad-completed.json').write_text(json.dumps(dict(exterior=JOB.get('exterior',False),skus=done),indent=2),'utf8');app.activeDocument.close(False)
