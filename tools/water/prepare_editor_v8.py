"""Snapshot the existing editor and hash-checked purifier deltas, never replace originals."""
import hashlib,json,shutil,re
from pathlib import Path
R=Path(__file__).resolve().parents[2]; BASE=R.parent/'housetwin-redesign'
OUT=R/'tmp/water-editor-v8'; I=R/'integration/water'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    records=json.loads((I/'base-files.json').read_text('utf8'))
    for row in records:
        assert sha(BASE/'dist'/row['path'])==row['base_sha256'], 'Editor drift: '+row['path']
    if not (OUT/'dist').exists():shutil.copytree(BASE/'dist',OUT/'dist')
    (OUT/'tools').mkdir(exist_ok=True)
    for p in (BASE/'tools').glob('*.py'):shutil.copy2(p,OUT/'tools'/p.name)
    for p in (BASE/'tools').glob('*.json'):shutil.copy2(p,OUT/'tools'/p.name)
    bootstrap="import sys,os\nfrom pathlib import Path\nROOT=Path(__file__).resolve().parents[1]\nUPSTREAM=Path(%r)/'_reference/LG_P3_digitaltwin'\nfor name in ['core','api','recommender','blender-worker','sim']:sys.path.insert(0,str(UPSTREAM/'services'/name))\nos.environ['USE_BLENDER']='0'\n"%str(BASE)
    (OUT/'tools/local_bootstrap.py').write_text(bootstrap,'utf8')
    # Reconstruct patched copies from exact deltas, not full overlay files.
    for row in records:
        patch=I/'patches'/(row['path'].replace('/','__')+'.patch')
        dest=OUT/'dist'/row['path']
        if sha(dest)==row['overlay_sha256']:continue
        assert sha(dest)==row['base_sha256'], 'Snapshot edited; refusing overwrite'
        source=dest.read_text('utf8').splitlines(True); result=[]; cursor=0
        lines=patch.read_text('utf8').splitlines(True); i=2
        while i<len(lines):
            match=re.match(r'@@ -(\d+)(?:,\d+)? \+\d+(?:,\d+)? @@',lines[i]);assert match
            start=int(match[1])-1;assert start>=cursor
            result.extend(source[cursor:start]);cursor=start;i+=1
            while i<len(lines) and not lines[i].startswith('@@'):
                line=lines[i];i+=1
                if line[0] in ' -':assert source[cursor]==line[1:];cursor+=1
                if line[0] in ' +':result.append(line[1:])
        result.extend(source[cursor:]);dest.write_text(''.join(result),'utf8')
        assert sha(OUT/'dist'/row['path'])==row['overlay_sha256']
    for p in (R/'tools/water').glob('water-*.js'):shutil.copy2(p,OUT/'dist/js'/p.name)
    index=OUT/'dist/models/products/index.json'; old=json.loads(index.read_text('utf8')); merged=json.loads(index.read_text('utf8'))
    delta=json.loads((I/'index-delta.json').read_text('utf8'))['models'];merged['models'].update(delta)
    index.write_text(json.dumps(merged,ensure_ascii=False),'utf8')
    assert all(merged['models'][k]==v for k,v in old['models'].items() if k not in delta)
    for sku in delta:
        dest=OUT/'dist/models/products/water-purifiers'/(sku+'.glb');dest.parent.mkdir(exist_ok=True)
        shutil.copy2(R/'models/lg/water-purifiers'/sku/'web'/(sku+'.glb'),dest)
    originals={row['path']:sha(BASE/'dist'/row['path']) for row in records}
    report=dict(base=str(BASE),snapshot=str(OUT),originals=originals,source_version='local file hashes; upstream branch not confirmed',build_id=hashlib.sha256(json.dumps(originals,sort_keys=True).encode()).hexdigest(),delta_skus=list(delta),originals_unchanged=True,browser_verified=False)
    (R/'docs/water/editor-build-v8.json').write_text(json.dumps(report,indent=2),'utf8')
    print(json.dumps(report))
if __name__=='__main__':main()
