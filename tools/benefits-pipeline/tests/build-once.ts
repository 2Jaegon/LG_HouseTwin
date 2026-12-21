// 워크플로우 JSON 을 테스트 시작 전에 한 번만 만든다.
// (테스트 파일마다 build.mjs 를 돌리면 병렬 실행 중 다른 파일이 지우는 중인 JSON 을 읽어 가끔 실패했다 — 11/26)
import { execFileSync } from "node:child_process";
import { join } from "node:path";

export default function setup() {
  execFileSync(process.execPath, [join(process.cwd(), "n8n", "build.mjs")]);
}
