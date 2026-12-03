"""Fusion 안에서 실행: 저장한 F3D·STEP을 새 문서로 다시 열어 부품별 치수(mm)와 편집 이력을 기록한다.

실행: python tools/modeling/tv/fusion_mcp.py tools/modeling/tv/fusion_reopen_check.py \
        --set SRC=<source 폴더> --set NAME=LCD-STD-75-stand --set QA=<qa 폴더>
"""
import adsk.core
import adsk.fusion
import json
import os

SRC = r"@@SRC@@"
NAME = r"@@NAME@@"
QA = r"@@QA@@"


def bodies(design):
    out = {}
    for occ in design.rootComponent.allOccurrences:
        for b in occ.component.bRepBodies:
            bb = b.boundingBox
            out[f"{occ.component.name}/{b.name}"] = [round(v * 10, 3) for v in (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z, bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z)]
    for b in design.rootComponent.bRepBodies:
        bb = b.boundingBox
        out[f"root/{b.name}"] = [round(v * 10, 3) for v in (bb.minPoint.x, bb.minPoint.y, bb.minPoint.z, bb.maxPoint.x, bb.maxPoint.y, bb.maxPoint.z)]
    return out


def run(_context: str):
    app = adsk.core.Application.get()
    im = app.importManager
    os.makedirs(QA, exist_ok=True)
    report = {}
    for kind, opts in (("f3d", im.createFusionArchiveImportOptions(os.path.join(SRC, NAME + ".f3d"))),
                       ("step", im.createSTEPImportOptions(os.path.join(SRC, NAME + ".step")))):
        doc = im.importToNewDocument(opts)
        design = adsk.fusion.Design.cast(app.activeProduct)
        parametric = design.designType == adsk.fusion.DesignTypes.ParametricDesignType
        r = {"bodies": bodies(design), "parametric": parametric,
             "timeline_count": design.timeline.count if parametric else None,
             "user_parameters": design.userParameters.count if parametric else None,
             "attributes": {a.name: a.value for a in design.attributes.itemsByGroup("HouseTwin")}}
        if kind == "f3d":
            vp = app.activeViewport
            cam = vp.camera
            cam.viewOrientation = adsk.core.ViewOrientations.IsoTopRightViewOrientation
            cam.isFitView = True
            vp.camera = cam
            vp.fit()
            img = os.path.join(QA, "fusion-reopen-" + NAME + "-iso.png")
            vp.saveAsImageFile(img, 1200, 900)
            r["image"] = os.path.basename(img)
        report[kind] = r
        doc.close(False)
    print(json.dumps(report))
