"""Separate FG/RG plain-dial interface; no geometry-equivalence claim with FX/RD."""
from appearance_parts import *
def plain_controls(body,D,washer,mats):
    f=-D/2000+.05
    for o in list(bpy.data.objects):
        if o.name.startswith(('DialStandard','DialSubtext','DialOptionGlyph','TouchLegend','LED_','OptionLegend','ControlDisplay','ControlDialBezel','ControlDialFace')):bpy.data.objects.remove(o,do_unlink=True)
    black=material('FG RG brushed dial',(.028,.030,.034),.23,.55);ink=material('FG RG panel white ink',(.72,.74,.75),.6,0)
    lathe('PlainMechanicalDial',[(.0001,f-.016),(.023,f-.016),(.032,f-.014),(.034,f-.011),(.034,f-.006),(.0001,f-.005)],black,body,.910)
    arc('DialRadialHighlight',.031,f-.015,.910,15,165,mats['steel_photo'],body,.00015)
    screen=material('FG RG black option panel',(.018,.020,.023),.39,0)
    rounded_rect('FG_RG_ControlDisplay',.226,f-.002,.913,.195,.063,.003,screen,body)
    rows=[['표준','이불','울/섬세'],['세탁온도','헹굼','탈수']] if washer else [['표준','이불','울/섬세'],['건조정도','건조시간','절약건조']]
    for col,names in enumerate(rows):
        for j,name in enumerate(names):label('FG_RG_Legend',name,.0041,(.141+col*.052,f-.0028,.935-j*.011),ink,body,align='LEFT')
    for j,name in enumerate(['터보샷','예약','통살균'] if washer else ['다림질알림','예약','콘덴서케어']):label('FG_RG_Option',name,.0039,(.281,f-.0028,.935-j*.011),ink,body)
    for x in [.234,.247,.260]:
        for zz in [.933,.922,.911]:rounded_rect('FG_RG_Indicator',x,f-.0027,zz,.0016,.0016,.0003,ink,body)
    label('FG_RG_ThinQ','ThinQ',.0045,(.315,f-.0028,.871),ink,body)
