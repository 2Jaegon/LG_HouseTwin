"""Extract the same preview parts used by Blender into explicit CAD recipes.
No Fusion export is claimed by this preparation step.
"""
import ast,json
from pathlib import Path
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
tree=ast.parse((R/'tools/water/blender_expand.py').read_text('utf8'))
loop=next(n for n in tree.body if isinstance(n,ast.For))
branch=next(n for n in loop.body if isinstance(n,ast.If) and ast.unparse(n.test)=='reuse' and any(isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='fixed' for t in x.targets) for x in n.orelse))
code=compile(ast.fix_missing_locations(ast.Module(body=branch.orelse,type_ignores=[])),'blender-preview-parts','exec')
rows=json.loads((M/'shared/expansion-manifest.json').read_text('utf8'))['products'];count=0
for row in rows:
 sku=row['sku'];family=row['family']
 if sku in ['WD522MC','WU523ACB','WU923ACB']:continue
 reuse='WD522MC' if family=='slim522' else 'WU523ACB' if family=='single' else 'WU923ACB' if family.startswith('dual') else None
 parts=[]
 def box(name,size,center,mat,parent=None,bevel=3):
  assert all(v>0 for v in size)
  parts.append(dict(name=name,size_xyz_mm=size,center_xyz_mm=center,assembly=parent,material_role=mat,edge_radius_preview_mm=bevel,detail_verified=False))
 if reuse is None:exec(code,dict(row=row,family=family,box=box,empty=lambda n:n,finish='sku_finish',dark='dark_polymer',steel='nozzle_metal'))
 recipe=dict(sku=sku,units='mm',up='+Z',front='-Y',source='same parameter expressions as blender_expand.py',reuse_candidate_sku=reuse,parts=parts,appearance_verified=False,native_cad_generated=False,notes=['Preview geometry only; not manufacturer CAD','No guessed hose endpoints, external tanks or installation limits','Edge radii and part proportions are estimates','Color family form equivalence remains a verification item'] )
 (M/sku/'source/cad-recipe.json').write_text(json.dumps(recipe,ensure_ascii=False,indent=2),'utf8');count+=1
assert count==27
print('Prepared 27 recipes; Fusion execution still required')
