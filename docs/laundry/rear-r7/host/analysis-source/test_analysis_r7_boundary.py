"""Read-only source analysis by exercising isolated fixture documents; not part of shipped payload."""
import copy,json
from pathlib import Path
from core.models import MeasuredDims
from .test_laundry_stack_service import home,state,stack

def test_report_existing_preview_height_boundaries(home):
 svc,pid,lower,upper,room=home
 a,b=[svc.catalog.get(sku) for sku in ['FX25GAR','RD20ENER']]
 report={'source_manifest':'22ecff92a68d326cdb9b599cb4464ac42e32db9d6f97b9bd523fdbdb3e7392f3','isolated_fixture_only':True,'actual_host_changed':False,'source_changed':False,
  'body_height_sum_mm':a.product_dims_mm.h+b.product_dims_mm.h,'preview_gap_mm':15,'upper_catalog_top_clearance_mm':b.clearance_mm.top,'cases':[]}
 original=state(svc,pid)
 for ceiling in [1970,1980,1990,1995,2000,2030,2045,2060]:
  current=copy.deepcopy(room)
  for wall in current.walls:wall.measured=MeasuredDims(height_m=ceiling/1000,by='technician')
  svc._save_room(pid,current)
  result=stack(home,dry_run=True)
  checks=result['review'].get('checks',[])
  report['cases'].append({'measured_ceiling_mm':ceiling,'ok':result['ok'],'review_status':result['review']['status'],'compatibility':result['review']['compatibility'],
   'mounting':result['review']['mounting'],'preview':result['review']['preview'],'blocking_checks':[r for r in checks if r.get('status')=='blocked']})
  assert state(svc,pid)==original
 output=Path(__file__).resolve().parents[5]/'docs/laundry/rear-r7/host/stack-preview-boundary-analysis.json'
 output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 print(json.dumps(report,ensure_ascii=False))
