"""Reopen the four actual STEP exports in new documents, preserving other work."""
from pathlib import Path
import adsk.core,adsk.fusion,json,time
R=Path(__file__).resolve().parents[2]
def run(_):
 app=adsk.core.Application.get()
 for model in ['M272PR34BL','M272PR34BR','RSK221JVPL','RSK221JVPR']:
  m=R/'models/lg'/('kimchi-refrigerators'if model.startswith('RSK')else'refrigerators')/model;report=json.loads((m/'qa/fusion-source.json').read_text('utf8'));p=m/'source/v1'/(model+'-v1.step');doc=app.importManager.importToNewDocument(app.importManager.createSTEPImportOptions(str(p)));doc.activate();design=adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
  for attempt in range(100):
   adsk.doEvents();design.computeAll();count=design.rootComponent.bRepBodies.count+sum(o.component.bRepBodies.count for o in design.rootComponent.allOccurrences)
   if count>=report['body_count']:break
   time.sleep(.1)
  bb=design.rootComponent.boundingBox;actual=[(bb.maxPoint.x-bb.minPoint.x)*10,(bb.maxPoint.z-bb.minPoint.z)*10,(bb.maxPoint.y-bb.minPoint.y)*10];expected=[554,1775,545 if model.startswith('RSK')else 565];assert all(abs(a-b)<.2 for a,b in zip(actual,expected)),(model,actual);report.update(STEP_reopened=True,STEP_reopened_body_count=count,STEP_reopened_whd_mm=actual);(m/'qa/fusion-source.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n');print('INTEGRATED_STEP_REOPENED',model,count)
