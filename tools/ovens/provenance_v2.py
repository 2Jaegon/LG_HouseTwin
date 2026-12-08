"""Index retained official manuals without redistributing their complete contents."""
from research import *
def main():
 rows=[]
 for sku in ORDER:
  for v in json.loads((M/sku/'references/manual-evidence-v2.json').read_text('utf8')):
   if v.get('error'):continue
   rows.append({'sku':sku,'url':v['url'],'support_url':v['support_url'],'file':v['file'],'sha256':v['sha256'],'bytes':v['bytes'],'pages':v['pages'],'exact_sku_on_cover':v['exact_sku_on_cover'],'document_codes':re.findall(r'MFL\d+|Rev\.[^\n]+',v.get('cover_text','')),'checked_at':DATE,'included_as_complete_work_in_zip':False})
 dump(D/'manual-source-index-v2.json',rows)
 availability=json.loads((D/'source-availability.json').read_text('utf8'));existing={v['file']:v for v in availability}
 for v in rows:existing[v['file']]={k:v[k]for k in ['file','bytes','sha256','included_as_complete_work_in_zip']}|{'retained_in_local_research':True}
 dump(D/'source-availability.json',list(existing.values()));print('MANUAL_PROVENANCE_INDEXED',len(rows))
if __name__=='__main__':main()
