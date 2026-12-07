"""Register the verified imported assets without replacing unrelated lineup entries.

python tools/catalog/register_uploaded_lineup.py --plan <verified-plan.json>
The plan is data produced by the archive audit. Uploaded scripts are never run.
"""
from __future__ import annotations
import argparse
import copy
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def register(lineup, index, products, plan):
    out=copy.deepcopy(lineup)
    by={p['sku']:p for p in products}
    seen=set()
    for model in plan['models']:
        sku=model['sku']
        if sku in seen:raise ValueError(f'Duplicate canonical product: {sku}')
        seen.add(sku)
        if sku not in by or sku not in index['models']:
            raise ValueError(f'Import the real catalog entry and GLB first: {sku}')
        entry=index['models'][sku]
        if entry.get('variant')!=model['index'].get('variant'):
            raise ValueError(f'Imported color variant differs: {sku}')
        source=plan['glbs'][model['source_key']]
        kind=str(by[sku].get('options',{}).get('kind') or '')
        # Same physical file may represent different TV display technologies.
        # Keep those choices distinct while grouping color variants of one type.
        family='uploaded-20261207:'+model['category']+':'+Path(source['file']).stem+':'+kind
        old=out['models'].get(sku,{})
        note=old.get('note')
        sales=model['incoming_sku']
        if sales!=sku and sales not in (note or ''):
            note=' · '.join(filter(None,(note,'판매 코드 '+sales)))
        out['models'][sku]={**old,'family_id':family,'handoff_sku':entry['variant'],'note':note}
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    args=parser.parse_args()
    load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
    path=ROOT/'data/catalog/lineup.json'
    result=register(load(path),load(ROOT/'apps/web/models/products/index.json'),
                    load(ROOT/'data/catalog/products.json')['products'],load(args.plan))
    path.write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n',encoding='utf-8')
    print(f"Registered {len(load(args.plan)['models'])} uploaded choices; {len(result['models'])} total models")


if __name__=='__main__':main()
