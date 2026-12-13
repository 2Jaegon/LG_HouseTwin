"""Fusion 안에서 실행: 저장한 F3D·STEP을 새 문서로 다시 열어 부품별 치수(mm)와 편집 이력을 기록한다.
(공기청정기 판, 정수기와 같음: 치수는 GLB 축 mm [x0,y0,z0,x1,y1,z1] 로 기록)

실행: python tools/modeling/air-purifier/fusion_mcp.py tools/modeling/air-purifier/fusion_reopen_check.py \
        --set SRC=<source 폴더> --set NAME=DESK-168-desk --set QA=<qa 폴더>
"""
import adsk.core
import adsk.fusion
import json
import os

SRC = r"@@SRC@@"
NAME = r"@@NAME@@"
QA = r"@@QA@@"


def _bb(b):
    """Fusion(cm, Z 위, 정면 -Y) → GLB mm [x0, y0, z0, x1, y1, z1] (fusion_build 보고서와 같은 축)"""
    mn, mx = b.boundingBox.minPoint, b.boundingBox.maxPoint
    return [round(v, 3) for v in (mn.x * 10, mn.z * 10, -mx.y * 10, mx.x * 10, mx.z * 10, -mn.y * 10)]


def bodies(design):
    out = {}
    for occ in design.rootComponent.allOccurrences:
        for b in occ.component.bRepBodies:
            out[f"{occ.component.name}/{b.name}"] = _bb(b)
    for b in design.rootComponent.bRepBodies:
        out[f"root/{b.name}"] = _bb(b)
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
        report[kind] = r
        doc.close(False)
    print(json.dumps(report))
