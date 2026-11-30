"""Run through Fusion MCP: imports selected baseline, revises parametric exterior.
Local paths are derived from this script, not historical absolute source paths.
"""
import adsk.core, adsk.fusion, json
from pathlib import Path

def run(_context: str):
    repo=Path(__file__).resolve().parents[2]
    model=repo/'models/lg/refrigerators/G646GBB341.AKOR'
    app=adsk.core.Application.get()
    doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(model/'source/baseline/G646-KnockOn.f3d')))
    d=adsk.fusion.Design.cast(app.activeProduct); root=d.rootComponent
    d.userParameters.itemByName('lower_top').expression='813 mm'
    d.userParameters.itemByName('door_gap').expression='47 mm'
    d.computeAll()
    def prism(comp,name,lo,hi,cut=False):
        planeinput=comp.constructionPlanes.createInput()
        planeinput.setByOffset(comp.xYConstructionPlane,adsk.core.ValueInput.createByReal(lo[2]/10))
        plane=comp.constructionPlanes.add(planeinput)
        sketch=comp.sketches.add(plane); sketch.name=name+'_profile'
        sketch.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(lo[0]/10,lo[1]/10,0),adsk.core.Point3D.create(hi[0]/10,hi[1]/10,0))
        op=adsk.fusion.FeatureOperations.CutFeatureOperation if cut else adsk.fusion.FeatureOperations.NewBodyFeatureOperation
        inp=comp.features.extrudeFeatures.createInput(sketch.profiles.item(0),op)
        inp.setDistanceExtent(False,adsk.core.ValueInput.createByReal((hi[2]-lo[2])/10))
        if cut: inp.participantBodies=list(comp.bRepBodies)
        feature=comp.features.extrudeFeatures.add(inp)
        feature.name=name
        if not cut: feature.bodies.item(0).name=name
        sketch.isVisible=False; plane.isLightBulbOn=False
        return feature
    for o in root.allOccurrences:
        if o.component.name in ['Upper1Frame','Upper1Panel']:
            prism(o.component,'KnockOn_aperture',[84,-370,989],[376,-270,1732],True)
    # Delete only the outdated pane in this new working document.
    for b in list(root.bRepBodies):
        if b.name=='KnockOnWindowOff_Estimated': b.deleteMe()
    prism(root,'knockon_glass',[84,-354.5,989],[376,-351.5,1732])
    ex=d.exportManager
    out=model/'source/v2'
    assert ex.execute(ex.createFusionArchiveExportOptions(str(out/'G646GBB341-v2.f3d')))
    assert ex.execute(ex.createSTEPExportOptions(str(out/'G646GBB341-v2.step')))
    print('EXTERIOR_F3D_STEP_SAVED',d.timeline.count)
