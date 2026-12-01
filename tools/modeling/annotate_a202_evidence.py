"""Add source-scope notes without changing any source geometry or GLB bytes."""
from pathlib import Path
import json
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202S.AKOR'
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
p=m/'metadata/parts-motion.json';q=json.loads(p.read_text('utf8'))
for note in ['Hinge-side case relief and right liner return depth are reconstructed visible-clearance proxies, not manufacturer sections','Ice-form quantity and cell grid are illustrative from shared manual, not confirmed by an empty ice-compartment photograph','Clear-plastic alpha32percent is a rendering approximation, not measured optical transmission']:
 if note not in q['assumptions']:q['assumptions'].append(note)
reg=json.loads((m/'qa/motion-regression.json').read_text());q['file_open_envelopes_mm']={'G_width_at_software135':reg['open135_width_m']*1000,'F_max_sweep_0_135':reg['swept_0_135_depth_m']*1000,'does_not_confirm_factory_axis_or_angle':True};dump(p,q)
p=m/'metadata/materials.json';q=json.loads(p.read_text());q['opacity_status']='Photo-estimated alpha-blended plastic, not measured light transmission';q['clear_plastic_alpha']=.32;q['clear_edge_alpha']=.60;dump(p,q)
p=m/'references/sources.json';q=json.loads(p.read_text('utf8'));q['application_note']='G1025/F1160 used as public file-envelope comparison targets. Axis,135 cap, hinge-side relief, material opacity and hidden ice-form count remain reconstructed.';dump(p,q)
print('A202 provenance notes updated; source geometry and GLBs unchanged')
