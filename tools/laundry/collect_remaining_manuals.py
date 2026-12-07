"""Audit remaining exact support manuals without making any asset release claim."""
import sys,json,re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from batch02_sources import get
from expansion_r6 import ROOT,dump

def main():
    plan=json.loads((ROOT/'docs/laundry/expansion-60/PLAN-56.json').read_text(encoding='utf-8'))
    registry=json.loads((ROOT/'models/lg/laundry/shared/asset-registry-r6.json').read_text(encoding='utf-8'))
    staged=set(registry['legacy_skus']+registry['release_approved']+registry['review_skus'])
    candidates=[r for rows in plan['selected'].values() for r in rows if r['sku'] not in staged]
    q=ROOT/'docs/laundry/expansion-60/remaining-review';q.mkdir(parents=True,exist_ok=True)
    def task(row):
        try:return get(row['sku'])|{'category':row['category'] if 'category' in row else row.get('type'),'modeling_approved':False}
        except Exception as e:return {'sku':row['sku'],'manual_verified':False,'error':str(e),'modeling_approved':False}
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,candidates))
    dump(q/'manual-evidence.json',rows)
    print('REMAINING_EXACT_MANUALS',len(rows),'linked',sum(bool(r.get('exact_support_link_verified')) for r in rows),'pending',sum(not r.get('exact_support_link_verified') for r in rows))

if __name__=='__main__':main()
