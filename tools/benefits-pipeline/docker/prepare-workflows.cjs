// docker-compose(5679) 스택용: n8n/workflows/*.json 의 자리표시자를 채우고 고정 id 를 붙여 출력 폴더에 쓴다.
// 그리고 활성화할 워크플로우 id 를 공백으로 구분해 stdout 에 출력한다.
//   node prepare-workflows.cjs <입력 폴더> <출력 폴더>
// - 자격증명 id 는 make-credentials.cjs 와 같은 값(lgbPostgres, lgbOpenAI)
// - 설정 노드의 검토 링크 주소를 LGB_REVIEW_BASE_URL 로 바꾼다
// - 수집 워크플로우는 LGB_ACTIVATE_SCHEDULES=true 이고 OPENAI_API_KEY 가 있을 때만 활성화
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const [src, dst] = process.argv.slice(2);
const env = process.env;
const idOf = (file) => "lgb" + crypto.createHash("sha1").update(file).digest("hex").slice(0, 13);
const errId = idOf("lgb-error.json");
const reviewBase = env.LGB_REVIEW_BASE_URL || "http://localhost:5679";
fs.mkdirSync(dst, { recursive: true });
const activate = [];
for (const f of fs.readdirSync(src).filter((x) => x.endsWith(".json")).sort()) {
  let s = fs.readFileSync(path.join(src, f), "utf8")
    .replaceAll("__PG__", "lgbPostgres").replaceAll("__OPENAI__", "lgbOpenAI").replaceAll("__OPENAI_NAME__", "LGB OpenAI").replaceAll("__APIKEY__", "lgbApiKey")
    .replaceAll("http://localhost:5678", reviewBase);
  const wf = JSON.parse(s);
  wf.id = idOf(f);
  wf.active = false;
  if (wf.id !== errId) wf.settings.errorWorkflow = errId;
  fs.writeFileSync(path.join(dst, f), JSON.stringify(wf));
  const scheduled = wf.nodes.some((n) => n.type === "n8n-nodes-base.scheduleTrigger");
  if (scheduled && ((env.LGB_ACTIVATE_SCHEDULES || "true") !== "true" || !env.OPENAI_API_KEY)) continue;
  if (wf.id !== errId) activate.push(wf.id);
}
process.stdout.write(activate.join(" "));
