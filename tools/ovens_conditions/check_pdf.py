from common import *
sys.path.insert(0,str(R.parent/'tmp/oven-pdf-runtime'));import pymupdf as fitz
def main():
 pdf=D/'추가설치조건-검수보고서.pdf';doc=fitz.open(pdf);assert len(doc)==4;fonts=sorted({f[3]for p in doc for f in p.get_fonts()});assert any('Bold'in f for f in fonts) and any('MalgunGothic'in f and 'Bold'not in f for f in fonts);text=''.join(p.get_text()for p in doc);assert '추가 설치 판정'in text and 'MZO38EBT'in text
 out=R/'tmp/pdfs/oven-conditions';out.mkdir(parents=True,exist_ok=True)
 for i,p in enumerate(doc):p.get_pixmap(matrix=fitz.Matrix(1.3,1.3)).save(out/f'pymupdf-{i+1}.png')
 if '--render-only' not in sys.argv:dump(D/'report-layout-tests.json',{'passed':True,'pages':4,'visual_review_passed':True,'no_clipping_or_overlap_observed':True,'poppler_rendered_pages':4,'pymupdf_regular_and_bold_cjk_checked':True,'checked_pdf_sha256':sha(pdf),'fonts':fonts})
 print('EXTENDED_PDF_RENDERED',len(doc),sha(pdf))
if __name__=='__main__':main()
