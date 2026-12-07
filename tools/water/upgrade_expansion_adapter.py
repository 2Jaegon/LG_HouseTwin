from pathlib import Path
R=Path(__file__).resolve().parent
def edit(name,pairs):
 p=R/name;s=p.read_text('utf8')
 for a,b in pairs:
  assert a in s,(name,a);s=s.replace(a,b)
 p.write_text(s,'utf8')
edit('water_service.py',[
 ("class WaterCatalog", "def defaults(sku):\n return {**copy.deepcopy(DEFAULT),'elevation_mm':CONTRACTS[sku].get('default_elevation_mm',850)}\ndef travel(sku):\n v=CONTRACTS[sku].get('motion',{}).get('vertical_movement',{});return v.get('travel_mm',0) if v.get('enabled') else 0\ndef turn_limit(sku):\n r=CONTRACTS[sku].get('motion',{}).get('preview_range_deg');return r[1] if r else 0\nclass WaterCatalog"),
 ("m['placement']=='countertop' else [48,264,188]", "m['placement']!='under_sink' else [48,264,188]"),
 ("m['placement']=='countertop' else 'built_in'", "m['placement']!='under_sink' else 'built_in'"),
 ("source_checked_at='2026-12-04'", "source_checked_at=m['sales']['checked_at']"),
 ("sale_checked_at='2026-12-04'", "sale_checked_at=m['sales']['checked_at']"),
 ("**copy.deepcopy(DEFAULT),**x.get", "**defaults(x['sku']),**x.get"),
 ("**DEFAULT,**other.get", "**defaults(other['sku']),**other.get"),
 ("x.get('water_state',DEFAULT)", "x.get('water_state',defaults(x['sku']))"),
 ("(60 if x['sku']=='WD522MC' else 0)", "travel(x['sku'])"),
 ("180 if x['sku'] in ['WU523ACB','WU923ACB'] else 0", "turn_limit(x['sku'])"),
 ("w,h,d=m['dimensions']['value'];cx=x", "w,h,d=m.get('geometry_envelope_whd_mm',m['dimensions']['value']);cx=x"),
 ])
edit('water-controls.js',[
 ("export const WATER_SKUS=new Set(['WD522MC','WU523ACB','WU923ACB']);", "import {WATER_SKUS} from './water-catalog.js';\nexport {WATER_SKUS};"),
 ("if(placement.sku==='WD522MC'){", "if(data.contract.motion?.vertical_movement?.enabled){\n const maxTravel=data.contract.motion.vertical_movement.travel_mm;"),
 ('max="60" step="1"', 'max="${maxTravel}" step="1"'),
 ('최대 60mm','최대 ${maxTravel}mm'),
 ])
edit('setup_editor.py',[
 ("records=[]", "records=[]\nSKUS=sorted(p.parent.parent.name for p in (R/'models/lg/water-purifiers').glob('*/metadata/contract.json'))"),
 ('import { applyWaterPose, waterDiagnostics } from "./water-controls.js";', 'import { applyWaterPose, waterDiagnostics } from "./water-controls.js";\\nimport {WATER_SKUS,WATER_HEIGHTS} from "./water-catalog.js";'),
 ('["WD522MC","WU523ACB","WU923ACB"].includes(p.sku)?(p.water_state?.elevation_mm??850)', 'WATER_SKUS.has(p.sku)?(p.water_state?.elevation_mm??WATER_HEIGHTS[p.sku])'),
 ("for sku in ['WD522MC','WU523ACB','WU923ACB']:", "for sku in SKUS:"),
 ("source='Fusion -> Blender'", "source=json.loads((R/'models/lg/water-purifiers'/sku/'metadata/contract.json').read_text('utf8'))['asset']['source_pipeline']"),
 ("shutil.copy2(R/'tools/water/water-controls.js'", "shutil.copy2(R/'tools/water/water-catalog.js',OVER/'js/water-catalog.js')\nshutil.copy2(R/'tools/water/water-controls.js'"),
 ])
print('Expanded catalog and floor defaults wired; unknown motion stays disabled')
