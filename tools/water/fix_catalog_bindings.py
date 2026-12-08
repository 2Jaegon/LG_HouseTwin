from pathlib import Path
p=Path(__file__).with_name('water_service.py');s=p.read_text('utf8')
s=s.replace("m['dimensions']['value'] if m['placement']!='under_sink' else [48,264,188]",'catalog_dimensions(m)')
s=s.replace('for sku,m in CONTRACTS.items() if not any','for sku,m in CONTRACTS.items() if purchase_eligible(m) and not any')
p.write_text(s,'utf8')
