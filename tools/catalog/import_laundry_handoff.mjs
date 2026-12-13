// 2026-12-03 전달받은 세탁기·건조기 묶음(R2 외관 + R3 변경분)을 우리 사이트 모델로 옮긴다.
//   R2 ZIP을 새 폴더에 풀고, 같은 폴더에 R3 변경분 ZIP을 덮어 푼 뒤
//   node tools/catalog/import_laundry_handoff.mjs <압축 푼 폴더> [--deps <node_modules가 있는 폴더>]
// 필요한 패키지: @gltf-transform/core, @gltf-transform/extensions, @gltf-transform/functions, meshoptimizer, sharp
// 하는 일
//   - 문 열리는 모델(web/<SKU>-interactive.glb)의 노드·위치 값은 그대로 두고 클립(DoorOpen)만 뺀 뒤 meshopt로 눌러 담는다
//     (DoorHinge는 apps/web/js/rigs/laundry.js가 Y축으로 돌린다)
//   - integration/laundry/index-delta.json의 laundry_motion.angle_deg로 rigs/<SKU>.json을 만든다.
//     전달본이 "공식 열린 사진에 맞춘 시각화 추정, 최대각 아님"이라 밝힌 값이다. 설치 판정에는 쓰지 않는다
//   - 썸네일은 검수 사진 qa/closed-threequarter.png(없으면 qa/closed-front.png)를 360px webp로
//   - RG20GN은 LGE.COM이 정보만 보여 줘서(단품 구매 불가) 옮기지 않는다
//   - 전달본의 세트 구매·직렬 키트·설치 판정·현장 입력 화면(patches, installation.py, commerce.json)은 옮기지 않는다 (지예 결정)
//   - index.json·handoff.json을 고치고, 이 4개가 쓰던 옛 GLB 가운데 아무도 안 쓰게 된 것만 지운다. 목록·카탈로그는 tools/catalog/add_laundry_handoff.py
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const SKUS = ["FX25GAR", "FX25EAR", "RD20ENER", "FG24EN"];
const args = process.argv.slice(2);
const [src] = args;
const depsAt = args.includes("--deps") ? args[args.indexOf("--deps") + 1] : process.cwd();
const deltaPath = src && path.join(src, "integration/laundry/index-delta.json");
if (!src || !fs.existsSync(deltaPath)) { console.error("세탁 전달본 압축 푼 폴더(integration/laundry가 있는 곳)를 알려 주세요"); process.exit(1); }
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
const PACKAGE = "HouseTwin-LG-laundry-web-20261203";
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
const before = new Set(SKUS.map((s) => index.models[s]?.file).filter(Boolean)); // 이 4개가 쓰던 옛 모델만 지울 후보
const delta = readJson(deltaPath).models;
for (const sku of SKUS) {
  const d = delta[sku];
  if (!d) throw new Error(`${sku}: index-delta.json에 없다`);
  const dir = path.join(src, "models/lg/laundry", sku);
  const contract = readJson(path.join(dir, "metadata/contract.json"));
  if (contract.sku !== sku) throw new Error(`${sku}: contract.json SKU가 다르다`);
  const m = d.laundry_motion;
  const spec = {
    sku: contract.full_sales_code, package_id: PACKAGE, geometry_group: d.geometry_group,
    hinges: { DoorHinge: { min_deg: 0, max_deg: m.angle_deg } }, axis: "-Y", direction: contract.motion?.direction ?? null,
    evidence: `전달본 laundry_motion: ${m.angle_source}. 설치 판정에 쓰지 않는다`,
  };
  fs.writeFileSync(path.join(OUT, "rigs", `${sku}.json`), JSON.stringify(spec, null, 1) + "\n");
  const r = await pack(path.join(dir, "web", `${sku}-interactive.glb`), `${sku}-interactive`);
  const [w, h, dd] = d.size_m.map((v) => Math.round(v * 1000));
  index.models[sku] = { file: r.name, layout: "handoff", bbox_mm: { w, h, d: dd }, rig: `rigs/${sku}.json` };
  handoff.models[sku] = {
    package_id: PACKAGE, family_id: `${sku}-interactive`, handoff_sku: contract.full_sales_code,
    color: contract.finish?.name ?? handoff.models[sku]?.color ?? null, datum: "floor_center", y0_mm: 0, revision: `${PACKAGE} ${d.geometry_group}`,
  };
  const shot = ["qa/closed-threequarter.png", "qa/closed-front.png"].map((f) => path.join(dir, f)).find((f) => fs.existsSync(f));
  if (shot) await sharp(shot).trim().resize(360, 360, { fit: "contain", background: "#ffffff" }).flatten({ background: "#ffffff" }).webp({ quality: 82 }).toFile(path.join(IMG, `${sku}.webp`));
  console.log(sku, d.geometry_group, `${m.angle_deg}°`, `${r.was} KB → ${r.kb} KB`, shot ? path.basename(shot) : "(사진 없음)");
}

fs.writeFileSync(indexPath, JSON.stringify(index, null, 1) + "\n");
fs.writeFileSync(handoffPath, JSON.stringify(handoff, null, 1) + "\n");
const used = new Set(Object.values(index.models).map((e) => e.file));
for (const c of Object.values(readJson(path.join(OUT, "companions.json")).models)) used.add(c.file);
// 다른 전달본을 들여오는 중이라 아직 index에 없는 GLB는 건드리지 않는다. 이 4개가 쓰던 것 가운데 아무도 안 쓰는 것만
for (const f of before) if (!used.has(f) && fs.existsSync(path.join(OUT, f))) { fs.unlinkSync(path.join(OUT, f)); console.log("지움", f); }
