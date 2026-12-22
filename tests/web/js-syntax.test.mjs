// 웹 JS가 모두 문법상 읽히는지 본다. 한 파일만 깨져도 편집기가 통째로 안 열린다 (12-22: 주석이 코드 줄을 삼켜 운영 편집기가 빈 화면)
import test from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { spawnSync } from "node:child_process";

const ROOT = new URL("../../apps/web/", import.meta.url);
const files = (dir) => readdirSync(new URL(dir, ROOT), { withFileTypes: true }).flatMap((d) =>
  d.isDirectory() ? (d.name === "vendor" ? [] : files(join(dir, d.name) + "/")) : d.name.endsWith(".js") ? [join(dir, d.name)] : []);

test("apps/web의 JS 파일이 모두 문법 오류 없이 읽힌다", () => {
  const bad = [];
  for (const f of files("./")) {
    const r = spawnSync(process.execPath, ["--input-type=module", "--check"], { input: readFileSync(new URL(f, ROOT), "utf8"), encoding: "utf8" });
    if (r.status !== 0) bad.push(`${f}: ${(r.stderr.match(/SyntaxError[^\n]*/) || [r.stderr])[0]}`);
  }
  assert.deepEqual(bad, []);
});
