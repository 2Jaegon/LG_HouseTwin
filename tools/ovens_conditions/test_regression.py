from pathlib import Path
R=Path(__file__).resolve().parents[2]
for name in ['test_service.py','test_planner.py']:
 code=(R/'tools/ovens'/name).read_text('utf8').replace('docs/ovens/','docs/ovens-conditions/').replace('==20','==len(CONTRACTS)').replace("'exact_skus':20","'exact_skus':len(CONTRACTS)").replace("'whole_kitchen_cases':20","'whole_kitchen_cases':len(CONTRACTS)").replace("'single_wall_cases':20","'single_wall_cases':len(CONTRACTS)").replace("'recommendation_adapter_exact_skus':20","'recommendation_adapter_exact_skus':len(CONTRACTS)")
 code=code.replace("result['checks'][-1]", "next(c for c in result['checks'] if c['id']=='door.physical_sweep')")
 exec(compile(code,name,'exec'),{'__file__':__file__,'__name__':'__main__'})
