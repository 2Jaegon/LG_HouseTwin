// 2026-12-03 전달받은 묶음(LG-fridges-and-kimchi-47-handoff-20261203)에서 김치냉장고 20개를 우리 사이트 모델로 옮긴다.
//   node tools/catalog/import_kimchi_handoff.mjs <압축 푼 폴더> [--deps <node_modules가 있는 폴더>]
// 필요한 패키지: @gltf-transform/core, @gltf-transform/extensions, @gltf-transform/functions, meshoptimizer, sharp
// 하는 일
//   - 문·뚜껑·서랍이 움직이는 모델(web/<모델>-interactive.glb)을 노드·클립 그대로 meshopt로 눌러 담는다.
//     김치냉장고 컨트롤러는 GLB 클립(<노드>_open)을 재생해 움직이므로 클립을 빼지 않는다 (냉장고·식기세척기와 다른 점)
//   - metadata/parts-motion.json을 rigs/<모델>.json으로 옮기고, 화면이 읽는 hinges(회전하는 문·뚜껑)를 덧붙인다
//   - 컨트롤러(tools/modeling/kimchi/viewer/kimchi-controller.mjs)는 three 불러오는 줄만 우리 경로로 바꿔 apps/web/js/rigs/kimchi-controller.js로 옮긴다
//   - 같은 묶음의 냉장고 27개는 건드리지 않는다 (지난 전달본 그대로)
//   - 썸네일: 검수 사진 qa/closed-threequarter.png를 360px webp로
//   - index.json·handoff.json을 고치고, 안 쓰게 된 옛 GLB를 지운다. 카탈로그·lineup은 tools/catalog/add_kimchi_handoff.py
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const args = process.argv.slice(2);
const [src] = args;
const depsAt = args.includes("--deps") ? args[args.indexOf("--deps") + 1] : process.cwd();
const KDIR = src && path.join(src, "models/lg/kimchi-refrigerators");
if (!src || !fs.existsSync(KDIR)) { console.error("압축 푼 폴더(models/lg/kimchi-refrigerators가 있는 곳)를 알려 주세요"); process.exit(1); }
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
const PACKAGE = "LG-fridges-and-kimchi-47-handoff-20261203";
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder });
const readJson = (p) => JSON.parse(fs.readFileSync(p, "utf-8"));
const hash6 = (buf) => crypto.createHash("sha256").update(buf).digest("hex").slice(0, 6);

async function pack(file, stem) {
  const doc = await io.read(file);
  for (const m of doc.getRoot().listMaterials()) if (["glass", "finish"].includes(m.getName())) m.setName(`handoff_${m.getName()}`);
  await doc.transform(dedup({ propertyTypes: ["Accessor", "Texture"] }), textureCompress({ encoder: sharp, targetFormat: "webp", resize: [1024, 1024] }));
  doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
  const bytes = Buffer.from(await io.writeBinary(doc));
  const name = `${stem}-${hash6(bytes)}.glb`;
  fs.writeFileSync(path.join(OUT, name), bytes);
  return { name, kb: Math.round(bytes.length / 1024), was: Math.round(fs.statSync(file).size / 1024) };
}

// 컨트롤러: three 불러오는 줄만 바꾼다
const ctrlSrc = path.join(src, "tools/modeling/kimchi/viewer/kimchi-controller.mjs");
const code = fs.readFileSync(ctrlSrc, "utf-8").replace(/^import \* as THREE from '[^']+';/m, 'import * as THREE from "three";');
if (!code.startsWith('import * as THREE from "three";')) throw new Error("kimchi-controller.mjs의 three 불러오는 줄을 못 찾았다");
fs.writeFileSync(path.join(ROOT, "apps/web/js/rigs/kimchi-controller.js"),
  `// ${PACKAGE} tools/modeling/kimchi/viewer/kimchi-controller.mjs. three 불러오는 경로만 바꾸고 고치지 않는다\n${code}`);

const indexPath = path.join(OUT, "index.json"), handoffPath = path.join(OUT, "handoff.json");
const index = readJson(indexPath), handoff = readJson(handoffPath);
for (const full of fs.readdirSync(KDIR).sort()) {
  const sku = full.split(".")[0], dir = path.join(KDIR, full);
  const man = readJson(path.join(dir, "metadata/delivery-manifest.json"));
  const motion = readJson(path.join(dir, "metadata/parts-motion.json"));
  if (man.sku !== full || motion.sku !== full) throw new Error(`${full}: SKU가 다르다`);
  const spec = {
    sku: full, package_id: PACKAGE, installation_type: man.installation_type,
    nodes: motion.nodes,
    hinges: Object.fromEntries(Object.entries(motion.nodes).filter(([, v]) => v.kind === "rotation").map(([k, v]) => [k, { min_deg: 0, max_deg: v.max_deg }])),
    note: "문·뚜껑 최대각 중 공식 값은 official_max_deg, 서랍 이동량과 나머지는 전달본 시각화 임시값. 설치 판정에 쓰지 않는다",
  };
  fs.writeFileSync(path.join(OUT, "rigs", `${sku}.json`), JSON.stringify(spec, null, 1) + "\n");
  const r = await pack(path.join(dir, "web", `${sku}-interactive.glb`), `${sku}-interactive`);
  const [w, h, d] = man.nominal_whd_mm;
  index.models[sku] = { file: r.name, layout: "handoff", bbox_mm: { w, h, d }, rig: `rigs/${sku}.json` };
  const cfg = path.join(dir, "metadata/model-configuration.json");
  handoff.models[sku] = {
    package_id: PACKAGE, family_id: `${sku}-interactive`, handoff_sku: full,
    color: (fs.existsSync(cfg) && readJson(cfg).color) || handoff.models[sku]?.color || null,
    datum: "floor_center", y0_mm: 0, revision: `${PACKAGE} (${man.revision})`,
  };
  const shot = path.join(dir, "qa/closed-threequarter.png");
  if (fs.existsSync(shot)) await sharp(shot).trim().resize(360, 360, { fit: "contain", background: "#ffffff" }).flatten({ background: "#ffffff" }).webp({ quality: 82 }).toFile(path.join(IMG, `${sku}.webp`));
  console.log(sku, `${r.was} KB → ${r.kb} KB`, fs.existsSync(shot) ? "" : "(사진 없음)");
}
fs.writeFileSync(indexPath, JSON.stringify(index, null, 1) + "\n");
fs.writeFileSync(handoffPath, JSON.stringify(handoff, null, 1) + "\n");
const used = new Set(Object.values(index.models).map((e) => e.file));
for (const c of Object.values(readJson(path.join(OUT, "companions.json")).models)) used.add(c.file);
for (const f of fs.readdirSync(OUT)) if (f.endsWith(".glb") && !used.has(f)) { fs.unlinkSync(path.join(OUT, f)); console.log("지움", f); }
