from research import *
import fitz

def main():
    dest=OUT/'shared/references/toe-hinge-20261204';rows=[]
    for p in dest.glob('*.pdf'):
        doc=fitz.open(p);texts=[page.get_text() for page in doc]
        if p.name.startswith('b2b-'):wanted=[69,70]
        else:wanted=sorted(set([0,*[i for i,t in enumerate(texts) if ('600' in t and '605' in t) or '빌트인 제품 설치 공간' in t]]))
        images=[]
        for i in wanted:
            q=p.with_name(p.stem+f'-p{i+1}.png');doc[i].get_pixmap(matrix=fitz.Matrix(1.3,1.3)).save(q);images.append(q.relative_to(ROOT).as_posix())
        text='\n'.join(f'PAGE {i+1}\n{t}' for i,t in enumerate(texts));p.with_suffix('.txt').write_text(text,'utf8')
        rows.append({'file':p.relative_to(ROOT).as_posix(),'pages':len(doc),'cover':texts[0][:1500],'versions':re.findall(r'MFL\d+|Rev\.[^\s]+',texts[0]),'rendered_pages':[i+1 for i in wanted],'images':images,'hinge_keyword_pages':[i+1 for i,t in enumerate(texts) if '힌지' in t or 'hinge' in t.lower()],'visual_review':'pending'})
    dump(dest/'pdf-review.json',rows);print(json.dumps([{k:r[k] for k in ['file','pages','versions','rendered_pages','hinge_keyword_pages']} for r in rows],ensure_ascii=False))

if __name__=='__main__':main()
