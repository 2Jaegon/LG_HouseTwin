"""Fusion 안에서 실행: TV 출력 하나(크기 × 스탠드형/벽걸이형)의 편집 원본(F3D·STEP)과 Blender 로 넘길 부품별 OBJ 를 만든다.

보통은 run_family.py 가 부른다. 직접 실행:
  python tools/modeling/tv/fusion_mcp.py tools/modeling/tv/fusion_build.py --set SPEC=<geometry-spec.json> --set SIZE=75 \
        --set INSTALL=stand|wall --set NAME=<출력 id> --set OUT=<source 폴더> --set OBJ=<OBJ 폴더> --set SKUS=<전체 SKU,...>
좌표: Fusion X = 폭(정면에서 오른쪽 +), Y = 깊이(정면 -Y), Z = 위. 원점 = 출력 bbox 바닥 가운데, bbox 깊이 가운데 Y=0.
  spec 의 z_s(화면 앞면 0, 뒤 +) → Y = z_s - c, h_b(본체 밑 0) → Z = h_b + lift. c·lift 는 출력마다 (family.glb_frame 과 같은 식).
부품(컴포넌트): Screen, FrontFrame, Chin, Housing, Ribs, RearPlate(VESA 구멍·단자 홈), BottomBand(다리 덮개 홈, 선택 notches), PortPanel, Joystick, Stand(스탠드형만).
Fusion 내부 길이 단위는 cm 라 mm 값을 10 으로 나눠 넣는다.
"""
import adsk.core
import adsk.fusion
import json
import math
import os

SPEC = r"@@SPEC@@"
SIZE = r"@@SIZE@@"
INSTALL = r"@@INSTALL@@"
NAME = r"@@NAME@@"
OUT = r"@@OUT@@"
OBJ = r"@@OBJ@@"
SKUS = r"@@SKUS@@"
CM = 0.1


def run(_context: str):
    spec = json.load(open(SPEC, encoding="utf-8"))
    P = spec["sizes"][SIZE]
    B, FR, HS, RB = P["body"], P["front"], P["housing"], P["ribs"]
    PL, BD, VH, PR, LC, JS, ST = P["rear_plate"], P.get("bottom_band"), P["vesa_holes"], P["port_recess"], P.get("leg_covers"), P["joystick"], P["stand"]
    chin = FR["chin_protrusion"]
    if INSTALL == "stand":
        c, lift = (ST["toe_front_z"] + ST["toe_back_z"]) / 2, ST["body_lift"]
    else:
        c, lift = (-chin + PL["d"]) / 2, 0.0

    app = adsk.core.Application.get()
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    root = design.rootComponent
    VI = adsk.core.ValueInput
    P3 = adsk.core.Point3D.create
    off = P["official"]
    VL = off.get("vesa_options_mm") or [off["vesa_mm"]]  # VESA 규격 목록 (보통 하나)
    VPAT = VH.get("patterns") or [{"pitch_w": VH["pitch_w"], "pitch_h": VH["pitch_h"], "center_h_b": VH["center_h_b"]}]
    prm = [("body_w", B["w"], "사양표 스탠드 제외 폭"), ("body_h", B["h"], "사양표 스탠드 제외 높이"), ("body_d", B["d"], "사양표 스탠드 제외 깊이"),
           ("vesa_w", VL[0]["w"], "사양표 VESA"), ("vesa_h", VL[0]["h"], "사양표 VESA"),
           ("vesa_center_h", VPAT[0]["center_h_b"], "사진 추정 m06")]
    for i, (v, vp) in enumerate(zip(VL[1:], VPAT[1:])):  # 선택: VESA 규격이 둘 이상(115QNED90 1000×700·1000×500)
        prm += [(f"vesa{i + 2}_w", v["w"], "설명서 VESA"), (f"vesa{i + 2}_h", v["h"], "설명서 VESA"), (f"vesa{i + 2}_center_h", vp["center_h_b"], "사진 추정 m06")]
    if INSTALL == "stand":
        prm += [("stand_w", off["stand_wd_mm"]["w"], "사양표 스탠드 폭"), ("stand_d", off["stand_wd_mm"]["d"], "사양표 스탠드 깊이"),
                ("total_h", off["with_stand_mm"]["h"], "사양표 스탠드 포함 높이"), ("body_lift", lift, "포함 높이 - 제외 높이")]
    for n, v, note in prm:
        design.userParameters.add(n, VI.createByString(f"{v} mm"), "mm", note)
    for k, v in [("front", "-Y (screen side). GLB front +Z"), ("origin", "bbox bottom centre, bbox depth centre at Y=0"), ("units", "mm"),
                 ("family_id", spec["family_id"]), ("output", NAME), ("install", INSTALL), ("size_in", SIZE), ("skus", SKUS)]:
        design.attributes.add("HouseTwin", k, v)

    Y = lambda zs: (zs - c) * CM
    Z = lambda hb: (hb + lift) * CM
    X = lambda x: x * CM

    def component(name):
        occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        occ.component.name = name
        return occ.component

    def plane(comp, base, axis, val):
        """base 평면을 val(mm)만큼 띄운 평면. 법선 방향 부호가 달라도 실제 좌표가 val 이 되게 확인한다"""
        for sgn in (1, -1):
            inp = comp.constructionPlanes.createInput()
            inp.setByOffset(base, VI.createByReal(sgn * val))
            pl = comp.constructionPlanes.add(inp)
            o = pl.geometry.origin
            if abs(getattr(o, axis) - val) < 1e-6 or abs(val) < 1e-9:
                return pl
            pl.deleteMe()
        raise RuntimeError(f"plane {axis}={val}")

    def poly(sk, pts):
        sp = [sk.modelToSketchSpace(p) for p in pts]
        for i in range(len(sp)):
            sk.sketchCurves.sketchLines.addByTwoPoints(sp[i], sp[(i + 1) % len(sp)])

    def all_profiles(sk):
        col = adsk.core.ObjectCollection.create()
        for i in range(sk.profiles.count):
            col.add(sk.profiles.item(i))
        return col

    def outer_profiles(sk, n):
        """고리 모양이 아닌(구멍 없는) 프로필 중 넓은 순 n 개"""
        ps = sorted((sk.profiles.item(i) for i in range(sk.profiles.count)), key=lambda p: -p.areaProperties().area)
        col = adsk.core.ObjectCollection.create()
        for p in ps[:n]:
            col.add(p)
        return col

    def sym_extrude(comp, prof, length, op, name, bodies=None):
        ei = comp.features.extrudeFeatures.createInput(prof, op)
        ei.setSymmetricExtent(VI.createByReal(length * CM), True)
        if bodies:
            ei.participantBodies = bodies
        f = comp.features.extrudeFeatures.add(ei)
        f.name = name
        return f

    NEW, CUT, JOIN = (adsk.fusion.FeatureOperations.NewBodyFeatureOperation, adsk.fusion.FeatureOperations.CutFeatureOperation,
                      adsk.fusion.FeatureOperations.JoinFeatureOperation)

    def box(comp, name, x0, x1, zs0, zs1, hb0, hb1):
        """본체 좌표(x, z_s, h_b)의 상자: XY 평면 스케치 + 위로 돌출"""
        sk = comp.sketches.add(plane(comp, comp.xYConstructionPlane, "z", Z(hb0)))
        sk.name = name + "_sketch"
        poly(sk, [P3(X(x0), Y(zs0), Z(hb0)), P3(X(x1), Y(zs0), Z(hb0)), P3(X(x1), Y(zs1), Z(hb0)), P3(X(x0), Y(zs1), Z(hb0))])
        f = comp.features.extrudeFeatures.addSimple(sk.profiles.item(0), VI.createByReal((hb1 - hb0) * CM), NEW)
        f.name = name
        b = f.bodies.item(0)
        b.name = name
        return b

    def xz_sketch(comp, name, zs):
        """깊이 z_s 에 놓인 정면과 나란한 평면 스케치"""
        sk = comp.sketches.add(plane(comp, comp.xZConstructionPlane, "y", Y(zs)))
        sk.name = name
        return sk

    def rect_xz(sk, zs, x0, x1, h0, h1):
        poly(sk, [P3(X(x0), Y(zs), Z(h0)), P3(X(x1), Y(zs), Z(h0)), P3(X(x1), Y(zs), Z(h1)), P3(X(x0), Y(zs), Z(h1))])

    W2, H, h0 = B["w"] / 2, B["h"], JS["h"]  # 본체 판(턱 포함)은 조이스틱 높이 위에서 시작
    rim, ch = FR["rim"], FR["chin_h"]

    # 화면·앞 테두리·턱
    c_ = component("Screen")
    box(c_, "Screen", -W2 + rim, W2 - rim, 0, FR["frame_t"], h0 + ch, H - rim)
    c_ = component("FrontFrame")
    sk = xz_sketch(c_, "FrontFrame_sketch", FR["frame_t"] / 2)
    rect_xz(sk, FR["frame_t"] / 2, -W2, W2, h0, H)
    rect_xz(sk, FR["frame_t"] / 2, -W2 + rim, W2 - rim, h0 + ch, H - rim)
    ring = next(sk.profiles.item(i) for i in range(sk.profiles.count) if sk.profiles.item(i).profileLoops.count == 2)
    f = sym_extrude(c_, ring, FR["frame_t"], NEW, "FrontFrame")
    f.bodies.item(0).name = "FrontFrame"
    c_ = component("Chin")
    box(c_, "Chin", -W2, W2, -chin, 0.5, h0, h0 + ch)

    # 뒷면 덮개: 앞쪽 상자(2.5~edge_d) + 위·좌우가 taper_w 만큼 들어간 사각으로 가는 로프트(edge_d~core_d)
    hc = component("Housing")
    hb = box(hc, "Housing", -W2, W2, FR["frame_t"] - 0.5, HS["edge_d"], h0, H)
    tw = HS["taper_w"]
    s1 = xz_sketch(hc, "HousingLoftA", HS["edge_d"])
    rect_xz(s1, HS["edge_d"], -W2, W2, h0, H)
    s2 = xz_sketch(hc, "HousingLoftB", HS["core_d"])
    tws = HS.get("side_taper_w", tw)  # 선택: 좌우 기울기 폭이 위와 다를 때(32LB650)
    rect_xz(s2, HS["core_d"], -W2 + tws, W2 - tws, h0, H - tw)
    li = hc.features.loftFeatures.createInput(JOIN)
    li.loftSections.add(s1.profiles.item(0))
    li.loftSections.add(s2.profiles.item(0))
    li.participantBodies = [hb]
    hc.features.loftFeatures.add(li).name = "HousingTaper"

    # 가로 골 (사다리꼴 단면, 덮개 안으로 0.5 mm 묻음). 골이 없는 그룹(86MRGB83)은 upper·lower 를 빈 목록으로 → Ribs 컴포넌트 없음
    if RB.get("upper_from_top") or RB.get("lower_from_top"):
        rc = component("Ribs")
        hw, tw2, z0r, z1r = RB["base_w"] / 2, RB["top_w"] / 2, RB["base_z"] - 0.5, RB["peak_z"]
        hw0 = hw + (hw - tw2) * 0.5 / (z1r - RB["base_z"])

        def ribs(name, xm, length, centres, zz=None):
            sk = rc.sketches.add(plane(rc, rc.yZConstructionPlane, "x", X(xm)))
            sk.name = name + "_sketch"
            for k, ft in enumerate(centres):
                hcen = H - ft
                a0, a1, w0 = z0r, z1r, hw0
                if zz and zz[k]:  # 선택: 기울기 구간에 있는 골은 [밑 z_s, 꼭대기 z_s] 를 따로 (밑은 덮개 면 아래에 묻힘)
                    a0, a1, w0 = zz[k][0], zz[k][1], hw
                poly(sk, [P3(X(xm), Y(a0), Z(hcen - w0)), P3(X(xm), Y(a1), Z(hcen - tw2)), P3(X(xm), Y(a1), Z(hcen + tw2)), P3(X(xm), Y(a0), Z(hcen + w0))])
            f = sym_extrude(rc, all_profiles(sk), length, NEW, name)
            for i in range(f.bodies.count):
                f.bodies.item(i).name = f"{name}_{i + 1}"

        if RB.get("upper_from_top"):
            ribs("RibsUpper", 0, 2 * RB["upper_x_half"], RB["upper_from_top"], RB.get("upper_z"))
        if RB.get("lower_from_top"):
            L = RB["lower_x_outer"] - RB["lower_x_inner"]
            for side, sgn in (("R", 1), ("L", -1)):
                ribs(f"RibsLower{side}", sgn * (RB["lower_x_inner"] + L / 2), L, RB["lower_from_top"])

    # 가운데 판 (위 두 모서리 둥글게) + VESA 구멍 + 단자 홈
    pc = component("RearPlate")
    pw, ptop, r = PL["w"] / 2, H - PL["top_from_top"], PL["corner_r"]
    zp0 = PL.get("z0", 30.0)  # 선택: 판 앞면 깊이(덮개 core_d 가 30 보다 얇을 때 틈이 없게, 86MRGB83)
    zm = (zp0 + PL["d"]) / 2
    sk = xz_sketch(pc, "RearPlate_sketch", zm)
    pts = [(-pw + PL["x_center"], h0), (pw + PL["x_center"], h0)]
    for cx, a0 in ((pw - r, 0), (-pw + r, 90)):
        for k in range(9):
            a = math.radians(a0 + k * 90 / 8)
            pts.append((PL["x_center"] + cx + r * math.cos(a), ptop - r + r * math.sin(a)))
    poly(sk, [P3(X(x), Y(zm), Z(h)) for x, h in pts])
    f = sym_extrude(pc, sk.profiles.item(0), PL["d"] - zp0, NEW, "RearPlate")
    plate = f.bodies.item(0)
    plate.name = "RearPlate"
    sk = xz_sketch(pc, "VesaHoles_sketch", PL["d"])
    holes = []  # 규격이 여럿이면 겹치는 구멍은 한 번만 (115QNED90: 아래 줄 공유)
    for vp in VPAT:
        for sx in (-1, 1):
            for sz in (-1, 1):
                q = (round(sx * vp["pitch_w"] / 2, 3), round(vp["center_h_b"] + sz * vp["pitch_h"] / 2, 3))
                if q not in holes:
                    holes.append(q)
    for qx, qh in holes:
        p = sk.modelToSketchSpace(P3(X(qx), Y(PL["d"]), Z(qh)))
        sk.sketchCurves.sketchCircles.addByCenterRadius(p, VH["dia"] / 2 * CM)
    sym_extrude(pc, all_profiles(sk), 2 * VH["depth"], CUT, "VesaHoles", [plate])
    PRS = [PR] + PR.get("more", [])  # 선택: 단자 홈이 여러 사각(115QNED90 ㄱ자)
    pxs = []
    for i, pr in enumerate(PRS):
        sfx = "" if i == 0 else str(i + 1)
        sk = xz_sketch(pc, f"PortRecess{sfx}_sketch", PL["d"])
        pxs.append(max(pr["x0"], -pw + PL["x_center"] + 2.0))
        rect_xz(sk, PL["d"], pxs[-1], pr["x1"], pr["h0"], pr["h1"])
        sym_extrude(pc, sk.profiles.item(0), 2 * pr["depth"], CUT, f"PortRecess{sfx}", [plate])
    c_ = component("PortPanel")
    for i, (pr, px0) in enumerate(zip(PRS, pxs)):
        box(c_, "PortPanel" + ("" if i == 0 else str(i + 1)), px0 + 1, pr["x1"] - 1, PL["d"] - pr["depth"] - 1.0, PL["d"] - pr["depth"] + 0.4, pr["h0"] + 1, pr["h1"] - 1)

    # 아래 띠: 앞(edge_d) 전체 폭 → 뒤(d) 양끝이 end_taper_w 만큼 들어간 사각 로프트 + 다리 덮개 홈 (선택: bottom_band 가 없으면 띠·다리 덮개 없음, 86MRGB83)
    if BD:
        bc = component("BottomBand")
        btop = H - BD["top_from_top"]
        s1 = xz_sketch(bc, "BandLoftA", HS["edge_d"])
        rect_xz(s1, HS["edge_d"], -W2, W2, h0, btop)
        s2 = xz_sketch(bc, "BandLoftB", BD["d"])
        rect_xz(s2, BD["d"], -W2 + BD["end_taper_w"], W2 - BD["end_taper_w"], h0, btop)
        li = bc.features.loftFeatures.createInput(NEW)
        li.loftSections.add(s1.profiles.item(0))
        li.loftSections.add(s2.profiles.item(0))
        lf = bc.features.loftFeatures.add(li)
        lf.name = "BottomBand"
        band = lf.bodies.item(0)
        band.name = "BottomBand"
        sk = xz_sketch(bc, "LegCovers_sketch", BD["d"])
        for sgn in (1, -1):
            rect_xz(sk, BD["d"], sgn * LC["x_center"] - LC["w"] / 2, sgn * LC["x_center"] + LC["w"] / 2, LC["h0"], LC["h1"])
        sym_extrude(bc, all_profiles(sk), 2 * LC["depth"], CUT, "LegCovers", [band])
        for i, nt in enumerate(BD.get("notches", [])):  # 선택: 아래 띠가 파인 자리(띠를 edge_d 까지 잘라 덮개 core_d 면이 드러남, 겹친 면 없음). 85형 뒷면 단자 옆 (사진 m06)
            sk = xz_sketch(bc, f"BandNotch{i + 1}_sketch", BD["d"])
            rect_xz(sk, BD["d"], nt["x0"], nt["x1"], H - nt["bottom_from_top"], btop + 1.0)
            sym_extrude(bc, sk.profiles.item(0), 2 * (BD["d"] - HS["edge_d"]), CUT, f"BandNotch{i + 1}", [band])

    c_ = component("Joystick")
    box(c_, "Joystick", JS["x_center"] - JS["w"] / 2, JS["x_center"] + JS["w"] / 2, JS["z0"], JS["z1"], 0, h0 + 0.5)

    if INSTALL == "stand":  # 양끝 다리: 옆 단면(profile_zh: z_s, h_floor) 을 다리 폭만큼 돌출
        sc = component("Stand")
        prof = [list(p) for p in ST["profile_zh"]]
        prof[0][1] += 2.0  # 목 윗끝을 본체 안으로 2 mm 묻는다
        prof[-1][1] += 2.0
        for side, sgn in (("R", 1), ("L", -1)):
            xm = sgn * (ST["outer_half_w"] - ST["leg_w"] / 2)
            sk = sc.sketches.add(plane(sc, sc.yZConstructionPlane, "x", X(xm)))
            sk.name = f"Leg{side}_sketch"
            poly(sk, [P3(X(xm), Y(zs), hf * CM) for zs, hf in prof])
            f = sym_extrude(sc, outer_profiles(sk, 1), ST["leg_w"], NEW, f"Leg{side}")
            f.bodies.item(0).name = f"Leg{side}"

    os.makedirs(OUT, exist_ok=True)
    os.makedirs(OBJ, exist_ok=True)
    ex = design.exportManager
    f3d, stp = os.path.join(OUT, NAME + ".f3d"), os.path.join(OUT, NAME + ".step")
    assert ex.execute(ex.createFusionArchiveExportOptions(f3d))
    assert ex.execute(ex.createSTEPExportOptions(stp))
    report = {"output": NAME, "install": INSTALL, "c_mm": c, "lift_mm": lift, "files": {}, "bodies": {}, "vesa_hole_centres_mm": []}
    for occ in root.occurrences:
        comp = occ.component
        for b in comp.bRepBodies:
            bb = b.boundingBox
            report["bodies"][f"{comp.name}/{b.name}"] = [round(v * 10, 3) for v in (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z, bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z)]
        o = ex.createOBJExportOptions(occ, os.path.join(OBJ, comp.name + ".obj"))
        try:
            o.unitType = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        except Exception:
            report["obj_unit_note"] = "unitType not settable"
        o.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        assert ex.execute(o)
    for fc in plate.faces:  # VESA 구멍 = 가운데 판의 작은 원통 면
        g = fc.geometry
        if isinstance(g, adsk.core.Cylinder) and abs(g.radius * 10 - VH["dia"] / 2) < 0.01:
            report["vesa_hole_centres_mm"].append([round(g.origin.x * 10, 2), round(g.origin.z * 10, 2)])
    for p in (f3d, stp):
        report["files"][os.path.basename(p)] = os.path.getsize(p)
    report["timeline_count"] = design.timeline.count
    report["user_parameters"] = design.userParameters.count
    doc.close(False)
    print(json.dumps(report))
