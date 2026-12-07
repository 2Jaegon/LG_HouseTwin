"""CAD recipe in mm, X right / -Y front / Z up. Non-envelope detail is estimated."""
from research import *

def recipe(meta):
    f=meta['rack_configuration']['value'];low=meta['toe_kick']['value']==100
    bottom=70 if low else (100 if meta['sku'].startswith(('DUE1','DUE4')) else 120)
    parts=[]
    def box(name,lo,hi,material='charcoal',parent='body',bevel=.6):
        parts.append(dict(name=name,lo=lo,hi=hi,material=material,parent=parent,bevel_mm=bevel,evidence='시각화 추정'))
    box('ChassisLeft',[-299,-253,70],[-289,283.5,815])
    box('ChassisRight',[289,-253,70],[299,283.5,815])
    box('ChassisBack',[-289,275,70],[289,283.5,810])
    box('ChassisTop',[-289,-253,803],[289,275,815])
    box('BaseMechanism',[-279,-125,22],[279,269,158])
    box('ToeUndercut',[-277,-235,25],[277,250,63],'black')
    for x in [-268,268]:
        for y in [-230,240]:box(f'LevelFoot_{x}_{y}',[x-14,y-14,0],[x+14,y+14,38],'black')
    box('TubLeft',[-289,-250,170],[-275,275,800],'steel')
    box('TubRight',[275,-250,170],[289,275,800],'steel')
    box('TubBack',[-275,264,170],[275,275,800],'steel')
    box('TubCeiling',[-275,-250,790],[275,264,803],'steel')
    box('TubFloor',[-275,-250,158],[275,264,174],'steel')
    box('RearWaterFeed',[-24,251,235],[24,264,785],'grey')
    for x in [-155,155]:
        for z in [310,615]:box(f'TubPressedPanel_{x}_{z}',[x-108,259,z-105],[x+108,264,z+105],'steel',bevel=6)
    for x in [-283,276]:box(f'TubSealSide_{x}',[x,-258,170],[x+7,-250,800],'black')
    box('TubSealTop',[-283,-258,793],[283,-250,800],'black')
    box('FrontPanel',[-298,-283.5,bottom],[298,-263,741],'finish','door',.9)
    box('HandleSlope',[-298,-283.4,741],[298,-270,757],'finish','door',1.0)
    box('HandleShadow',[-295,-269,740],[295,-258,754],'black','door',1)
    box('Fascia',[-298,-283.4,759],[298,-258,808],'finish','door',1)
    box('DoorLiner',[-284,-261.5,bottom+12],[284,-252,798],'steel','door',2)
    box('DoorSealL',[-290,-253,bottom+15],[-281,-248,800],'black','door')
    box('DoorSealR',[281,-253,bottom+15],[290,-248,800],'black','door')
    box('DetergentDispenser',[-78,-251,602],[78,-237,673],'dispenser','door',3)
    box('RinseAidCap',[37,-237,610],[69,-234,657],'dispenser','door',5)
    for x in [-287,279]:box(f'HingePlate_{x}',[x,-268,156],[x+8,-226,210],'steel')
    box('LowerFrontBrace',[-238,-251,48],[238,-247,min(bottom-3,85)],'steel')
    for x in [-292,284]:box(f'SideMountBracket_{x}',[x,-267,675],[x+8,-244,710],'steel')
    box('InletOutlet',[-236,275,95],[-203,283.5,128],'blue')
    box('DrainOutlet',[-175,275,90],[-137,283.5,126],'grey')
    box('PowerExit',[157,277,92],[175,283.5,110],'black')
    racks={'lower':dict(bottom=206,top=370,width=513,depth=445,front=-232),
           'upper':dict(bottom=508,top=650,width=501,depth=433,front=-227)}
    if f['다용도 선반(3rd Rack)'].startswith('O'):racks['cutlery']=dict(bottom=723,top=758,width=500,depth=422,front=-224)
    for key,r in racks.items():
        x=r['width']/2;y=r['front'];b=r['bottom'];t=r['top'];end=y+r['depth']
        for z in [b,t]:
            for xx in [-x,x-4]:box(f'Rack_{key}_Side_{z}_{xx}',[xx,y,z],[xx+4,end,z+4],'rack',key,.8)
            for yy in [y,end-4]:box(f'Rack_{key}_Cross_{z}_{yy}',[-x,yy,z],[x,yy+4,z+4],'rack',key,.8)
        for xx in [-x,x-4]:
            for yy in [y,end-4]:box(f'Rack_{key}_Upright_{xx}_{yy}',[xx,yy,b],[xx+4,yy+4,t],'rack',key,.8)
        for xx in [-267,263]:box(f'Rail_{key}_{xx}',[xx,-240,b-5],[xx+4,230,b+1],'steel')
        if key=='upper' and f.get('글라이드 레일(상단)')=='O':
            for xx in [-272,267]:
                box(f'GlideOuter_{xx}',[xx,-238,b-12],[xx+5,226,b-6],'steel')
                box(f'GlideInner_{xx}',[xx,-235,b-6],[xx+4,130,b-2],'steel',key)
        if key!='cutlery' and f.get('바스켓(선반) Grade')=='Best':
            for xx in [-150,140]:box(f'FoldingTineBridge_{key}_{xx}',[xx,-198,b+2],[xx+9,170,b+6],'grey',key)
        if f.get('바스켓(선반) Grade')!='Basic':box(f'Rack_{key}_Grip',[-70,y-5,t-6],[70,y+8,t+10],'grey',key,3)
    if f.get('프라이팬 선반 (사이드랙)','X').startswith('O'):
        box('SideRackPan',[-258,-205,368],[-150,190,374],'rack','lower')
    if 'cutlery' not in racks:
        box('CutleryBasketFloor',[132,-75,214],[240,100,221],'grey','lower')
        box('CutleryBasketHandle',[181,-10,351],[190,22,460],'grey','lower')
    if f.get('에어 필터')=='O':box('AirFilterHousing',[230,210,185],[270,260,360],'grey')
    if f.get('내부 조명')=='O':
        for x in [-274,272]:box(f'InteriorLight{x}',[x,-140,680],[x+2,-90,698],'light')
    return dict(sku=meta['sku'],group=meta['geometry_group'],nominal_whd_mm=[598,815,567],cad_axes='X right / -Y front / Z up',cad_unit='mm',pivot_mm=[0,-258.5,180],panel_bottom_mm=bottom,parts=parts,racks=racks,preview_only=True,all_non_envelope_parts='시각화 추정; actual hinge/rack dimensions unknown',interior_revision='2026-12-03 photo reconstruction v2; preview support height and formed parts are estimates, not hardware equivalence')

def main():
    for g in json.loads((OUT/'shared/geometry-groups.json').read_text('utf8')):
        meta=json.loads((OUT/g['representative']/'metadata/contract.json').read_text('utf8'))
        r=recipe(meta);dump(OUT/'groups'/g['id']/'recipe.json',r)
        for sku in g['skus']:
            p=OUT/sku/'metadata/contract.json';m=json.loads(p.read_text('utf8'))
            m['motion']['preview']['pivot_m']=[0,r['pivot_mm'][2]/1000,.2585]
            m['motion']['preview']['door_bottom_m']=r['panel_bottom_mm']/1000
            m['motion']['preview']['interior_revision']=r['interior_revision']
            m['motion']['preview']['rack_envelopes_m']={k:{'min':[-v['width']/2000-.006,(v['bottom']-20)/1000,-(v['front']+v['depth'])/1000-.007],'max':[v['width']/2000+.006,(v['top']+20)/1000,-v['front']/1000+.022],'evidence':'시각화 재구성의 보수적 랙·손잡이·휠 외곽'} for k,v in r['racks'].items()}
            # Include molded adjusters, the under-rack rotor and tall basket grip.
            upper=m['motion']['preview']['rack_envelopes_m']['upper']
            upper['min'][0]=-.272;upper['max'][0]=.272
            upper['min'][1]=(r['racks']['upper']['bottom']-36)/1000
            if 'cutlery' not in r['racks']:m['motion']['preview']['rack_envelopes_m']['lower']['max'][1]=.470
            dump(p,m)
    print('14 group recipes generated')

if __name__=='__main__':main()
