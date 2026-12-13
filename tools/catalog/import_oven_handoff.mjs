// 2026-12-03 전달받은 광파오븐 묶음(LG-ovens-20-web-20261203-r2)을 우리 사이트 모델로 옮긴다.
//   node tools/catalog/import_oven_handoff.mjs <압축 푼 폴더> [--deps <node_modules가 있는 폴더>]
// 필요한 패키지: @gltf-transform/core, @gltf-transform/extensions, @gltf-transform/functions, meshoptimizer, sharp
// 하는 일
//   - 판매 중인 14개(카탈로그에 있거나 tools/catalog/add_oven_handoff.py가 넣는 것)만 옮긴다.
//     빌트인 6개(MZO38EBT·MZL94HBT 비매품, MZ941CLCAT·MZ385EBTA·MZ385EBT1 B2B, MZ3217BGS SKS 전용)는 LGE.COM에서 팔지 않아 뺀다
//   - 모델(web/<모델>.glb)의 노드·위치 값은 그대로 두고 클립만 뺀 뒤 meshopt로 눌러 담는다 (OvenDoorHinge·OvenTray는 apps/web/js/rigs/oven.js가 움직인다)
//   - integration/ovens/index-delta.json의 oven_motion(문 90°)으로 rigs/<모델>.json을 만든다. 전달본이 사진 기반 미리보기라 밝힌 값이라 설치 판정에 쓰지 않는다
//   - 전달본의 설치 판정·현장 입력 화면(oven-controls.js, installation.py, patches)은 옮기지 않는다
//   - 썸네일: 검수 사진 qa/oblique.png를 360px webp로
//   - index.json·handoff.json을 고치고, 안 쓰게 된 옛 GLB를 지운다
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const args = process.argv.slice(2);
const [src] = args;
const depsAt = args.includes("--deps") ? args[args.indexOf("--deps") + 1] : process.cwd();
const deltaPath = src && path.join(src, "integration/ovens/index-delta.json");
if (!src || !fs.existsSync(deltaPath)) { console.error("오븐 압축 푼 폴더(integration/ovens가 있는 곳)를 알려 주세요"); process.exit(1); }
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
const PACKAGE = "LG-ovens-20-web-20261203-r2";
const NOT_ON_SALE = new Set(["MZO38EBT", "MZ941CLCAT", "MZ385EBTA", "MZ385EBT1", "MZL94HBT", "MZ3217BGS"]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder });
const readJson = (p) => JSON.parse(fs.readFileSync(p, "utf-8"));
const hash6 = (buf) => crypto.createHash("sha256").update(buf).digest("hex").slice(0, 6);

async function pack(file, stem) {
  const doc = await io.read(file);
  for (const a of doc.getRoot().listAnimations()) a.dispose();
  // 화면이 덧칠하는 재질 이름(고른 색 "finish", 창 유리 "glass")과 겹치면 이름만 바꾼다. 전달본 색·유리 그대로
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
for (const [sku, d] of Object.entries(readJson(deltaPath).models)) {
  if (NOT_ON_SALE.has(sku)) { console.log(sku, "LGE.COM에서 팔지 않아 뺌"); continue; }
  const dir = path.join(src, "models/lg/ovens", sku);
  const contract = readJson(path.join(dir, "metadata/contract.json"));
  if (contract.sku !== sku) throw new Error(`${sku}: contract.json SKU가 다르다`);
  const m = d.oven_motion;
  const spec = {
    sku, package_id: PACKAGE, hinges: { OvenDoorHinge: { min_deg: 0, max_deg: m.max_deg } },
    tray: { node: "OvenTray", travel_m: 0.2, min_door_deg: 85 },
    evidence: "전달본 oven_motion·oven-controls.js: 사진 기반 미리보기. 공식 축·최대각·이동량은 null. 설치 판정에 쓰지 않는다",
  };
  fs.writeFileSync(path.join(OUT, "rigs", `${sku}.json`), JSON.stringify(spec, null, 1) + "\n");
  const r = await pack(path.join(dir, "web", `${sku}.glb`), sku);
  const { w, h, d: dd } = d.official_dimensions_mm;
  index.models[sku] = { file: r.name, layout: "handoff", bbox_mm: { w, h, d: dd }, rig: `rigs/${sku}.json` };
  handoff.models[sku] = {
    package_id: PACKAGE, family_id: `${sku}`, handoff_sku: contract.full_model_code?.value ?? sku,
    color: contract.finish?.name ?? handoff.models[sku]?.color ?? null, datum: "floor_center", y0_mm: 0, revision: `${PACKAGE} ${contract.geometry_group ?? ""}`.trim(),
  };
  const shot = path.join(dir, "qa/oblique.png");
  if (fs.existsSync(shot)) await sharp(shot).trim().resize(360, 360, { fit: "contain", background: "#ffffff" }).flatten({ background: "#ffffff" }).webp({ quality: 82 }).toFile(path.join(IMG, `${sku}.webp`));
  console.log(sku, `${r.was} KB → ${r.kb} KB`, fs.existsSync(shot) ? "" : "(사진 없음)");
}
fs.writeFileSync(indexPath, JSON.stringify(index, null, 1) + "\n");
fs.writeFileSync(handoffPath, JSON.stringify(handoff, null, 1) + "\n");
const used = new Set(Object.values(index.models).map((e) => e.file));
for (const c of Object.values(readJson(path.join(OUT, "companions.json")).models)) used.add(c.file);
for (const f of fs.readdirSync(OUT)) if (f.endsWith(".glb") && !used.has(f)) { fs.unlinkSync(path.join(OUT, f)); console.log("지움", f); }
