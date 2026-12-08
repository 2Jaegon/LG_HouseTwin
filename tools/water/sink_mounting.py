"""Independent sink-bowl mounting checks. Never promote aggregate installation."""
from rules import finite

def sink_mounting_rows(model, site):
    facts=model.get('sink_bowl_mounting',{})
    if not facts:return []
    rows=[]
    for key in ('sink_hole','ring_seating','underside_fixing'):
        f=facts[key];datum=f['datum'];actual=site.get(key,{});valid=(model['sku'] in f['applies_to_skus'] and site.get('mounting_surface')=='sink_bowl' and f['status']=='verified')
        ok=None
        if key=='sink_hole':
            v=actual.get('diameter_mm')
            if valid and finite(v) and v>0:ok=v==f['value']
        elif key=='ring_seating':
            v=actual.get('clear_diameter_mm');flat=actual.get('continuous_flat_support')
            if valid and finite(v) and v>0:
                if v<f['value'] or flat is False:ok=False
                elif flat is True:ok=True
        else:
            w=actual.get('width_mm');d=actual.get('depth_mm')
            if valid and finite(w) and finite(d) and w>0 and d>0:ok=w>=f['value'][0] and d>=f['value'][1]
        rows.append(dict(id=key,group='싱크볼 고정',actual=actual or None,official=f['value'],source=f,
            verdict='fit' if ok is True else 'no_fit' if ok is False else 'unknown',measurement_point=datum,
            remaining='이 항목만 비교. 실제 싱크볼 고정 위치의 유효 공간·평탄면을 실측하고 타공 시공 가능 여부를 별도 확인.'))
    return rows
