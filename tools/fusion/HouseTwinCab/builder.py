"""장 부재 JSON → Fusion 바디 · 겹침 검사 · 치수 측정 · f3d/STEP/PNG 저장.

작업 JSON (`tools/fusion/cab_jobs.py`가 만든다):
  {"job_id", "label", "params": {"W": 600, ...}, "parts": [{"name", "role", "box": [x0,y0,z0,x1,y1,z1]}],
   "export": {"f3d": 경로, "step": 경로, "png": 경로}}
좌표는 HouseTwin 장 로컬 mm: x 폭(+오른쪽), y 높이(+위), z 깊이(+앞). Fusion이 Z-up이면 (x, -z, y)로 바꿔 넣고
돌려줄 때 다시 HouseTwin 좌표로 바꾼다.
"""
import json
import os

import adsk.core
import adsk.fusion

MM_PER_CM = 10.0


def _z_up(app):
    try:
        pref = app.preferences.generalPreferences.defaultModelingOrientation
        return pref == adsk.core.DefaultModelingOrientations.ZUpModelingOrientation
    except Exception:
        return False


def _to_fusion(p, zup):
    x, y, z = p
    return (x, -z, y) if zup else (x, y, z)


def _from_fusion(p, zup):
    x, y, z = p
    return (x, z, -y) if zup else (x, y, z)


def _box_body(tmp, box_mm, zup):
    x0, y0, z0, x1, y1, z1 = box_mm
    c = _to_fusion(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), zup)
    size = _to_fusion((x1 - x0, y1 - y0, z1 - z0), zup)
    center = adsk.core.Point3D.create(*(v / MM_PER_CM for v in c))
    obb = adsk.core.OrientedBoundingBox3D.create(
        center, adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 1, 0),
        abs(size[0]) / MM_PER_CM, abs(size[1]) / MM_PER_CM, abs(size[2]) / MM_PER_CM)
    return tmp.createBox(obb)


def _bbox_mm(bb, zup):
    a = _from_fusion(tuple(v * MM_PER_CM for v in (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z)), zup)
    b = _from_fusion(tuple(v * MM_PER_CM for v in (bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z)), zup)
    return [round(min(a[i], b[i]), 3) for i in range(3)] + [round(max(a[i], b[i]), 3) for i in range(3)]


def run(job_path):
    with open(job_path, encoding="utf-8") as f:
        job = json.load(f)
    app = adsk.core.Application.get()
    zup = _z_up(app)
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    try:
        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        root = design.rootComponent
        try:  # Fusion 2706부터 루트 부품 이름(= 문서 이름)은 못 바꾼다. 이름은 표시용이라 못 바꾸면 그대로 둔다.
            root.name = job.get("job_id", "cabinet")
        except RuntimeError:
            pass
        for key, value in (job.get("params") or {}).items():
            design.userParameters.add(key, adsk.core.ValueInput.createByString(f"{value} mm"), "mm",
                                      "HouseTwin 기준값 (코드와 같은 값)")
        tmp = adsk.fusion.TemporaryBRepManager.get()
        base = root.features.baseFeatures.add()
        base.startEdit()
        bodies = []
        for part in job["parts"]:
            body = root.bRepBodies.add(_box_body(tmp, part["box"], zup), base)
            body.name = f'{part["role"]}__{part["name"]}'
            bodies.append((part, body))
        base.finishEdit()
        live = list(root.bRepBodies)
        by_name = {b.name: b for b in live}

        out_parts = []
        for part, _ in bodies:
            body = by_name.get(f'{part["role"]}__{part["name"]}')
            got = _bbox_mm(body.boundingBox, zup) if body else None
            diff = max(abs(g - w) for g, w in zip(got, part["box"])) if got else None
            out_parts.append({"name": part["name"], "role": part["role"], "box_mm": got, "max_diff_mm": diff,
                              "volume_mm3": round(body.physicalProperties.volume * 1000.0, 1) if body else None})

        coll = adsk.core.ObjectCollection.create()
        for b in live:
            coll.add(b)
        inter = []
        if coll.count > 1:
            inp = design.createInterferenceInput(coll)
            inp.areCoincidentFacesIncluded = False
            res = design.analyzeInterference(inp)
            for i in range(res.count):
                r = res.item(i)
                vol = r.interferenceBody.volume * 1000.0 if r.interferenceBody else 0.0
                inter.append({"a": r.entityOne.name, "b": r.entityTwo.name, "volume_mm3": round(vol, 2)})

        overall = None
        if live:
            boxes = [_bbox_mm(b.boundingBox, zup) for b in live]
            overall = [min(b[i] for b in boxes) for i in range(3)] + [max(b[i + 3] for b in boxes) for i in range(3)]

        exports = {}
        em = design.exportManager
        spec = job.get("export") or {}
        if spec.get("f3d"):
            os.makedirs(os.path.dirname(spec["f3d"]), exist_ok=True)
            em.execute(em.createFusionArchiveExportOptions(spec["f3d"], root))
            exports["f3d"] = spec["f3d"]
        if spec.get("step"):
            os.makedirs(os.path.dirname(spec["step"]), exist_ok=True)
            em.execute(em.createSTEPExportOptions(spec["step"], root))
            exports["step"] = spec["step"]
        if spec.get("png"):
            vp = app.activeViewport
            cam = vp.camera
            cam.viewOrientation = adsk.core.ViewOrientations.IsoTopRightViewOrientation
            cam.isFitView = True
            vp.camera = cam
            vp.refresh()
            os.makedirs(os.path.dirname(spec["png"]), exist_ok=True)
            vp.saveAsImageFile(spec["png"], 1200, 900)
            exports["png"] = spec["png"]

        return {"ok": True, "job_id": job.get("job_id"), "fusion_version": app.version, "z_up": zup,
                "bodies": len(live), "overall_mm": overall, "parts": out_parts,
                "interferences": inter, "exports": exports}
    finally:
        doc.close(False)
