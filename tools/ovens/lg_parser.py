"""Minimal server-rendered LG RSC parser, standalone within this handoff."""
import json,re
from urllib.parse import urljoin
DEC=json.JSONDecoder()
def values(text,key):
    for m in re.finditer('"'+re.escape(key)+'"\\s*:',text):
        try:yield DEC.raw_decode(text,m.end())[0]
        except ValueError:pass
def rsc(raw):
    chunks=[]
    for m in re.finditer(r'self\.__next_f\.push\(',raw):
        try:v=DEC.raw_decode(raw,m.end())[0]
        except ValueError:continue
        if isinstance(v,list) and len(v)>1 and v[0]==1:chunks.append(v[1])
    return ''.join(chunks)
def first(text,key,cls):return next((v for v in values(text,key) if isinstance(v,cls)),None)
def color_links(group):
    if not isinstance(group,dict):return []
    dims=group.get('dimensions',[]);colors=[d for d in dims if d.get('type')=='COLOR_CHIP' or d.get('title') in ['색상','컬러']]
    selected=set(re.findall(r'OV\d+',group.get('currentSelection','')));required=set()
    for d in dims:
        if d in colors:continue
        ids=[o['value'] for o in d.get('options',[]) if o['value'] in selected or o.get('selected')]
        if len(ids)!=1:return []
        required.update(ids)
    result=[]
    for key,model in group.get('selectionMap',{}).items():
        ids=set(re.findall(r'OV\d+',key))
        if not required.issubset(ids):continue
        labels=[{'dimension':d['title'],'label':o.get('label'),'ui_swatch_token':o.get('colorCode')} for d in colors for o in d.get('options',[]) if o.get('value') in ids]
        if len(labels)==len(colors):result.append({'model_name':model.get('modelName'),'model_id':model.get('modelId'),'url':urljoin('https://www.lge.co.kr',model.get('modelUrl','')),'color_labels':labels,'geometry_reuse_approved':False})
    return result
