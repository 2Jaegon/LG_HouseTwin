"""Fusion 안에서 실행 (정수기 fusion_build.py 를 복사해 rev 부품을 더함): 공기청정기 출력 하나의 편집 원본(F3D·STEP)과 Blender 로 넘길 컴포넌트별 OBJ 를 만든다.

보통은 run_family.py 가 부른다. 직접 실행:
  python tools/modeling/air-purifier/fusion_mcp.py tools/modeling/air-purifier/fusion_build.py --set SPEC=<geometry-spec.json> \
        --set OID=<출력 id> --set OUT=<source 폴더> --set OBJ=<OBJ 폴더> --set SKUS=<전체 SKU,...>
좌표: spec 은 최종 GLB 좌표(mm, x 오른쪽·y 위·z 앞, 원점 = bbox 바닥 가운데). Fusion 은 X = x, Y = -z(정면 -Y), Z = y.
부품(parts) 형식 (spec outputs.<id>.parts, 선택 part_sets):
  {"name", "comp"(기본 name), "type": box|plan|side|front|cyl, "op": new|cut|join (cut·join 은 "target" 부품 이름),
   box: x[a,b] y[a,b] z[a,b] (+ "r_v": 세로 모서리 반지름, 평면 스케치의 둥근 사각)
   plan: pts [[x,z],..] + y[a,b]   side: pts [[z,y],..] + x[a,b]   front: pts [[x,y],..] + z[a,b]
   cyl: axis x|y|z, c [두 좌표(축 아닌 순서: y축이면 [x,z], z축이면 [x,y], x축이면 [y,z])], r, range [a,b]
   rev: pts [[r, y], ..] (r ≥ 0, 닫힌 윤곽) 를 세로축(c [x, z], 기본 [0, 0]) 둘레로 360° 회전 (공기청정기 원통 몸체·링·받침)
   pipe: x (평면 위치), pts [[z, y], ..] (꺾인 선 경로, 열린 선), bend (꺾이는 곳 둥글기 mm), d (관 지름) — 둥근 관 (월핏 스탠드 다리)
   선택 모서리 둥글리기: "fillet": r (모든 모서리), "fillet_v": r (세로 직선 모서리), "fillet_top": r (윗면 모서리), "fillet_front": r (앞면 모서리), "fillet_bottom": r (밑면 모서리)}
Fusion 내부 길이 단위는 cm 라 mm 값을 10 으로 나눠 넣는다.
"""
import adsk.core
import adsk.fusion
import json
import math
import os

SPEC = r"@@SPEC@@"
OID = r"@@OID@@"
OUT = r"@@OUT@@"
OBJ = r"@@OBJ@@"
SKUS = r"@@SKUS@@"
CM = 0.1


def run(_context: str):
    spec = json.load(open(SPEC, encoding="utf-8"))
    G = spec["outputs"][OID]
    parts = spec.get("part_sets", {}).get(G.get("part_set", ""), []) + G.get("parts", [])
    app = adsk.core.Application.get()
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
    root = design.rootComponent
    VI = adsk.core.ValueInput
    P3 = adsk.core.Point3D.create
    for n, v, note in G.get("user_parameters", []):
        design.userParameters.add(n, VI.createByString(f"{v} mm"), "mm", note)
    for k, v in [("front", "-Y (front). GLB front +Z"), ("origin", "output bbox bottom centre (x, z centred)"), ("units", "mm"),
                 ("family_id", spec["family_id"]), ("output", OID), ("install", G.get("install", "")), ("skus", SKUS)]:
        design.attributes.add("HouseTwin", k, v)

    PT = lambda x, y, z: P3(x * CM, -z * CM, y * CM)  # spec(mm) → Fusion(cm)
    NEW, CUT, JOIN = (adsk.fusion.FeatureOperations.NewBodyFeatureOperation, adsk.fusion.FeatureOperations.CutFeatureOperation,
                      adsk.fusion.FeatureOperations.JoinFeatureOperation)
    comps, bodies = {}, {}

    def component(name):
        if name not in comps:
            occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            occ.component.name = name
            comps[name] = occ
        return comps[name].component

    def plane(comp, base, axis, val):
        """base 평면을 val(cm)만큼 띄운 평면. 법선 부호가 달라도 실제 좌표가 val 이 되게 확인"""
        if abs(val) < 1e-9:
            return base
        for sgn in (1, -1):
            inp = comp.constructionPlanes.createInput()
            inp.setByOffset(base, VI.createByReal(sgn * val))
            pl = comp.constructionPlanes.add(inp)
            if abs(getattr(pl.geometry.origin, axis) - val) < 1e-6:
                return pl
            pl.deleteMe()
        raise RuntimeError(f"plane {axis}={val}")

    def lines(sk, pts):
        sp = [sk.modelToSketchSpace(p) for p in pts]
        for i in range(len(sp)):
            sk.sketchCurves.sketchLines.addByTwoPoints(sp[i], sp[(i + 1) % len(sp)])

    def rounded(sk, x0, x1, z0, z1, y, r):
        """평면(XY, 높이 y) 둥근 사각: 직선 4 + 1/4 원 4"""
        r = min(r, (x1 - x0) / 2 - 0.01, (z1 - z0) / 2 - 0.01)
        L = sk.sketchCurves.sketchLines
        A = sk.sketchCurves.sketchArcs
        m = sk.modelToSketchSpace
        L.addByTwoPoints(m(PT(x0 + r, y, z0)), m(PT(x1 - r, y, z0)))
        L.addByTwoPoints(m(PT(x1, y, z0 + r)), m(PT(x1, y, z1 - r)))
        L.addByTwoPoints(m(PT(x1 - r, y, z1)), m(PT(x0 + r, y, z1)))
        L.addByTwoPoints(m(PT(x0, y, z1 - r)), m(PT(x0, y, z0 + r)))
        for cx, cz, sx, sz in ((x0 + r, z0 + r, x0 + r, z0), (x1 - r, z0 + r, x1, z0 + r), (x1 - r, z1 - r, x1 - r, z1), (x0 + r, z1 - r, x0, z1 - r)):
            a = A.addByCenterStartSweep(m(PT(cx, y, cz)), m(PT(sx, y, sz)), math.pi / 2)
            e = a.endSketchPoint.geometry
            # 방향이 반대로 그려졌으면 반대로 다시 (끝점이 직선 끝과 만나야 닫힌 프로필)
            if not any(abs(e.distanceTo(m(PT(px, y, pz)))) < 1e-6 for px, pz in ((x1 - r, z0), (x1, z1 - r), (x0 + r, z1), (x0, z0 + r), (x0 + r, z0), (x1, z0 + r), (x1 - r, z1), (x0, z1 - r))):
                a.deleteMe()
                A.addByCenterStartSweep(m(PT(cx, y, cz)), m(PT(sx, y, sz)), -math.pi / 2)

    def biggest(sk):
        return max((sk.profiles.item(i) for i in range(sk.profiles.count)), key=lambda p: p.areaProperties().area)

    def extrude(comp, prof, length, op, name, target=None):
        ei = comp.features.extrudeFeatures.createInput(prof, op)
        ei.setSymmetricExtent(VI.createByReal(length * CM), True)
        if target is not None:
            ei.participantBodies = [target]
        f = comp.features.extrudeFeatures.add(ei)
        f.name = name
        return f

    def edges_by(body, kind):
        col = adsk.core.ObjectCollection.create()
        bb = body.boundingBox
        for e in body.edges:
            a, b = e.startVertex.geometry, e.endVertex.geometry
            if kind == "all":
                ok = True
            elif kind == "v":
                ok = isinstance(e.geometry, adsk.core.Line3D) and abs(a.x - b.x) < 1e-6 and abs(a.y - b.y) < 1e-6
            elif kind == "top":
                ok = abs(a.z - bb.maxPoint.z) < 1e-5 and abs(b.z - bb.maxPoint.z) < 1e-5
            elif kind == "bottom":
                ok = abs(a.z - bb.minPoint.z) < 1e-5 and abs(b.z - bb.minPoint.z) < 1e-5
            elif kind == "front":
                ok = abs(a.y - bb.minPoint.y) < 1e-5 and abs(b.y - bb.minPoint.y) < 1e-5
            else:
                raise ValueError(kind)
            if ok:
                col.add(e)
        return col

    def fillet(comp, body, kind, r, name):
        col = edges_by(body, kind)
        if col.count == 0:
            raise RuntimeError(f"{name}: no {kind} edges")
        fi = comp.features.filletFeatures.createInput()
        fi.addConstantRadiusEdgeSet(col, VI.createByReal(r * CM), True)
        comp.features.filletFeatures.add(fi).name = name

    for p in parts:
        name, t = p["name"], p["type"]
        comp = component(p.get("comp", name))
        op = {"new": NEW, "cut": CUT, "join": JOIN}[p.get("op", "new")]
        target = bodies[p["target"]] if op != NEW else None
        if t == "box":
            (x0, x1), (y0, y1), (z0, z1) = p["x"], p["y"], p["z"]
            ym = (y0 + y1) / 2
            sk = comp.sketches.add(plane(comp, comp.xYConstructionPlane, "z", ym * CM))
            if p.get("r_v"):
                rounded(sk, x0, x1, z0, z1, ym, p["r_v"])
            else:
                lines(sk, [PT(x0, ym, z0), PT(x1, ym, z0), PT(x1, ym, z1), PT(x0, ym, z1)])
            f = extrude(comp, biggest(sk), y1 - y0, op, name, target)
        elif t == "plan":
            y0, y1 = p["y"]
            ym = (y0 + y1) / 2
            sk = comp.sketches.add(plane(comp, comp.xYConstructionPlane, "z", ym * CM))
            lines(sk, [PT(x, ym, z) for x, z in p["pts"]])
            f = extrude(comp, biggest(sk), y1 - y0, op, name, target)
        elif t == "side":
            x0, x1 = p["x"]
            xm = (x0 + x1) / 2
            sk = comp.sketches.add(plane(comp, comp.yZConstructionPlane, "x", xm * CM))
            lines(sk, [PT(xm, y, z) for z, y in p["pts"]])
            f = extrude(comp, biggest(sk), x1 - x0, op, name, target)
        elif t == "front":
            z0, z1 = p["z"]
            zm = (z0 + z1) / 2
            sk = comp.sketches.add(plane(comp, comp.xZConstructionPlane, "y", -zm * CM))
            lines(sk, [PT(x, y, zm) for x, y in p["pts"]])
            f = extrude(comp, biggest(sk), z1 - z0, op, name, target)
        elif t == "cyl":
            a, (u, v), r, (s0, s1) = p["axis"], p["c"], p["r"], p["range"]
            sm = (s0 + s1) / 2
            if a == "y":
                sk = comp.sketches.add(plane(comp, comp.xYConstructionPlane, "z", sm * CM))
                c = PT(u, sm, v)
            elif a == "z":
                sk = comp.sketches.add(plane(comp, comp.xZConstructionPlane, "y", -sm * CM))
                c = PT(u, v, sm)
            else:
                sk = comp.sketches.add(plane(comp, comp.yZConstructionPlane, "x", sm * CM))
                c = PT(sm, u, v)
            sk.sketchCurves.sketchCircles.addByCenterRadius(sk.modelToSketchSpace(c), r * CM)
            f = extrude(comp, biggest(sk), s1 - s0, op, name, target)
        elif t == "pipe":
            xm = p["x"]
            sk = comp.sketches.add(plane(comp, comp.yZConstructionPlane, "x", xm * CM))
            m = sk.modelToSketchSpace
            L = sk.sketchCurves.sketchLines
            q = [m(PT(xm, y, z)) for z, y in p["pts"]]
            ls = [L.addByTwoPoints(q[0], q[1])]
            for qq in q[2:]:
                ls.append(L.addByTwoPoints(ls[-1].endSketchPoint, qq))
            if p.get("bend"):
                for a, b in zip(ls, ls[1:]):
                    sk.sketchCurves.sketchArcs.addFillet(a, a.endSketchPoint.geometry, b, b.startSketchPoint.geometry, p["bend"] * CM)
            pi = comp.features.pipeFeatures.createInput(comp.features.createPath(ls[0], True), op)
            pi.sectionSize = VI.createByReal(p["d"] * CM)
            if target is not None:
                pi.participantBodies = [target]
            f = comp.features.pipeFeatures.add(pi)
            f.name = name
        elif t == "rev" and "axis_yz" in p:
            # 기울어진 축 회전: 축 = 점 o [y, z] 을 지나는 방향 (0, ay, az)(x=0 평면 안), pts = [r, h](축에서 거리, 축 방향 거리)
            oy, oz = p["o"]
            ay, az = p["axis_yz"]
            n = math.hypot(ay, az)
            ay, az = ay / n, az / n
            uy, uz = -az, ay  # 축에 수직, x=0 평면 안
            sk = comp.sketches.add(comp.yZConstructionPlane)
            lines(sk, [PT(0, oy + r * uy + h * ay, oz + r * uz + h * az) for r, h in p["pts"]])
            hs = [q[1] for q in p["pts"]]
            ax = sk.sketchCurves.sketchLines.addByTwoPoints(sk.modelToSketchSpace(PT(0, oy + min(hs) * ay, oz + min(hs) * az)),
                                                            sk.modelToSketchSpace(PT(0, oy + max(hs) * ay, oz + max(hs) * az)))
            ax.isConstruction = True
            ri = comp.features.revolveFeatures.createInput(biggest(sk), ax, op)
            ri.setAngleExtent(False, VI.createByString("360 deg"))
            if target is not None:
                ri.participantBodies = [target]
            f = comp.features.revolveFeatures.add(ri)
            f.name = name
        elif t == "rev":
            cx, cz = p.get("c", [0, 0])
            sk = comp.sketches.add(plane(comp, comp.xZConstructionPlane, "y", -cz * CM))
            lines(sk, [PT(cx + r, y, cz) for r, y in p["pts"]])
            ys = [q[1] for q in p["pts"]]
            ax = sk.sketchCurves.sketchLines.addByTwoPoints(sk.modelToSketchSpace(PT(cx, min(ys), cz)), sk.modelToSketchSpace(PT(cx, max(ys), cz)))
            ax.isConstruction = True
            ri = comp.features.revolveFeatures.createInput(biggest(sk), ax, op)
            ri.setAngleExtent(False, VI.createByString("360 deg"))
            if target is not None:
                ri.participantBodies = [target]
            f = comp.features.revolveFeatures.add(ri)
            f.name = name
        else:
            raise ValueError(t)
        sk.name = name + "_sketch"
        if op == NEW:
            b = f.bodies.item(0)
            b.name = name
            bodies[name] = b
        b = bodies[name] if op == NEW else target
        for kind in ("v", "top", "front", "bottom", "all"):
            key = "fillet" if kind == "all" else f"fillet_{kind}"
            if p.get(key):
                fillet(comp, b, kind, p[key], f"{name}_{key}")

    os.makedirs(OUT, exist_ok=True)
    os.makedirs(OBJ, exist_ok=True)
    ex = design.exportManager
    f3d, stp = os.path.join(OUT, OID + ".f3d"), os.path.join(OUT, OID + ".step")
    assert ex.execute(ex.createFusionArchiveExportOptions(f3d))
    assert ex.execute(ex.createSTEPExportOptions(stp))
    report = {"output": OID, "files": {}, "bodies": {}, "components": []}
    for cname, occ in comps.items():
        comp = occ.component
        report["components"].append(cname)
        for b in comp.bRepBodies:
            bb = b.boundingBox
            mn, mx = bb.minPoint, bb.maxPoint  # Fusion cm → GLB mm [x0,y0,z0,x1,y1,z1]
            report["bodies"][f"{cname}/{b.name}"] = [round(v, 3) for v in (mn.x * 10, mn.z * 10, -mx.y * 10, mx.x * 10, mx.z * 10, -mn.y * 10)]
        o = ex.createOBJExportOptions(occ, os.path.join(OBJ, cname + ".obj"))
        try:
            o.unitType = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        except Exception:
            report["obj_unit_note"] = "unitType not settable"
        sd = G.get("mesh_surface_deviation_mm")
        if sd:  # 원통 몸체: 다각형 근사로 지름이 줄어드는 것(High 설정 약 0.1 mm)을 막는다
            o.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementCustom
            o.surfaceDeviation = sd  # 실측: OBJ 단위(mm)로 해석됨 (sd/10 을 주면 굽힘 오차가 0.002 mm 로 나옴)
            o.normalDeviation = math.radians(10)
            try:  # 긴 원뿔대 면이 가는 삼각형 제한(가로세로 비) 때문에 잘게 나뉘지 않게
                o.aspectRatio = 1000
                o.maximumEdgeLength = 1000
            except Exception:
                pass
        else:
            o.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        assert ex.execute(o)
    for p in (f3d, stp):
        report["files"][os.path.basename(p)] = os.path.getsize(p)
    report["timeline_count"] = design.timeline.count
    report["user_parameters"] = design.userParameters.count
    doc.close(False)
    print(json.dumps(report))
