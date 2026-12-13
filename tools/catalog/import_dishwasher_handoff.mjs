// 2026-12-03 전달받은 식기세척기 21개(LG-dishwashers-21-web-20261203)를 우리 사이트 모델로 옮긴다.
//   node tools/catalog/import_dishwasher_handoff.mjs <압축 푼 폴더> [--deps <node_modules가 있는 폴더>]
// 필요한 패키지: @gltf-transform/core, @gltf-transform/extensions, @gltf-transform/functions, meshoptimizer, sharp
// 하는 일
//   - 문·래크가 움직이는 모델(web/<SKU>-interactive.glb)의 노드·위치 값은 그대로 두고 클립만 뺀 뒤 meshopt로 눌러 담는다
//     (DoorHinge·Rack_lower·Rack_upper·Rack_cutlery는 apps/web/js/rigs/dishwasher.js가 움직인다)
//   - integration/dishwashers/index-delta.json의 dishwasher_motion(문 90°, 래크 풀림 85°, 래크 이동량)으로 rigs/<SKU>.json을 만든다.
//     이 값은 전달본이 "시각화 추정"이라 밝힌 화면용 값이다. 설치 판정에는 쓰지 않는다
//   - 전달본의 설치 판정·현장 입력 화면(patches, installation.py)은 옮기지 않는다. 판정은 우리 fit-rules 그대로
//   - index.json·handoff.json을 고치고, 안 쓰게 된 옛 GLB를 지운다. lineup은 tools/catalog/add_dishwasher_handoff.py
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const args = process.argv.slice(2);
const [src] = args;
const depsAt = args.includes("--deps") ? args[args.indexOf("--deps") + 1] : process.cwd();
const deltaPath = src && path.join(src, "integration/dishwashers/index-delta.json");
if (!src || !fs.existsSync(deltaPath)) { console.error("식기세척기 압축 푼 폴더(integration/dishwashers가 있는 곳)를 알려 주세요"); process.exit(1); }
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
const PACKAGE = "LG-dishwashers-21-web-20261203";
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder });
const readJson = (p) => JSON.parse(fs.readFileSync(p, "utf-8"));
const hash6 = (buf) => crypto.createHash("sha256").update(buf).digest("hex").slice(0, 6);

async function pack(file, stem) {
  const doc = await io.read(file);
  for (const a of doc.getRoot().listAnimations()) a.dispose();
  // 화면이 고른 색으로 덧칠하는 재질 이름("finish")·창 유리("glass")와 겹치면 이름만 바꾼다. 전달본 색 그대로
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
const delta = readJson(deltaPath).models;
for (const [sku, d] of Object.entries(delta)) {
  const dir = path.join(src, "models/lg/dishwashers", sku);
  const contract = readJson(path.join(dir, "metadata/contract.json"));
  if (contract.sku !== sku) throw new Error(`${sku}: contract.json SKU가 다르다`);
  const m = d.dishwasher_motion;
  const spec = {
    sku: contract.full_model_code, package_id: PACKAGE, geometry_group: d.geometry_group,
    hinges: { DoorHinge: { min_deg: 0, max_deg: m.max_deg } },
    rack_unlock_deg: m.rack_unlock_deg, auto_dry_deg: m.auto_deg ?? null,
    drawers: Object.fromEntries(Object.entries(m.rack_travel_m).map(([k, v]) => [`Rack_${k}`, { axis: "+Z", travel_m: v }])),
    evidence: "전달본 dishwasher_motion: 시각화 추정. 설치 판정에 쓰지 않는다",
  };
  fs.writeFileSync(path.join(OUT, "rigs", `${sku}.json`), JSON.stringify(spec, null, 1) + "\n");
  const r = await pack(path.join(dir, "web", `${sku}-interactive.glb`), `${sku}-interactive`);
  const [w, h, dd] = d.size_m.map((v) => Math.round(v * 1000));
  index.models[sku] = { file: r.name, layout: "handoff", bbox_mm: { w, h, d: dd }, rig: `rigs/${sku}.json` };
  handoff.models[sku] = {
    package_id: PACKAGE, family_id: `${sku}-interactive`, handoff_sku: contract.full_model_code,
    color: contract.finish?.name ?? handoff.models[sku]?.color ?? null, datum: "floor_center", y0_mm: 0, revision: `${PACKAGE} ${d.geometry_group}`,
  };
  console.log(sku, d.geometry_group, `${r.was} KB → ${r.kb} KB`);
}

fs.writeFileSync(indexPath, JSON.stringify(index, null, 1) + "\n");
fs.writeFileSync(handoffPath, JSON.stringify(handoff, null, 1) + "\n");
const used = new Set(Object.values(index.models).map((e) => e.file));
for (const c of Object.values(readJson(path.join(OUT, "companions.json")).models)) used.add(c.file);
for (const f of fs.readdirSync(OUT)) if (f.endsWith(".glb") && !used.has(f)) { fs.unlinkSync(path.join(OUT, f)); console.log("지움", f); }
