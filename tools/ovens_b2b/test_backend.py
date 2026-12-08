"""Run existing meaningful persistence/planner tests against all22 catalog entries.
Receipts and temporary databases stay separate from the delivered20-SKU QA.
"""
from common import *
for name in ['test_service.py','test_planner.py']:
 code=(R/'tools/ovens'/name).read_text('utf8').replace('docs/ovens/','docs/ovens-b2b/')
 code=code.replace('==20','==len(CONTRACTS)').replace("'exact_skus':20","'exact_skus':len(CONTRACTS)").replace("'whole_kitchen_cases':20","'whole_kitchen_cases':len(CONTRACTS)").replace("'single_wall_cases':20","'single_wall_cases':len(CONTRACTS)").replace("'recommendation_adapter_exact_skus':20","'recommendation_adapter_exact_skus':len(CONTRACTS)")
 scope={'__file__':str(Path(__file__)),'__name__':'__main__'}
 exec(compile(code,name,'exec'),scope)
