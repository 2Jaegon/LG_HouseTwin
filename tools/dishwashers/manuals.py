"""Archive only manual links actually connected to each exact support page."""
from research import *
import zipfile, io

def main():
    shared=OUT/'shared/references/manuals';records=[]
    for sku in ORDER:
        folder=OUT/sku/'references';e=json.loads((folder/'evidence.json').read_text('utf8'))
        sr=(folder/'support.html').read_text('utf8');links=[]
        for m in re.finditer(r'<a\b([^>]*?)href="([^"]+)"([^>]*)>',sr):
            u=html.unescape(m[2]);attrs=m[1]+m[3]
            if 'gscs-' not in u or not any(x in u for x in ['downloadFile','main.html']):continue
            links.append({'url':u.replace('http://','https://'),'type':(re.search(r'data-type="([^"]+)"',attrs) or [None,'unknown'])[1],'support_url':e['support']['url'],'support_title_matched':e['support'].get('exact_title_match'),'support_context':re.sub('<[^>]+>',' ',sr[max(0,m.start()-500):m.start()]).strip()[-400:]})
        unique={v['url']:v for v in links};e['manuals']=[]
        for u,v in unique.items():
            id=(re.search('fileId=([A-Za-z0-9]+)',u) or [None,re.sub('[^A-Za-z0-9]','_',u)[-65:]])[1]
            ext='.pdf' if v['type'].upper()=='PDF' else '.zip' if v['type'].upper()=='ZIP' else '.html'
            try:
                record={**v,**download(u,shared/(id+ext))}
                b=(ROOT/record['file']).read_bytes();record['magic']=b[:4].hex()
                if b[:4]==b'%PDF':record['format']='PDF'
                elif b[:2]==b'PK':record['format']='ZIP'
                else:record['format']='HTML'
                e['manuals'].append(record)
                if record['format']=='PDF':
                    try:
                        import fitz
                        doc=fitz.open(stream=b,filetype='pdf');record['pages']=len(doc)
                        record['cover_text']=doc[0].get_text();record['version_candidates']=re.findall(r'(?:MFL\d+|Rev\.[^\s]+)',record['cover_text'])
                        text='\n'.join(f'\n--- PAGE {i+1} ---\n'+page.get_text() for i,page in enumerate(doc))
                        (shared/(id+'.txt')).write_text(text,'utf8')
                        record['installation_pages']=[i+1 for i,p in enumerate(doc) if '600' in p.get_text() and ('605' in p.get_text() or '설치' in p.get_text())]
                        for n in set([0,*[i-1 for i in record['installation_pages']]]):
                            doc[n].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(str(shared/f'{id}-p{n+1}.png'))
                    except ImportError:record['pdf_extraction']='fitz unavailable'
                elif record['format']=='ZIP':
                    with zipfile.ZipFile(io.BytesIO(b)) as z:
                        record['entry_count']=len(z.namelist());record['html_entries']=[n for n in z.namelist() if n.endswith('.html')]
                        # Preserve complete offline manual safely below its own folder.
                        dest=(shared/id).resolve()
                        for info in z.infolist():
                            path=(dest/info.filename).resolve()
                            if not path.is_relative_to(dest):raise ValueError('unsafe ZIP path')
                            if not info.is_dir():path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(z.read(info))
            except Exception as exc:e['manuals'].append({**v,'error':str(exc)})
        dump(folder/'evidence.json',e);records.append({'sku':sku,'manuals':e['manuals']})
        print(sku,len(e['manuals']),flush=True)
    dump(OUT/'shared/references/manual-index.json',records)

if __name__=='__main__':main()
