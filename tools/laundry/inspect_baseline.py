from pathlib import Path
import bpy,json
R=Path(__file__).resolve().parents[2];base=R.parent/'LG-Official-Appliances-20261122/handoffs'
records=[]
for name,rel in [('washer','LG-CONTINUATION-20261124-b27/freestanding/FX25'),('dryer','LG-CONTINUATION-20261124-b26-r1/freestanding/RD20')]:
    p=base/rel/'blender'/('FX25.blend' if name=='washer' else 'RD20.blend')
    bpy.ops.wm.open_mainfile(filepath=str(p))
    rows=[{'name':o.name,'type':o.type,'dimensions':list(o.dimensions),'location':list(o.location),'parent':o.parent.name if o.parent else None,'materials':[m.name for m in o.data.materials] if o.type=='MESH' else []} for o in bpy.data.objects]
    records.append({'kind':name,'path':str(p),'objects':rows})
out=R/'docs/laundry';out.mkdir(parents=True,exist_ok=True);(out/'baseline-inspection.json').write_text(json.dumps(records,indent=2),'utf8');print(json.dumps(records,indent=2))
