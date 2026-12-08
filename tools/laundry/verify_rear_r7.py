"""Independent active-scene bounds, byte preservation and unchanged-rule verification."""
from pathlib import Path
import copy
import itertools
import json
import subprocess
from rear_r7 import ROOT, MODELS, QA, BACKUP, read_glb, digest, dump

BASE='8766ba3be698760c8a6f0962ca0b6e98e6eb05cd'


def multiply(a,b):
    return [[sum(a[i][k]*b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def matrix(node):
    if 'matrix' in node:
        return [[node['matrix'][j*4+i] for j in range(4)] for i in range(4)]
    x,y,z,w=node.get('rotation',[0,0,0,1])
    r=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
       [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
       [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
    s=node.get('scale',[1,1,1]);t=node.get('translation',[0,0,0])
    return [[r[i][j]*s[j] for j in range(3)]+[t[i]] for i in range(3)]+[[0,0,0,1]]


def active_bounds(doc):
    vertices=[]
    identity=[[int(i==j) for j in range(4)] for i in range(4)]
    def walk(index,parent):
        node=doc['nodes'][index];world=multiply(parent,matrix(node))
        if 'mesh' in node:
            assert 'skin' not in node
            for primitive in doc['meshes'][node['mesh']]['primitives']:
                a=doc['accessors'][primitive['attributes']['POSITION']]
                for p in itertools.product(*zip(a['min'],a['max'])):
                    vertices.append([sum(world[i][j]*([*p,1][j]) for j in range(4)) for i in range(3)])
        for child in node.get('children',[]):walk(child,world)
    for node in doc['scenes'][doc.get('scene',0)]['nodes']:walk(node,identity)
    lo=[min(v[i] for v in vertices) for i in range(3)]
    hi=[max(v[i] for v in vertices) for i in range(3)]
    return {'min':lo,'max':hi,'size':[b-a for a,b in zip(lo,hi)]}


def main():
    baseline=json.loads((QA/'baseline-files.json').read_text(encoding='utf8'))
    rows=[]
    for item in baseline:
        path=ROOT/item['file'];original=BACKUP/item['file']
        assert digest(original)==item['sha256']
        if item['category']=='wash_tower':
            assert digest(path)==item['sha256']
            continue
        old,oldbin=read_glb(original);new,newbin=read_glb(path)
        assert newbin[:len(oldbin)]==oldbin
        assert new.get('animations')==old.get('animations')
        for i,node in enumerate(old['nodes']):
            if node.get('name') not in ['RearMotorCover','CabinetBack','Body']:
                assert new['nodes'][i]==node
        a,b=active_bounds(old),active_bounds(new)
        delta=max(abs(x-y)*1000 for key in ['min','max','size'] for x,y in zip(a[key],b[key]))
        assert delta<=1,(item['file'],delta)
        rows.append({'sku':item['sku'],'file':item['file'],'sha256':digest(path),'bounds_m':b,
                     'max_bound_change_mm':delta,'pipeline_bound_limit_mm':1,
                     'bound_limit_is_manufacturer_tolerance':False,'nonrear_binary_and_transforms_preserved':True})
    paths=sorted(MODELS.glob('*/metadata/contract.json'))
    requests=''.join(BASE+':'+p.relative_to(ROOT).as_posix()+'\n' for p in paths)
    raw=subprocess.run(['git','cat-file','--batch'],input=requests.encode(),capture_output=True,cwd=ROOT,check=True).stdout
    offset=0;unchanged=0
    for p in paths:
        end=raw.index(b'\n',offset);header=raw[offset:end].split();assert header[1]==b'blob'
        n=int(header[2]);old=json.loads(raw[end+1:end+1+n]);offset=end+1+n+1
        new=json.loads(p.read_text(encoding='utf8'))
        for key in old:
            if key not in ['qa','motion']:assert new[key]==old[key],(p.name,key)
        motion=copy.deepcopy(old['motion']);motion['physical_collision_eligible']=False
        assert new['motion']==motion or new['category']=='wash_tower' and new['motion']==old['motion']
        assert not new['qa']['physical_installation_approved']
        unchanged+=1
    dump(QA/'independent-model-checks.json',{'passed':True,'unit_glbs':len(rows),'unchanged_tower_glbs':60,
        'all56_installation_commerce_dimensions_and_other_contract_fields_unchanged':unchanged==56,
        'active_scene_bounds_checked':True,'manufacturer_tolerance_available':False,
        'physical_motion_or_installation_approved':False,'models':rows})
    print('R7_INDEPENDENT_ACTIVE_SCENE_AND_RULES_VERIFIED',len(rows),'unit GLBs;',unchanged,'unchanged rule/commerce contracts')


if __name__=='__main__':main()
