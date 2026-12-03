// 2026-12-02 전달받은 냉장고 27개(LG-fridges-all-handoff-20261202)와 인덕션 10개 모델(HouseTwin-LG-Induction v01)을 우리 사이트 모델로 옮긴다.
//   node tools/catalog/import_fridge_induction_handoff.mjs <냉장고 압축 푼 폴더> <인덕션 web ZIP들을 모델별로 푼 폴더> [--deps <node_modules가 있는 폴더>]
//   인덕션 폴더: <폴더>/<모델>/web/<모델>.glb (BEI3AN-E는 이름 없는 HouseTwin-LG-Induction-web-v01.zip)
// 필요한 패키지: @gltf-transform/core, @gltf-transform/extensions, @gltf-transform/functions, meshoptimizer, sharp
// 하는 일
//   - 냉장고: 문 열리는 모델(web/<모델>-interactive.glb)의 노드 이름·부모 관계·경첩 축·위치 값은 그대로 두고, 클립만 뺀 뒤 meshopt로 눌러 담는다
//     (클립은 컨트롤러와 같이 쓰지 말라는 안내). 위치 값을 양자화하지 않아 닫힌 치수와 경첩 축이 그대로다
//     metadata/parts-motion.json은 rigs/<모델>.json으로, 컨트롤러(integration/*-controller.mjs)는 apps/web/js/rigs/로 고치지 않고 옮긴다
//     문 하나짜리(A202·B053·B103)는 화면이 읽는 hinges를 spec.door에서 만들어 덧붙인다 (컨트롤러는 쓰지 않는 칸)
//   - 인덕션: 안내서(HANDOFF-v01.md) 3번 표대로 모델 하나를 여러 SKU가 같이 쓰고 variant(전체 SKU 코드)로 유리 색을 고른다. 눌러 담기만 한다
//   - 썸네일: 냉장고는 검수 사진 qa/closed-threequarter.png를 360px webp로 (이미 있는 사진도 바꾼다)
//   - index.json·handoff.json 항목을 고치고, 안 쓰게 된 옛 GLB를 지운다. 카탈로그·lineup은 tools/catalog/add_fridge_induction_handoff.py
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const args = process.argv.slice(2);
const [fridgeSrc, inductionSrc] = args;
const depsAt = args.includes("--deps") ? args[args.indexOf("--deps") + 1] : process.cwd();
if (!fridgeSrc || !fs.existsSync(path.join(fridgeSrc, "MODEL-STATUS.json")) || !inductionSrc || !fs.existsSync(inductionSrc)) {
  console.error("냉장고 압축 푼 폴더(MODEL-STATUS.json이 있는 곳)와 인덕션 폴더를 알려 주세요"); process.exit(1);
}
const req = createRequire(path.join(path.resolve(depsAt), "package.json"));
const load = (name) => import(pathToFileURL(req.resolve(name)).href);
const { NodeIO } = await load("@gltf-transform/core");
const { ALL_EXTENSIONS, EXTMeshoptCompression } = await load("@gltf-transform/extensions");
const { dedup, textureCompress } = await load("@gltf-transform/functions");
const { MeshoptEncoder, MeshoptDecoder } = await load("meshoptimizer");
const sharp = (await load("sharp")).default;
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const OUT = path.join(ROOT, "apps/web/models/products");
const IMG = path.join(ROOT, "apps/web/img/products");
const RIGJS = path.join(ROOT, "apps/web/js/rigs");
const FRIDGE_PACKAGE = "LG-fridges-all-handoff-20261202";
const INDUCTION_PACKAGE = "HouseTwin-LG-Induction-v01";
const INDUCTIONS = {
  "BEI3AN-E": ["BEI3ANHLE", "BEI3ANBLE", "BEI3ANPLE"], "BEI3HK-E": ["BEI3HKHLE", "BEI3HKBLE", "BEI3HKSLE"],
  "BEI3QK-OE": ["BEI3QKBLOE", "BEI3QKHLOE"], "BEF3ANHL-E": ["BEF3ANHLE", "BEF3ANHLOE"],
  "BEI3QH-E": ["BEI3QEBLOE", "BEI3QMBLOE", "BEI3HRBLE", "BEI3HSBLE"], "BEI3AMBL-OE": ["BEI3AMBLOE"], "BEI3ASML-OE": ["BEI3ASMLOE"],
  "BEF3ASML-E": ["BEF3ASMLE", "BEF3ASMLOE"], "BEI3AMB4-E": ["BEI3AMB4E"], "BEF3AMB4-E": ["BEF3AMB4E"],
};
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder });
const hash6 = (buf) => crypto.createHash("sha256").update(buf).digest("hex").slice(0, 6);
const readJson = (p) => JSON.parse(fs.readFileSync(p, "utf-8"));

/** 노드·위치 값을 건드리지 않고 눌러 담는다. 클립과 겹치는 데이터만 뺀다 */
async function pack(file, stem) {
  const doc = await io.read(file);
  for (const a of doc.getRoot().listAnimations()) a.dispose();
  // 화면이 덧칠하는 재질 이름(창 유리 "glass", 고른 색 "finish")과 겹치면 이름만 바꾼다. 재질 값은 그대로
  for (const m of doc.getRoot().listMaterials()) if (["glass", "finish"].includes(m.getName())) m.setName(`handoff_${m.getName()}`);
  await doc.transform(dedup({ propertyTypes: ["Accessor", "Texture"] }), textureCompress({ encoder: sharp, targetFormat: "webp", resize: [1024, 1024] }));
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
  const bytes = Buffer.from(await io.writeBinary(doc));
  const name = `${stem}-${hash6(bytes)}.glb`;
  fs.writeFileSync(path.join(OUT, name), bytes);
  return { name, kb: Math.round(bytes.length / 1024), was: Math.round(fs.statSync(file).size / 1024) };
}

const indexPath = path.join(OUT, "index.json"), handoffPath = path.join(OUT, "handoff.json");
const index = readJson(indexPath), handoff = readJson(handoffPath);
fs.mkdirSync(path.join(OUT, "rigs"), { recursive: true });

// ---------- 냉장고 ----------
const status = readJson(path.join(fridgeSrc, "MODEL-STATUS.json"));
const controllers = new Map(); // 내용이 같은 컨트롤러는 한 번만 옮긴다 (selected-controller는 16개 모델이 같이 쓴다)
for (const s of status) {
  const sku = s.sku.split(".")[0], dir = path.join(fridgeSrc, "models/lg/refrigerators", s.sku);
  const spec = readJson(path.join(dir, "metadata/parts-motion.json"));
  if (spec.sku !== s.sku) throw new Error(`${s.sku}: parts-motion.json SKU가 다르다`);
  if (!spec.hinges && spec.door) {
    spec.hinges = { door_main: { min_deg: 0, max_deg: spec.door.max_deg, host_note: "화면용: spec.door에서 만든 칸. 컨트롤러는 spec.door를 쓴다" } };
  }
  fs.writeFileSync(path.join(OUT, "rigs", `${sku}.json`), JSON.stringify(spec, null, 1) + "\n");
  const ctrl = fs.readdirSync(path.join(dir, "integration")).find((f) => f.endsWith("-controller.mjs"));
  const code = fs.readFileSync(path.join(dir, "integration", ctrl), "utf-8");
  const key = hash6(Buffer.from(code));
  if (!controllers.has(key)) {
    const taken = [...controllers.values()].some((c) => c.from === ctrl);
    const out = `${ctrl.replace("-controller.mjs", "")}${taken ? "-" + sku.toLowerCase() : ""}.js`;
    fs.writeFileSync(path.join(RIGJS, out), `// ${s.sku} 전달본(${FRIDGE_PACKAGE}) integration/${ctrl} 그대로. 고치지 않는다\n${code}`);
    controllers.set(key, { from: ctrl, file: out, skus: [] });
    // 컨트롤러가 같이 부르는 파일(G646의 g646-kinematics.mjs)도 이름 그대로 옮긴다
    for (const [, dep] of code.matchAll(/from\s*['"]\.\/([\w.-]+)['"]/g)) fs.copyFileSync(path.join(dir, "integration", dep), path.join(RIGJS, dep));
  }
  controllers.get(key).skus.push(sku);
  const r = await pack(path.join(dir, "web", `${sku}-interactive.glb`), `${sku}-interactive`);
  const old = index.models[sku]?.bbox_mm; // G646GBB341 parts-motion에는 외형 칸이 없다 (지난번 전달본과 같은 914×1860×709)
  const [w, h, d] = spec.nominal_whd_mm ?? [old.w, old.h, old.d];
  index.models[sku] = { file: r.name, layout: "handoff", bbox_mm: { w, h, d }, rig: `rigs/${sku}.json` };
  const cfg = path.join(dir, "metadata/model-configuration.json");
  handoff.models[sku] = {
    package_id: FRIDGE_PACKAGE, family_id: `${sku}-interactive`, handoff_sku: s.sku,
    color: (fs.existsSync(cfg) && readJson(cfg).color) || handoff.models[sku]?.color || null,
    datum: "floor_center", y0_mm: 0, revision: `${FRIDGE_PACKAGE} (${s.status})`,
  };
  const shot = path.join(dir, "qa/closed-threequarter.png");
  // 검수 사진이 없는 모델(T876MEE1H1)은 있던 썸네일을 둔다. 이번에는 닫힌 모델을 3/4 시점으로 찍어 넣었다
  if (fs.existsSync(shot)) await sharp(shot).trim().resize(360, 360, { fit: "contain", background: "#ffffff" }).flatten({ background: "#ffffff" }).webp({ quality: 82 }).toFile(path.join(IMG, `${sku}.webp`));
  console.log(sku, ctrl, `${r.was} KB → ${r.kb} KB`, fs.existsSync(shot) ? "" : "(사진 없음)");
}
fs.writeFileSync(path.join(OUT, "rigs/controllers.json"), JSON.stringify([...controllers.values()], null, 1) + "\n");

// ---------- 인덕션 ----------
for (const [model, skus] of Object.entries(INDUCTIONS)) {
  const r = await pack(path.join(inductionSrc, model, "web", `${model}.glb`), model);
  const given = readJson(path.join(inductionSrc, model, "integration/housetwin-index-entry.json"));
  const entries = given.models ?? given;
  for (const sku of skus) {
    const e = entries[sku] ?? index.models[sku];
    index.models[sku] = { file: r.name, variant: `${sku}.AKOR`, layout: "handoff", bbox_mm: e.bbox_mm };
    handoff.models[sku] = {
      package_id: INDUCTION_PACKAGE, family_id: model, handoff_sku: `${sku}.AKOR`, color: handoff.models[sku]?.color ?? null,
      datum: "countertop_contact_plane_center", y0_mm: -55, revision: `${INDUCTION_PACKAGE} ${model}`,
    };
  }
  console.log(model, skus.join(" "), `${r.was} KB → ${r.kb} KB`);
}

fs.writeFileSync(indexPath, JSON.stringify(index, null, 1) + "\n");
fs.writeFileSync(handoffPath, JSON.stringify(handoff, null, 1) + "\n");
const used = new Set(Object.values(index.models).map((e) => e.file));
for (const c of Object.values(readJson(path.join(OUT, "companions.json")).models)) used.add(c.file);
for (const f of fs.readdirSync(OUT)) if (f.endsWith(".glb") && !used.has(f)) { fs.unlinkSync(path.join(OUT, f)); console.log("지움", f); }
