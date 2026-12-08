"""Traditional F-series fascia and white external-grip door, derived from exact official photos."""
from appearance_parts import *

def traditional_controls(body,door,D,mats,white_door=False,preserved_white_rim=None):
    f=-D/2000+.05;df=-D/2000
    prefixes=('DialStandard','DialSubtext','DialOptionGlyph','TouchLegend','LED_','OptionLegend','ControlDisplay','ControlDialBezel','ControlDialFace','TouchButton','PowerGlyph','PowerStem','StartTriangle','PauseStem','DrawerSeam','DrawerHandleTopLip','SidePressedGrip')
    for obj in list(bpy.data.objects):
        if obj.name.startswith(prefixes):bpy.data.objects.remove(obj,do_unlink=True)
    black=material('Traditional black dial surround',(.025,.027,.029),.4,.12,.25)
    metal=material('Traditional dial metal',(.76,.78,.78),.5,.7,.28)
    bezel=material('Traditional bezel metal',(.75,.77,.78),.3,.8,.3)
    ink=material('Traditional fascia print',(.24,.26,.26),.6,0)
    white=material('Traditional LED white',(.78,.81,.82),.55,0)
    dim=material('Traditional dim indicator',(.28,.30,.30),.6,0)
    blue=material('Traditional TurboShot blue',(.16,.42,.53),.5,0)
    pink=material('Traditional option magenta',(.42,.10,.26),.6,0)
    screen=material('Traditional option panel glass',(.016,.018,.020),.45,0,.18)
    lathe('TraditionalDialSurround',[(.001,f-.006),(.042,f-.006),(.042,f-.012),(.038,f-.015),(.001,f-.015)],black,body,.930)
    lathe('TraditionalDialFace',[(.0001,f-.016),(.033,f-.016),(.035,f-.014),(.035,f-.013),(.0001,f-.013)],metal,body,.930)
    cap=mesh('TraditionalDialFlatFront',[(0,f-.0162,.930)]+[(.0315*math.cos(i*TAU/128),f-.0162,.930+.0315*math.sin(i*TAU/128)) for i in range(128)],[(0,i+1,(i+1)%128+1) for i in range(128)],metal,body)
    for polygon in cap.data.polygons:polygon.use_smooth=False
    for x in [-.08,.08]:
        lathe('TraditionalButtonBezel',[(.0001,f-.003),(.013,f-.003),(.013,f-.005),(.0115,f-.006),(.0001,f-.006)],bezel,body,.884,x=x)
        lathe('TraditionalButtonFace',[(.0001,f-.0065),(.0113,f-.0065),(.0113,f-.006),(.0001,f-.006)],mats['finish'],body,.884,x=x)
    arc('TraditionalPowerGlyph',.005,f-.0068,.884,-48,228,ink,body,.0005,x=-.08)
    line('TraditionalPowerStem',[(-.08,f-.0069,.891),(-.08,f-.0069,.884)],.0005,ink,body)
    mesh('TraditionalStart',[(.076,f-.0068,.879),(.076,f-.0068,.889),(.082,f-.0068,.884)],[(0,2,1)],ink,body)
    line('TraditionalPause',[(.084,f-.0069,.879),(.084,f-.0069,.889)],.0005,ink,body)
    left=['표준','찌든때','알뜰삶음','조용조용','아기옷','스피드워시']
    right=['기능성의류','컬러케어','란제리/울','이불','헹굼+탈수','다운로드코스']
    for side,words in [(-1,left),(1,right)]:
        for i,word in enumerate(words):
            z=.970-i*.010;label('TraditionalCourse',word,.0065,(side*.080,f-.0018,z),ink,body,align='RIGHT' if side<0 else 'LEFT')
            edge=math.sqrt(max(.042**2-(z-.930)**2,.0001))+.003
            line('TraditionalCourseTick',[(side*.077,f-.002,z),(side*edge,f-.002,z)],.00018,ink,body)
    # The upper control fascia has an arched seam, rather than the FX/FG rectangle.
    points=[(x,f-.00085,-.670+math.sqrt(1.535**2-x*x)) for x in [-.348+i*.696/96 for i in range(97)]]
    line('TraditionalFasciaLowerSeam',points,.0003,ink,body)
    bottom=-.670+math.sqrt(1.535**2-.125**2)
    line('TraditionalDrawerRightSeam',[(-.125,f-.0013,bottom),(-.125,f-.0013,.974)],.0003,ink,body)
    line('TraditionalDrawerHandleLip',[(-.307,f-.003,.886),(-.158,f-.003,.886)],.001,bezel,body)
    for obj in bpy.data.objects:
        if obj.name.startswith(('BrandLG','BrandL')):obj.location.z+=.016
    label('TraditionalTROMM','TROMM',.012,(-.170,f-.002,.955),ink,body)
    label('TraditionalInverter','인버터 DD',.006,(.279,f-.002,.862),ink,body)
    label('TraditionalMotorMark','10',.016,(.318,f-.002,.862),ink,body)
    rounded_rect('TraditionalControlScreen',.224,f-.003,.923,.192,.082,.0025,screen,body)
    for i,word in enumerate(['통살균','세탁','헹굼','탈수','물온도','빨래추가']):
        label('TraditionalBottomOption',word,.0041,(.144+i*.032,f-.0037,.890),pink if i in [0,5] else white,body)
    label('TraditionalSmartCare','스마트케어',.004,(.153,f-.0037,.950),white,body)
    label('TraditionalRemote','원격제어',.0037,(.153,f-.0037,.932),dim,body)
    label('TraditionalReservation','예약',.0045,(.153,f-.0037,.909),white,body)
    label('TraditionalTurboShot','터보샷',.0043,(.304,f-.0037,.950),blue,body)
    label('TraditionalMyCourse','내마음',.004,(.304,f-.0037,.931),white,body)
    label('TraditionalWrinkle','구김방지',.004,(.304,f-.0037,.911),white,body)
    for col,words in enumerate([['불림','터보세탁','강력','표준','찌든때'],['5회','4','3','2','1'],['건조맞춤','강','중','약','섬세'],['95°C','60','40','30','냉수']]):
        for i,word in enumerate(words):label('TraditionalSettingLegend',word,.0029,(.188+col*.027,f-.0037,.930-i*.007),dim,body)
    # Decorative readout matches the official photo example; it is not live appliance telemetry.
    segments={'1':'bc','2':'abged','5':'afgcd'}
    for digit,cx in [('1',.246),('2',.273),('5',.290)]:
        for key,x,z,w,h in [('a',0,.008,.008,.0012),('g',0,0,.008,.0012),('d',0,-.008,.008,.0012),('b',.004,.004,.0012,.0065),('c',.004,-.004,.0012,.0065),('e',-.004,-.004,.0012,.0065),('f',-.004,.004,.0012,.0065)]:
            if key in segments[digit]:rounded_rect('TraditionalTimerSample',cx+x,f-.0038,.950+z,w,h,.0003,white,body)
    for z in [.947,.953]:rounded_rect('TraditionalTimerColon',.260,f-.0038,z,.0012,.0012,.0003,white,body)
    if white_door:
        assert preserved_white_rim is not None
        for obj in [o for o in bpy.data.objects if o.name.startswith('DoorOuterRim') and o.get('appearance_revision')=='r2']:bpy.data.objects.remove(obj,do_unlink=True)
        preserved_white_rim.data.materials.clear();preserved_white_rim.data.materials.append(mats['finish'])
        for obj in bpy.data.objects:
            if obj.name.startswith('DoorOuterHairline'):
                obj.data.materials.clear();obj.data.materials.append(black)
        for obj in [o for o in bpy.data.objects if o.name.startswith('DoorOuterHairline')]:bpy.data.objects.remove(obj,do_unlink=True)
        lathe('WhiteDoorPerimeterHairline',[(.3024,df-.0002),(.3034,df-.0002),(.3034,df+.0004),(.3024,df+.0004)],black,door,.55)
        for obj in [o for o in bpy.data.objects if o.name.startswith('RearPressedHub')]:bpy.data.objects.remove(obj,do_unlink=True)
        # This older drum has a broad, plain centre. Keep its cap ahead of the
        # cosmetic three-lobe dish instead of allowing that dish to intersect it.
        lathe('WhiteDoorWidePressedHub',[(.0001,.024),(.045,.024),(.055,.029),(.063,.042),(.060,.052),(.0001,.052)],mats['steel_photo'],body,.55)
        dark_hub=material('White door dark pressed centre',(.16,.18,.18),.38,.72)
        lathe('WhiteDoorDarkHubCentre',[(.0001,.023),(.022,.022),(.038,.018),(.044,.024),(.044,.026),(.0001,.027)],dark_hub,body,.55)
    for obj in bpy.data.objects:
        if obj.name.startswith('DoorOuterHairline') and not white_door:
            obj.data.materials.clear();obj.data.materials.append(bezel)
    body['traditional_fascia_source']='Exact SKU control photo09/08 and manual p18; local geometry is visual estimate.'
