// LG_benefits 웹훅 응답(schema_version 2)을 Google Sheets / 외부 서비스용 정규화 6개 시트 테이블로 변환한다.
// 순수 로직은 n8n/lib/benefit-lib.cjs 와 공유해 n8n 워크플로우와 CLI 결과가 100% 일치하게 유지한다.
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const L = require("../lib/benefit-lib.cjs");

export const SHEET_ORDER = L.SHEET_ORDER;
export const buildNormalizedTables = L.buildNormalizedTables;
export const sheetsContentHash = L.sheetsContentHash;
