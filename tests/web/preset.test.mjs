// 새 집 화면(#/new)에 미리 올려 두는 도면·스캔 (지예 12-22: 들어가면 바로 3D로 만들기). 실행: node --test tests/web/
import test from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";

const { PRESET_FILES, loadPresets } = await import("../../apps/web/js/preset.js");
const WEB = new URL("../../apps/web/", import.meta.url);

test("미리 올릴 파일은 도면 하나, 스캔 하나이고 웹에 실제로 있다", () => {
  assert.deepEqual(PRESET_FILES.map((p) => p.kind).sort(), ["plan", "scan"]);
  for (const p of PRESET_FILES) assert.ok(existsSync(fileURLToPath(new URL(p.url, WEB))), p.url);
});

test("받은 파일은 칸에 보일 이름과 종류를 단 File이 된다", async () => {
  const seen = [];
  const fetchFn = async (url) => { seen.push(url); return new Response(new Uint8Array([1, 2, 3])); };
  const got = await loadPresets(fetchFn);
  assert.deepEqual(seen.sort(), ["preset/RoomPlan.usdz", "preset/plan.jpg"]);
  const plan = got.find((g) => g.kind === "plan").file, scan = got.find((g) => g.kind === "scan").file;
  assert.equal(plan.name, "집도면.jpg");
  assert.equal(plan.type, "image/jpeg");
  assert.equal(scan.name, "RoomPlan.usdz");
  assert.equal(scan.size, 3);
});

test("못 받은 파일은 빼고 나머지만 돌려준다", async () => {
  const fetchFn = async (url) => (url.endsWith(".usdz") ? new Response("", { status: 404 }) : new Response("x"));
  const got = await loadPresets(fetchFn);
  assert.deepEqual(got.map((g) => g.kind), ["plan"]);
  const none = await loadPresets(async () => { throw new Error("offline"); });
  assert.deepEqual(none, []);
});
