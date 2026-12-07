"""Protect official dimensions/rules/unknowns while allowing cosmetic material and preview edits."""
from pathlib import Path
import json,hashlib,inspect
from installation import evaluate,compatibility,reduce_status
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry';D=R/'docs/laundry';rows=[]
expected=json.loads((D/'history/r1/official-fields-freeze.json').read_text('utf8'))
for rel,digest in expected.items():
    m=json.loads((R/rel).read_text('utf8'));m.pop('qa',None);m.pop('finish',None);m['motion'].pop('preview',None);actual=hashlib.sha256(json.dumps(m,sort_keys=True,ensure_ascii=False).encode()).hexdigest();assert actual==digest,rel
    assert m['motion']['official_pivot_mm'] is None and m['motion']['official_max_angle_deg'] is None and m['motion']['official_handle_projection_mm'] is None and m['motion']['swept_envelope_official'] is None
    rows.append({'path':rel,'official_and_installation_fields_unchanged':True})
for name,digest in json.loads((D/'history/r1/installation-functions.json').read_text('utf8')).items():
    assert hashlib.sha256(inspect.getsource(globals()[name]).encode()).hexdigest()==digest,name
table=json.loads((M/'shared/compatibility.json').read_text('utf8'));old=json.loads((D/'history/r1/installation-freeze.json').read_text('utf8'));assert hashlib.sha256((M/'shared/compatibility.json').read_bytes()).hexdigest()==old['models/lg/laundry/shared/compatibility.json']
cs=[json.loads((M/s/'metadata/contract.json').read_text('utf8')) for s in ['FX25GAR','RD20ENER']];result=evaluate(cs,{'mode':'stacked','kit':'WMKITG'},{'space':{a:{'value_mm':5000,'source':'measured'} for a in ['width','height','depth']}},table)
assert result['installed_height_mm'] is None and result['preview_only'] and result['motion']['status']=='unknown' and result['site']['status']!='fit'
report={'passed':True,'official_dimensions_installation_rules_unchanged':True,'combination_table_unchanged':True,'formal_judgment_functions_unchanged':True,'new_actual_mechanical_values_supplied':False,'unknowns_still_block_fit':True,'cosmetic_preview_changes':['door center photo correction to550mm','rim enclosure radii303mm washer/300mm dryer','shader/texture/finish photo calibration'],'contracts':rows}
(D/'appearance-r2-installation-freeze.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print(json.dumps(report,ensure_ascii=False))
