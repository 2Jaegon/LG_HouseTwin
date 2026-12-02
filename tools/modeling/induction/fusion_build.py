"""Fusion 안에서 실행: 모델(형상 그룹)의 편집 원본(F3D·STEP)과 Blender로 넘길 OBJ를 geometry-spec.json 으로 만든다.

보통은 run_family.py 가 부른다. 직접 실행:
  python tools/modeling/induction/fusion_mcp.py tools/modeling/induction/fusion_build.py \
        --set SPEC=<geometry-spec.json 절대경로> --set OUT=<source 폴더> --set OBJ=<OBJ 출력 폴더> --set SKUS=<전체 SKU,...>
파일 이름은 spec 의 family_id. side_vents·front_clips·screws 는 spec 에 있을 때만 만든다.
control_glass_depth 가 없으면 조작부 이음선 없는 한 장 유리(CeramicGlass 하나)로 만든다 (ControlGlass·ControlSeam 없음).
한 장 유리에 glass_corner_radius 가 있으면 네 세로 모서리를 그 반경으로 둥글린다.
한 장 유리에 glass_frame 이 있으면 유리를 프레임 폭만큼 줄이고 둘레에 비탈진 금속 프레임(GlassFrame)을 만든다 (없으면 예전과 같음).
Fusion 내부 길이 단위는 cm 이므로 mm 값을 10으로 나눠 넣는다.
"""
import adsk.core
import adsk.fusion
import json
import os

SPEC = r"@@SPEC@@"
OUT = r"@@OUT@@"
OBJ = r"@@OBJ@@"
SKUS = r"@@SKUS@@"
CM = 0.1  # mm -> cm


def run(_context: str):
    spec = json.load(open(SPEC, encoding="utf-8"))
    P = spec["parts"]
    app = adsk.core.Application.get()
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    root = design.rootComponent
    VI = adsk.core.ValueInput

    fid = spec["family_id"]
    cut = spec["check_bodies"]["Check_Cutout"]
    split = "control_glass_depth" in P  # 없으면 이음선 없는 한 장 유리 (CeramicGlass 하나)
    ctrl_params = [("control_d", P["control_glass_depth"]["d"], P["control_glass_depth"]["basis"]),
                   ("seam_d", P["control_seam_depth"]["d"], P["control_seam_depth"]["basis"])] if split else []
    for name, val, basis in [("glass_w", P["glass_outer"]["w"], P["glass_outer"]["basis"]), ("glass_d", P["glass_outer"]["d"], P["glass_outer"]["basis"]),
                             ("glass_t", P["glass_thickness_above_counter"]["t"], P["glass_thickness_above_counter"]["basis"]),
                             ("body_w", P["lower_body"]["w"], P["lower_body"]["basis"]), ("body_d", P["lower_body"]["d"], P["lower_body"]["basis"]),
                             ("body_h", P["lower_body"]["h"], P["lower_body"]["basis"]),
                             *ctrl_params,
                             ("cutout_w", cut["w"], cut["basis"]), ("cutout_d", cut["d"], cut["basis"]), ("cutout_depth", -cut["z0"], cut["basis"])]:
        design.userParameters.add(name, VI.createByString(f"{val} mm"), "mm", basis)
    for k, v in [("front", "-Y (control strip side)"), ("origin", "counter contact plane (z=0) at glass outline centre"),
                 ("units", "mm"), ("family_id", fid), ("skus", SKUS)]:
        design.attributes.add("HouseTwin", k, v)

    def component(name):
        occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        occ.component.name = name
        return occ, occ.component

    def plane(comp, z):
        inp = comp.constructionPlanes.createInput()
        inp.setByOffset(comp.xYConstructionPlane, VI.createByReal(z * CM))
        return comp.constructionPlanes.add(inp)

    def box(comp, body_name, x0, x1, y0, y1, z0, z1):
        sk = comp.sketches.add(plane(comp, z0))
        sk.name = body_name + "_sketch"
        sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(x0 * CM, y0 * CM, 0), adsk.core.Point3D.create(x1 * CM, y1 * CM, 0))
        ext = comp.features.extrudeFeatures.addSimple(sk.profiles.item(0), VI.createByReal((z1 - z0) * CM), adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        ext.name = body_name
        b = ext.bodies.item(0)
        b.name = body_name
        return b

    def frame(fr, gw, gd, gt):
        """GlassFrame: 바깥 gw×gd(모서리 outer_corner_r)·안쪽 유리 크기 고리를 0~top_h 로 세우고,
        네 변마다 (안쪽 끝, top_h)~(바깥 끝, edge_h) 비탈 위를 잘라낸다. 모서리에서 두 비탈이 만나 맞댐선이 생긴다"""
        w, th, eh = fr["w"], fr["top_h"], fr["edge_h"]
        for name, val in [("frame_w", w), ("frame_edge_h", eh), ("frame_corner_r", fr["outer_corner_r"])]:
            design.userParameters.add(name, VI.createByString(f"{val} mm"), "mm", fr["basis"])
        _, fc = component("GlassFrame")
        sk = fc.sketches.add(plane(fc, 0))
        sk.name = "GlassFrame_sketch"
        P3 = adsk.core.Point3D.create
        sk.sketchCurves.sketchLines.addTwoPointRectangle(P3(-gw / 2 * CM, -gd / 2 * CM, 0), P3(gw / 2 * CM, gd / 2 * CM, 0))
        sk.sketchCurves.sketchLines.addTwoPointRectangle(P3((-gw / 2 + w) * CM, (-gd / 2 + w) * CM, 0), P3((gw / 2 - w) * CM, (gd / 2 - w) * CM, 0))
        ring = next(sk.profiles.item(i) for i in range(sk.profiles.count) if sk.profiles.item(i).profileLoops.count == 2)
        ext = fc.features.extrudeFeatures.addSimple(ring, VI.createByReal(th * CM), adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        ext.name = "GlassFrame"
        fb = ext.bodies.item(0)
        fb.name = "GlassFrame"
        edges = adsk.core.ObjectCollection.create()  # 바깥 네 세로 모서리
        for e in fb.edges:
            p, q = e.startVertex.geometry, e.endVertex.geometry
            if abs(p.x - q.x) < 1e-6 and abs(p.y - q.y) < 1e-6 and abs(abs(p.x) - gw / 2 * CM) < 1e-4 and abs(abs(p.y) - gd / 2 * CM) < 1e-4:
                edges.add(e)
        fi = fc.features.filletFeatures.createInput()
        fi.edgeSetInputs.addConstantRadiusEdgeSet(edges, VI.createByString("frame_corner_r"), True)
        fc.features.filletFeatures.add(fi).name = "FrameCorners"
        k, m = (th - eh) / w, 2.0  # 비탈 기울기, 잘라낼 삼각형을 안·밖으로 m mm 더 늘림 (모서리가 겹치지 않게)
        for cname, cplane, half, full in [("FrameSlopeFB", fc.yZConstructionPlane, gd / 2, gw), ("FrameSlopeLR", fc.xZConstructionPlane, gw / 2, gd)]:
            s2 = fc.sketches.add(cplane)
            s2.name = cname + "_sketch"
            for sgn in (1, -1):  # 비탈 위 영역: (안쪽 끝+m, th+k·m) - (바깥 끝-m, eh-k·m) - (바깥 끝-m, th+2) - (안쪽 끝+m, th+2)
                pts = [(half - w - m, th + k * m), (half + m, eh - k * m), (half + m, th + 2), (half - w - m, th + 2)]
                mp = [P3(0, sgn * u * CM, z * CM) if cname == "FrameSlopeFB" else P3(sgn * u * CM, 0, z * CM) for u, z in pts]
                sp = [s2.modelToSketchSpace(p) for p in mp]
                for i in range(4):
                    s2.sketchCurves.sketchLines.addByTwoPoints(sp[i], sp[(i + 1) % 4])
            profs = adsk.core.ObjectCollection.create()
            for i in range(s2.profiles.count):
                profs.add(s2.profiles.item(i))
            cut = fc.features.extrudeFeatures.createInput(profs, adsk.fusion.FeatureOperations.CutFeatureOperation)
            cut.setSymmetricExtent(VI.createByReal((full + 20) * CM), True)
            cut.participantBodies = [fb]
            fc.features.extrudeFeatures.add(cut).name = cname

    gw, gd, gt = P["glass_outer"]["w"], P["glass_outer"]["d"], P["glass_thickness_above_counter"]["t"]
    y_front, y_back = -gd / 2, gd / 2
    if split:
        cd, sd = P["control_glass_depth"]["d"], P["control_seam_depth"]["d"]
        y_ctrl = y_front + cd
        y_seam = y_ctrl + sd
        _, c = component("CeramicGlass")
        box(c, "CeramicGlass", -gw / 2, gw / 2, y_seam, y_back, 0, gt)
        _, c = component("ControlGlass")
        box(c, "ControlGlass", -gw / 2, gw / 2, y_front, y_ctrl, 0, gt)
        _, c = component("ControlSeam")
        box(c, "ControlSeam", -gw / 2, gw / 2, y_ctrl, y_seam, 0, gt)
    else:
        fr = P.get("glass_frame")  # 유리 둘레 금속 프레임, 있을 때만. 유리는 프레임 폭만큼 안쪽으로 줄어든다
        fw = fr["w"] if fr else 0
        _, c = component("CeramicGlass")
        g = box(c, "CeramicGlass", -gw / 2 + fw, gw / 2 - fw, y_front + fw, y_back - fw, 0, gt)
        cr = P.get("glass_corner_radius")  # 한 장 유리의 네 모서리(세로 모서리) 둥글기, 있을 때만
        if cr:
            design.userParameters.add("glass_corner_r", VI.createByString(f"{cr['r']} mm"), "mm", cr["basis"])
            edges = adsk.core.ObjectCollection.create()
            for e in g.edges:
                p, q = e.startVertex.geometry, e.endVertex.geometry
                if abs(p.x - q.x) < 1e-6 and abs(p.y - q.y) < 1e-6:
                    edges.add(e)
            fi = c.features.filletFeatures.createInput()
            fi.edgeSetInputs.addConstantRadiusEdgeSet(edges, VI.createByString("glass_corner_r"), True)
            c.features.filletFeatures.add(fi).name = "GlassCorners"
        if fr:
            frame(fr, gw, gd, gt)

    lb = P["lower_body"]
    off = P["lower_body_offset"]
    _, body_comp = component("LowerBody")
    body = box(body_comp, "LowerBody", off["x"] - lb["w"] / 2, off["x"] + lb["w"] / 2, off["y"] - lb["d"] / 2, off["y"] + lb["d"] / 2, -lb["h"], 0)
    v = P.get("side_vents", {"sides": []})
    for side in v["sides"]:
        sgn = 1 if side == "right" else -1
        x_face = off["x"] + sgn * lb["w"] / 2
        x_in, x_out = x_face - sgn * v["depth"], x_face + sgn * 1
        sk = body_comp.sketches.add(plane(body_comp, v["z_center"] - v["slot_h"] / 2))
        sk.name = f"{side.title()}Vents_sketch"
        for g in v["groups"]:
            n = g["slots"]
            for i in range(n):
                y = g["y_center"] + (i - (n - 1) / 2) * v["pitch"]
                sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(min(x_in, x_out) * CM, (y - v["slot_w"] / 2) * CM, 0),
                                                                 adsk.core.Point3D.create(max(x_in, x_out) * CM, (y + v["slot_w"] / 2) * CM, 0))
        profs = adsk.core.ObjectCollection.create()
        for i in range(sk.profiles.count):
            profs.add(sk.profiles.item(i))
        cut = body_comp.features.extrudeFeatures.createInput(profs, adsk.fusion.FeatureOperations.CutFeatureOperation)
        cut.setDistanceExtent(False, VI.createByReal(v["slot_h"] * CM))
        cut.participantBodies = [body]
        body_comp.features.extrudeFeatures.add(cut).name = f"{side.title()}Vents"

    yb = off["y"] - lb["d"] / 2
    fc = P.get("front_clips")
    if fc:
        _, c = component("FrontClips")
        for i, x in enumerate(fc["x"]):
            box(c, f"FrontClip_{i + 1}", x - fc["w"] / 2, x + fc["w"] / 2, yb - fc["d"], yb, fc["z_top"] - fc["h"], fc["z_top"])

    sc = P.get("screws", {"size": [0, 0, 0], "front_x": [], "side_y": [], "z_center": 0})
    if sc["front_x"] or sc["side_y"]:
        _, c = component("Screws")
    sx, sy, sz = sc["size"]
    k = 0
    for x in sc["front_x"]:  # 앞면 (y = 본체 앞)
        k += 1
        box(c, f"Screw_{k}", x - sx / 2, x + sx / 2, yb - sy, yb, sc["z_center"] - sz / 2, sc["z_center"] + sz / 2)
    for sgn in (1, -1):  # 오른쪽·왼쪽 옆면
        xf = off["x"] + sgn * lb["w"] / 2
        for y in sc["side_y"]:
            k += 1
            box(c, f"Screw_{k}", min(xf, xf + sgn * sy), max(xf, xf + sgn * sy), y - sx / 2, y + sx / 2, sc["z_center"] - sz / 2, sc["z_center"] + sz / 2)

    for name, cb in spec["check_bodies"].items():
        _, c = component(name)
        box(c, name, -cb["w"] / 2, cb["w"] / 2, -cb["d"] / 2, cb["d"] / 2, cb["z0"], cb["z1"])
        c.attributes.add("HouseTwin", "role", "check_only_not_for_render")

    os.makedirs(OUT, exist_ok=True)
    os.makedirs(OBJ, exist_ok=True)
    ex = design.exportManager
    f3d = os.path.join(OUT, fid + ".f3d")
    stp = os.path.join(OUT, fid + ".step")
    assert ex.execute(ex.createFusionArchiveExportOptions(f3d))
    assert ex.execute(ex.createSTEPExportOptions(stp))
    report = {"files": {}, "bodies": {}}
    for occ in root.occurrences:
        comp = occ.component
        for b in comp.bRepBodies:
            bb = b.boundingBox
            report["bodies"][f"{comp.name}/{b.name}"] = [round(v * 10, 3) for v in (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z, bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z)]
        if comp.name.startswith("Check_"):
            continue
        o = ex.createOBJExportOptions(occ, os.path.join(OBJ, comp.name + ".obj"))
        try:
            o.unitType = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        except Exception:
            report["obj_unit_note"] = "unitType not settable"
        o.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        assert ex.execute(o)
    for p in (f3d, stp):
        report["files"][os.path.basename(p)] = os.path.getsize(p)
    report["timeline_count"] = design.timeline.count
    report["user_parameters"] = design.userParameters.count
    doc.close(False)
    print(json.dumps(report))
