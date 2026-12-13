"""모델(형상 그룹) 하나를 정해진 단계로 만든다. 각 단계는 결과 파일을 쓰고 한 줄 요약만 출력한다 (토큰 절약).

사용: python tools/modeling/induction/run_family.py <FAMILY> [단계,...] [--out <폴더>]
단계(기본 전부, 순서대로):
  print    인쇄 텍스처        source/textures/<FAMILY>_print.png
  fusion   Fusion 원본·OBJ    source/<FAMILY>.f3d·.step, _local/work/<FAMILY>/obj/   (Fusion 켜고 MCP 서버 켜 둘 것)
  reopen   F3D·STEP 다시 열기  qa/fusion-reopen.json
  blender  BLEND·GLB          source/<FAMILY>.blend, web/<FAMILY>.glb
  inspect  GLB 검사           qa/glb-inspection.json
  render   SKU별 3구도 렌더    qa/renders/<SKU>-{top,oblique,side}.png
  compare  공식 사진 비교      _local/work/<FAMILY>/qa_compare/*.jpg + contact-sheet.jpg (Claude는 이 한 장만 본다)
           사진 번호는 build-config photos (SKU마다 다르면 photos.per_sku: {SKU: {side: "m05"}})
  qa       치수·설치·외관 기록  qa/dimension-check.json, installation-tests.json, appearance-score.json
  package  메타데이터·ZIP      metadata/*.json, integration/*.json, _local/dist/*.zip
--out 을 주면 print·fusion·blender·inspect·render 결과를 그 폴더에 쓴다 (기존 파일과 비교할 때).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from family import ROOT, TOOLS, Family  # noqa: E402

BLENDER = os.environ.get("BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
ALL = ["print", "fusion", "reopen", "blender", "inspect", "render", "compare", "qa", "package"]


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


def main():
    global WORK
    args = sys.argv[1:]
    out = None
    if "--out" in args:
        i = args.index("--out")
        out = Path(args[i + 1])
        del args[i:i + 2]
    F = Family(args[0])
    steps = args[1].split(",") if len(args) > 1 else ALL
    D = out or F.dir
    WORK = ROOT / "_local" / "work" / F.id
    WORK.mkdir(parents=True, exist_ok=True)
    OBJ = (out / "obj") if out else WORK / "obj"
    fulls = [F.full(s) for s in F.skus]
    glb = D / "web" / f"{F.id}.glb"
    qa_out = (out / "qa") if out else F.dir / "qa"
    qa_out.mkdir(parents=True, exist_ok=True)
    for st in steps:
        if st == "print":
            p = D / "source" / "textures" / f"{F.id}_print.png"
            print(sh([sys.executable, TOOLS / "make_print.py", F.id, p], st).strip())
        elif st == "fusion":
            r = fusion("fusion_build.py", SPEC=F.dir / "metadata" / "geometry-spec.json", OUT=D / "source", OBJ=OBJ, SKUS=",".join(fulls))
            (WORK / "fusion-build.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
            print(f"fusion bodies={len(r['bodies'])} timeline={r['timeline_count']} params={r['user_parameters']} files={r['files']}")
        elif st == "reopen":
            r = fusion("fusion_reopen_check.py", SRC=D / "source", NAME=F.id, QA=qa_out)
            (qa_out / "fusion-reopen.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
            print("reopen", {k: (len(v.get("bodies", {})), v.get("timeline_count")) for k, v in r.items() if isinstance(v, dict)})
        elif st == "blender":
            o = sh([BLENDER, "--background", "--factory-startup", "--python", TOOLS / "blender_build.py", "--", ROOT, F.id, OBJ, D], st)
            info = json.loads(next(l for l in o.splitlines() if l.startswith("BUILD_INFO "))[11:])
            print(f"blender objects={sorted(info['objects'])}")
        elif st == "inspect":
            sh([sys.executable, TOOLS / "inspect_glb.py", glb, qa_out / "glb-inspection.json", "--expect", ",".join(fulls)], st)
            j = json.loads((qa_out / "glb-inspection.json").read_text(encoding="utf-8"))
            vc = j.get("variant_check", {})
            print(f"inspect size_mm={j['size_mm']} variants_ok={vc.get('names_and_order_match')} mapped={vc.get('every_variant_has_mapping')} "
                  f"bytes={glb.stat().st_size} warnings={len(j.get('warnings', []))}")
        elif st == "render":
            ren = qa_out / "renders"
            ren.mkdir(parents=True, exist_ok=True)
            o = sh([BLENDER, "--background", "--factory-startup", "--python", TOOLS / "blender_render_qa.py", "--", glb, ren, ",".join(fulls)], st)
            print(f"render {o.count('RENDERED')} images -> {ren}")
        elif st == "compare":
            cmp_dir = WORK / "qa_compare"
            gal = ROOT / "_local" / "lge" / "gallery" / F.id
            if not gal.exists():
                gal = ROOT / "_local" / "lge" / "gallery"
            ph = F.cfg["photos"]
            groups = {}  # 사진 번호가 같은 SKU끼리 (photos.per_sku 로 SKU별 번호를 바꿀 수 있다)
            for s in F.skus:
                p = {k: ph.get("per_sku", {}).get(s, {}).get(k, ph[k]) for k in ("top", "oblique", "side")}
                groups.setdefault(f"{p['top']},{p['oblique']},{p['side']}", []).append(s)
            for nums, ss in groups.items():
                sh([sys.executable, TOOLS / "make_compare.py", qa_out / "renders", gal, cmp_dir, ",".join(ss), nums], st)
            from PIL import Image
            ims = sorted(cmp_dir.glob("*-compare.jpg"))
            sheet = Image.new("RGB", (900, 315 * len(ims) // 2 + 315), "white")
            for i, p in enumerate(ims):
                sheet.paste(Image.open(p).resize((450, 236)), ((i % 2) * 450, (i // 2) * 240))
            sheet = sheet.crop((0, 0, 900, ((len(ims) + 1) // 2) * 240))
            sheet.save(WORK / "contact-sheet.jpg", quality=80)
            print(f"compare {len(ims)} images, contact sheet {sheet.size} -> {(WORK / 'contact-sheet.jpg').relative_to(ROOT)}")
        elif st == "qa":
            o = sh([sys.executable, TOOLS / "qa_family.py", F.id], st)
            print(" | ".join(l for l in o.splitlines() if l.startswith(("max dev", "install", "appearance")))[:400])
        elif st == "package":
            o = sh([sys.executable, TOOLS / "package_family.py", F.id] + ([out / "dist"] if out else []), st)
            print(o.strip().splitlines()[-1][:400])
        else:
            raise SystemExit(f"모르는 단계: {st}")


if __name__ == "__main__":
    main()
