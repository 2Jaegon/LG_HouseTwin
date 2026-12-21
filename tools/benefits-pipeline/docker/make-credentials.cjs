// 환경변수로 n8n 자격증명 import 파일을 만든다 (stdout 으로 출력, init.sh 가 임시 파일로 쓰고 바로 지움).
// id 는 build.mjs 가 워크플로우 노드에 넣는 값과 같아야 한다.
const env = process.env;
const creds = [
  {
    id: "lgbPostgres",
    name: "LGB Postgres",
    type: "postgres",
    data: {
      host: env.LGB_PG_HOST || "postgres",
      port: 5432,
      database: env.LGB_PG_DB || "lgb",
      user: env.LGB_PG_USER || "lgb",
      password: env.LGB_PG_PASSWORD || "",
      ssl: "disable",
      allowUnauthorizedCerts: false,
    },
  },
  {
    id: "lgbOpenAI",
    name: "LGB OpenAI",
    type: "openAiApi",
    data: { apiKey: env.OPENAI_API_KEY || "not-set" },
  },
  {
    id: "lgbApiKey",
    name: "LGB API key (X-LGB-Key)",
    type: "httpHeaderAuth",
    data: { name: "X-LGB-Key", value: env.LGB_API_KEY || "set-LGB_API_KEY-in-env" },
  },
];
process.stdout.write(JSON.stringify(creds));
