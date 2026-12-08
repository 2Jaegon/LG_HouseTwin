from research import *
from html.parser import HTMLParser
class Parser(HTMLParser):
    def __init__(self):super().__init__();self.rows=[];self.row=None;self.capture=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='div' and 'ranking__item' in a.get('class','').split():
            self.row={'attributes':a,'url':None,'rank_texts':[]};self.rows.append(self.row)
        if self.row and tag=='a' and any(x in a.get('href','') for x in ['/washing-machines/','/dryers/']):self.row['url']=a['href']
        if self.row and a.get('data-model-url'):self.row['url']=a['data-model-url']
        if self.row and tag=='img' and re.fullmatch(r'랭킹\d+',a.get('alt','')):self.row['official_rank']=int(re.search(r'\d+',a['alt']).group())
        if self.row and any('rank' in v.lower() for k,v in attrs if k=='class') and tag in ['span','strong','em']:self.capture=True
    def handle_data(self,data):
        if self.capture and self.row and data.strip():self.row['rank_texts'].append(data.strip())
    def handle_endtag(self,tag):
        if tag in ['span','strong','em']:self.capture=False
if __name__=='__main__':
    rows=[]
    for name in ['washer-ranking','dryer-ranking']:
        p=Parser();p.feed((OUT/'shared/references'/(name+'.html')).read_text('utf8'));rows += [{'category_snapshot':name,**x} for x in p.rows]
    dump(ROOT/'docs/laundry/ranking-observations.json',{'checked_at':DATE,'not_actual_sales':True,'rows':rows});print(json.dumps([{'sku':x['attributes']['data-sku'],'rank':x.get('official_rank'),'url':x['url']} for x in rows],ensure_ascii=False))
