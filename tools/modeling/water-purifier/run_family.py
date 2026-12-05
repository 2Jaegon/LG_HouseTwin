"""정수기 가족(형상 그룹) 하나를 정해진 단계로 만든다. 가족 하나가 출력(GLB) 하나 이상을 낸다(빌트인은 본체·파우셋 2개).
각 단계는 결과 파일을 쓰고 한 줄 요약만 출력한다 (토큰 절약). 로그: _local/work/<FAMILY>/<단계>.log

사용: python tools/modeling/water-purifier/run_family.py <FAMILY> [단계,...] [--only <출력 id>]
단계(기본 전부, 순서대로):
  decal    인쇄 데칼 텍스처      source/textures/<FAMILY>_<kind>.png
  fusion   Fusion 원본·OBJ       source/<출력>.f3d·.step, _local/work/<FAMILY>/obj/<출력>/   (Fusion 켜고 MCP 서버 켜 둘 것)
  reopen   F3D·STEP 다시 열기     qa/fusion-reopen.json (출력별)
  blender  BLEND·GLB             source/<출력>.blend, web/<출력>.glb
  inspect  GLB 검사              qa/glb-inspection.json (출력별)
  fit      사진 카메라 맞추기     metadata/photo-cameras.json (이미 있는 사진은 건너뜀)
  render   SKU별 사진 구도 렌더   qa/renders/<SKU>-<view>.png
  compare  공식 사진 비교         _local/work/<FAMILY>/qa_compare/*.jpg + contact-sheet.jpg (Claude 는 이 한 장만 본다)
  qa       치수·설치·외관 기록    qa/dimension-check.json, installation-tests.json, appearance-score.json (+ metadata/installation 규칙)
  package  메타데이터·ZIP         metadata/*.json, integration/*, _local/dist/*.zip
"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import ROOT, TOOLS, Family  # noqa: E402

BLENDER = os.environ.get("BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
ALL = ["decal", "fusion", "reopen", "blender", "inspect", "fit", "render", "compare", "qa", "package"]


def sh(args, tag):
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    log = WORK / f"{tag}.log"
    log.write_text(r.stdout + "\n--- stderr ---\n" + r.stderr, encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit(f"[{tag}] 실패 (exit {r.returncode}). 로그: {log.relative_to(ROOT)}\n" + r.stderr[-800:])
    return r.stdout


def fusion(script, **kw):
    from fusion_mcp import run_script
    s = (TOOLS / script).read_text(encoding="utf-8")
    for k, v in kw.items():
        s = s.replace(f"@@{k}@@", str(v))
    out = run_script(s)
    return json.loads(out[out.index("{"):])


def upd(path, key, val):
    d = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    d[key] = val
    path.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    global WORK
    args = sys.argv[1:]
    only = None
    if "--only" in args:
        i = args.index("--only")
        only = args[i + 1]
        del args[i:i + 2]
    F = Family(args[0])
    steps = args[1].split(",") if len(args) > 1 else ALL
    D = F.dir
    WORK = ROOT / "_local" / "work" / F.id
    WORK.mkdir(parents=True, exist_ok=True)
    QA = D / "qa"
    QA.mkdir(parents=True, exist_ok=True)
    outs = [o for o in F.outputs if only in (None, o["id"])]
    for st in steps:
        if st == "decal":
            print(sh([sys.executable, TOOLS / "make_decal.py", F.id, D / "source" / "textures"], st).strip())
            continue
        if st in ("fit", "compare", "qa", "package"):
            if st == "qa":
                sh([sys.executable, TOOLS / "install_rules.py", F.id], "install_rules")
            script = {"fit": "fit_camera.py", "compare": "make_compare.py", "qa": "qa_family.py", "package": "package_family.py"}[st]
            o = sh([sys.executable, TOOLS / script, F.id] + ([only] if st == "fit" and only else []), st)
            print(o.strip().splitlines()[-1][:600])
            continue
        for O in outs:
            oid = O["id"]
            obj = WORK / "obj" / oid
            fulls = [F.full(s) for s in O["skus"]]
            glb = D / "web" / f"{oid}.glb"
            if st == "fusion":
                r = fusion("fusion_build.py", SPEC=D / "metadata" / "geometry-spec.json", OID=oid, OUT=D / "source", OBJ=obj, SKUS=",".join(fulls))
                upd(WORK / "fusion-build.json", oid, r)
                print(f"fusion {oid} bodies={len(r['bodies'])} components={r['components']} timeline={r['timeline_count']} files={r['files']}")
            elif st == "reopen":
                r = fusion("fusion_reopen_check.py", SRC=D / "source", NAME=oid, QA=QA)
                upd(QA / "fusion-reopen.json", oid, r)
                print("reopen", oid, {k: (len(v.get("bodies", {})), v.get("timeline_count")) for k, v in r.items() if isinstance(v, dict)})
            elif st == "blender":
                o = sh([BLENDER, "--background", "--factory-startup", "--python", TOOLS / "blender_build.py", "--", ROOT, F.id, oid, obj], f"{st}-{oid}")
                info = json.loads(next(l for l in o.splitlines() if l.startswith("BUILD_INFO "))[11:])
                print(f"blender {oid} objects={sorted(info['objects'])}")
            elif st == "inspect":
                tmp = WORK / f"inspect-{oid}.json"
                sh([sys.executable, TOOLS / "inspect_glb.py", glb, tmp, "--expect", ",".join(fulls)], f"{st}-{oid}")
                j = json.loads(tmp.read_text(encoding="utf-8"))
                upd(QA / "glb-inspection.json", oid, j)
                vc = j.get("variant_check", {})
                print(f"inspect {oid} size_mm={j['size_mm']} variants_ok={vc.get('names_and_order_match')} mapped={vc.get('every_variant_has_mapping')} "
                      f"bytes={glb.stat().st_size} warnings={len(j.get('warnings', []))}")
            elif st == "render":
                ren = QA / "renders"
                ren.mkdir(parents=True, exist_ok=True)
                o = sh([BLENDER, "--background", "--factory-startup", "--python", TOOLS / "blender_render_qa.py", "--", ROOT, F.id, oid, glb, ren], f"{st}-{oid}")
                print(f"render {oid} {o.count('RENDERED')} images -> {ren.relative_to(ROOT)}")
            else:
                raise SystemExit(f"모르는 단계: {st}")


if __name__ == "__main__":
    main()
