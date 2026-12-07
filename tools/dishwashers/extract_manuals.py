from research import *
import fitz

def main():
    folder=OUT/'shared/references/manuals';records={}
    for p in folder.glob('*.pdf'):
        doc=fitz.open(p);pages=[page.get_text() for page in doc];cover=pages[0]
        wanted=sorted(set([0,*[i for i,t in enumerate(pages) if '빌트인 제품 설치 공간' in t or ('600' in t and ('605' in t or '설치' in t))]]))
        for i in wanted:doc[i].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(str(p.with_name(p.stem+f'-p{i+1}.png')))
        p.with_suffix('.txt').write_text('\n'.join(f'--- PAGE {i+1} ---\n{t}' for i,t in enumerate(pages)),'utf8')
        spec_pages=[i for i,t in enumerate(pages) if '제품 규격 정보' in t and '수압' in t]
        spec_text='\n'.join(pages[i] for i in spec_pages);pressure=re.search(r'수압\s*([\d.]+)\s*MPa\s*[~～]\s*([\d.]+)\s*MPa',spec_text)
        assert pressure,p.name
        record={'pages':len(doc),'cover_text':cover,'version_candidates':re.findall(r'(?:MFL\d+|Rev\.[^\s]+)',cover),'installation_pages':[i+1 for i in wanted if i],'rendered_pages':[i+1 for i in wanted],'specification_pages':[i+1 for i in spec_pages],'electrical_pages':[i+1 for i,t in enumerate(pages) if '220 V' in t and '접지' in t],'pressure_mpa':{'min':float(pressure[1]),'max':float(pressure[2])}}
        records[p.stem]=record
        print(p.name,json.dumps(record,ensure_ascii=False),flush=True)
    dump(folder/'extraction.json',records)
    for sku in ORDER:
        p=OUT/sku/'references/evidence.json';e=json.loads(p.read_text('utf8'))
        for m in e['manuals']:
            if m.get('format')=='PDF':m.update(records[Path(m['file']).stem]);m.pop('pdf_extraction',None)
        dump(p,e)

if __name__=='__main__':main()
