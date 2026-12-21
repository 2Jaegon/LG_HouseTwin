// LG_benefits 웹훅 응답을 정규화 테이블 6개로 변환해 Google Sheets(LG_benefit)와 로컬 파일(CSV/JSON)로 동기화한다.
//   node n8n/tools/export-sheets.mjs
//   node n8n/tools/export-sheets.mjs --dry-run
//   node n8n/tools/export-sheets.mjs --out-dir ./data/export
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { buildNormalizedTables, SHEET_ORDER } from "./sheets-schema.mjs";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const DEFAULT_SHEET_ID = "1SN7HlkQ7YSH03bCvZpUer67uXYngA7otWIDrjABBJgo";
const WRITE_CHUNK_ROWS = 1500;

function parseArgs(argv) {
  const opts = {
    sheetId: process.env.LGB_SPREADSHEET_ID || DEFAULT_SHEET_ID,
    outDir: null,
    dryRun: false,
    apiUrl: null,
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--sheet-id" && argv[i + 1]) opts.sheetId = argv[++i];
    else if (a === "--out-dir" && argv[i + 1]) opts.outDir = argv[++i];
    else if (a === "--api-url" && argv[i + 1]) opts.apiUrl = argv[++i];
    else if (a === "--dry-run") opts.dryRun = true;
  }
  return opts;
}

function loadEnv() {
  const envPath = path.join(ROOT, ".env");
  if (!fs.existsSync(envPath)) return {};
  const map = {};
  for (const line of fs.readFileSync(envPath, "utf8").split(/\r?\n/)) {
    const s = line.trim();
    if (!s || s.startsWith("#") || s.startsWith("export ") || !s.includes("=")) continue;
    const idx = s.indexOf("=");
    map[s.slice(0, idx).trim()] = s.slice(idx + 1).trim().replace(/^["']|["']$/g, "");
  }
  return map;
}

async function fetchSnapshot(opts, env) {
  const apiKey = process.env.LGB_API_KEY || env.LGB_API_KEY || "";
  if (!apiKey) throw new Error("LGB_API_KEY가 .env 또는 환경변수에 없습니다.");
  const baseUrl = (opts.apiUrl || process.env.LGB_API_BASE_URL || env.N8N_PUBLIC_URL || "http://127.0.0.1:5678").replace(/\/$/, "");
  const candidates = [
    `${baseUrl}/webhook/lgb-benefits?include=products,models`,
    ...(baseUrl.includes("127.0.0.1") ? [`http://localhost:5678/webhook/lgb-benefits?include=products,models`] : []),
  ];
  let lastErr = null;
  for (const url of candidates) {
    try {
      const res = await fetch(url, { headers: { "X-LGB-Key": apiKey, Accept: "application/json" } });
      if (!res.ok) throw new Error(`HTTP ${res.status} (${url})`);
      const data = await res.json();
      if (!data || !Array.isArray(data.benefits)) throw new Error("유효하지 않은 스냅샷 응답");
      return { data, url };
    } catch (e) {
      lastErr = e;
    }
  }
  throw lastErr || new Error("LG_benefits API 조회 실패");
}

function runGsheets(args) {
  return execFileSync("gsheets", args, {
    encoding: "utf8",
    shell: process.platform === "win32",
    maxBuffer: 64 * 1024 * 1024,
  });
}

function csvCell(v) {
  const s = v === null || v === undefined ? "" : String(v);
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

function writeLocalExports(outDir, tables, snapshot) {
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(
    path.join(outDir, "normalized.json"),
    JSON.stringify({ generated_at: snapshot.generated_at, sheets: tables }, null, 2),
    "utf8",
  );
  for (const [name, rows] of Object.entries(tables)) {
    const csv = "\uFEFF" + rows.map((r) => r.map(csvCell).join(",")).join("\r\n");
    fs.writeFileSync(path.join(outDir, `${name}.csv`), csv, "utf8");
  }
}

function readExistingRowCount(sheetId, tabName) {
  try {
    const raw = runGsheets(["readonly", "read", sheetId, `${tabName}!A1:A`, "--json"]);
    const parsed = JSON.parse(raw || "[]");
    if (Array.isArray(parsed)) return parsed.length;
    if (parsed && Array.isArray(parsed.values)) return parsed.values.length;
    return 0;
  } catch {
    return 0;
  }
}

function syncToGoogleSheets(sheetId, tables) {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "lgb-sheets-"));
  try {
    let sheets = JSON.parse(runGsheets(["readonly", "list-sheets", sheetId, "--json"]) || "[]");
    const byTitle = () => new Map(sheets.map((s) => [s.title, s]));

    // 첫 기본 시트('시트1')가 있으면 '요약_현황'으로 이름 변경
    let map = byTitle();
    const defaultSheet = map.get("시트1") || map.get("Sheet1");
    if (defaultSheet && !map.has("요약_현황")) {
      runGsheets(["mutate", "rename-sheet", sheetId, "--sheet-id", String(defaultSheet.id), "--title", "요약_현황"]);
      sheets = JSON.parse(runGsheets(["readonly", "list-sheets", sheetId, "--json"]) || "[]");
      map = byTitle();
    }

    for (const name of SHEET_ORDER) {
      if (!map.has(name)) {
        runGsheets(["mutate", "add-sheet", sheetId, "--title", name]);
      }
    }
    sheets = JSON.parse(runGsheets(["readonly", "list-sheets", sheetId, "--json"]) || "[]");
    map = byTitle();

    // 시트 그리드 크기 확장 (1000행 초과 시트 대비)
    const resizeRequests = [];
    for (const name of SHEET_ORDER) {
      const s = map.get(name);
      const rows = tables[name] || [[]];
      const needRows = Math.max(1000, rows.length + 20);
      const needCols = Math.max(26, (rows[0] ? rows[0].length : 1) + 2);
      if (s && needRows > 1000) {
        resizeRequests.push({
          updateSheetProperties: {
            properties: { sheetId: s.id, gridProperties: { rowCount: needRows, columnCount: needCols } },
            fields: "gridProperties.rowCount,gridProperties.columnCount",
          },
        });
      }
    }
    if (resizeRequests.length) {
      const resizeFile = path.join(tmpDir, "resize.json");
      fs.writeFileSync(resizeFile, JSON.stringify({ requests: resizeRequests }), "utf8");
      runGsheets(["mutate", "raw-batch", sheetId, "-f", resizeFile]);
    }

    // 데이터 기록 (이전 동기화 잔여 행이 있으면 빈 문자열로 덮어써 정리)
    const batchOps = [];
    for (const name of SHEET_ORDER) {
      const rows = tables[name] || [[]];
      const colCount = (rows[0] && rows[0].length) || 1;
      const existingCount = readExistingRowCount(sheetId, name);
      const paddedRows = [...rows];
      if (existingCount > rows.length) {
        const blank = Array(colCount).fill("");
        for (let r = rows.length; r < existingCount; r++) paddedRows.push(blank);
      }
      for (let start = 0; start < paddedRows.length; start += WRITE_CHUNK_ROWS) {
        const chunk = paddedRows.slice(start, start + WRITE_CHUNK_ROWS);
        batchOps.push({ op: "write", range: `${name}!A${start + 1}`, data: chunk });
      }
    }
    const batchFile = path.join(tmpDir, "batch.json");
    fs.writeFileSync(batchFile, JSON.stringify(batchOps), "utf8");
    runGsheets(["mutate", "batch", sheetId, "-f", batchFile]);

    // 헤더 서식 + 첫 행 고정 + 열 너비 자동 맞춤
    const styleRequests = [];
    for (const name of SHEET_ORDER) {
      const s = map.get(name);
      const colCount = ((tables[name] && tables[name][0] && tables[name][0].length) || 1);
      if (!s) continue;
      styleRequests.push(
        {
          updateSheetProperties: {
            properties: { sheetId: s.id, gridProperties: { frozenRowCount: 1 } },
            fields: "gridProperties.frozenRowCount",
          },
        },
        {
          repeatCell: {
            range: { sheetId: s.id, startRowIndex: 0, endRowIndex: 1, startColumnIndex: 0, endColumnIndex: colCount },
            cell: {
              userEnteredFormat: {
                backgroundColor: { red: 0.118, green: 0.161, blue: 0.231 },
                horizontalAlignment: "CENTER",
                verticalAlignment: "MIDDLE",
                textFormat: { bold: true, foregroundColor: { red: 1, green: 1, blue: 1 } },
              },
            },
            fields: "userEnteredFormat(backgroundColor,horizontalAlignment,verticalAlignment,textFormat)",
          },
        },
        {
          autoResizeDimensions: {
            dimensions: { sheetId: s.id, dimension: "COLUMNS", startIndex: 0, endIndex: colCount },
          },
        },
      );
    }
    if (styleRequests.length) {
      const styleFile = path.join(tmpDir, "style.json");
      fs.writeFileSync(styleFile, JSON.stringify({ requests: styleRequests }), "utf8");
      runGsheets(["mutate", "raw-batch", sheetId, "-f", styleFile]);
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const env = loadEnv();
  const { data: snapshot, url } = await fetchSnapshot(opts, env);
  const tables = buildNormalizedTables(snapshot, { apiEndpoint: "GET http://127.0.0.1:5678/webhook/lgb-benefits?include=products,models (Header: X-LGB-Key)" });

  console.log("원천 API:", url);
  for (const name of SHEET_ORDER) {
    console.log(`  - ${name}: ${tables[name].length - 1}행 (${tables[name][0].length}열)`);
  }

  if (opts.outDir) {
    const absOut = path.resolve(ROOT, opts.outDir);
    writeLocalExports(absOut, tables, snapshot);
    console.log("로컬 파일 저장 완료:", absOut);
  }

  if (opts.dryRun) {
    console.log("--dry-run 모드: Google Sheets 쓰기를 건너뜁니다.");
    return;
  }

  syncToGoogleSheets(opts.sheetId, tables);
  console.log(`Google Sheets 동기화 완료: https://docs.google.com/spreadsheets/d/${opts.sheetId}/edit`);
}

main().catch((err) => {
  console.error("오류:", err && err.message ? err.message : err);
  process.exit(1);
});
