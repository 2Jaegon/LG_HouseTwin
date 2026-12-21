/**
 * LG_benefit Google Sheets 자동 동기화용 Google Apps Script 웹 앱
 *
 * [설치 방법 — 1회만 진행]
 * 1. LG_benefit 스프레드시트 상단 메뉴: 확장 프로그램 -> Apps Script
 * 2. 기본 Code.gs 내용을 모두 지우고 이 파일 전체를 붙여넣은 뒤 저장(Ctrl+S)
 * 3. 왼쪽 톱니바퀴(프로젝트 설정) -> 스크립트 속성 -> [스크립트 속성 추가]
 *    - 속성: LGB_SYNC_TOKEN
 *    - 값  : 임의의 긴 비밀 문자열 (예: lgb_sync_... — .env 의 SHEETS_WEBHOOK_TOKEN 과 동일하게 입력)
 *    (또는 아래 setSyncToken('원하는토큰') 을 임시로 수정·실행해 등록할 수도 있습니다.)
 * 4. 우측 상단 [배포] -> [새 배포] -> 유형: [웹 앱]
 *    - 다음 사용자 권한으로 실행: 나
 *    - 액세스 권한이 있는 사용자: 모든 사용자
 *    -> [배포] 후 권한 승인 -> 생성된 웹 앱 URL (https://script.google.com/macros/s/.../exec) 복사
 * 5. LG_benefits/.env 에 아래 두 줄 추가 후 `npm run deploy` 실행:
 *    SHEETS_WEBHOOK_URL=https://script.google.com/macros/s/.../exec
 *    SHEETS_WEBHOOK_TOKEN=<3번에서 설정한 LGB_SYNC_TOKEN>
 */

function getToken_() {
  return String(PropertiesService.getScriptProperties().getProperty("LGB_SYNC_TOKEN") || "").trim();
}

function jsonOut_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

/**
 * 선택: UI 대신 코드로 토큰을 등록하고 싶을 때 아래 예시처럼 실행
 * function setupTokenOnce() { setSyncToken("여기에_긴_비밀토큰"); }
 */
function setSyncToken(token) {
  var t = String(token || "").trim();
  if (!t) throw new Error("빈 토큰은 저장할 수 없습니다.");
  PropertiesService.getScriptProperties().setProperty("LGB_SYNC_TOKEN", t);
}

function doGet() {
  return jsonOut_({
    ok: true,
    service: "lgb-sheets-sync",
    token_configured: Boolean(getToken_()),
  });
}

function doPost(e) {
  var expectedToken = getToken_();
  if (!expectedToken) {
    return jsonOut_({ ok: false, error: "LGB_SYNC_TOKEN 스크립트 속성이 설정되지 않았습니다." });
  }

  var body;
  try {
    var raw = e && e.postData && e.postData.contents ? String(e.postData.contents) : "";
    body = raw ? JSON.parse(raw) : {};
  } catch (err) {
    return jsonOut_({ ok: false, error: "JSON 파싱 실패: " + String(err) });
  }

  if (!body || String(body.token || "") !== expectedToken) {
    return jsonOut_({ ok: false, error: "인증 토큰 불일치(401)" });
  }

  var sheetsPayload = body.sheets;
  if (!sheetsPayload || typeof sheetsPayload !== "object") {
    return jsonOut_({ ok: false, error: "sheets 데이터가 비어 있습니다." });
  }

  var sheetOrder = Array.isArray(body.sheet_order) && body.sheet_order.length
    ? body.sheet_order
    : Object.keys(sheetsPayload);

  var lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    var ss = SpreadsheetApp.getActiveSpreadsheet();
    var counts = {};

    for (var i = 0; i < sheetOrder.length; i++) {
      var tabName = String(sheetOrder[i] || "").trim();
      if (!tabName || !Array.isArray(sheetsPayload[tabName])) continue;

      var sheet = ensureSheet_(ss, tabName);
      var rows = sheetsPayload[tabName];
      writeNormalizedTab_(sheet, rows);
      counts[tabName] = Math.max(0, rows.length - 1);
    }

    // 탭 순서 정렬
    for (var j = 0; j < sheetOrder.length; j++) {
      var target = ss.getSheetByName(String(sheetOrder[j] || "").trim());
      if (target) {
        ss.setActiveSheet(target);
        ss.moveActiveSheet(j + 1);
      }
    }

    SpreadsheetApp.flush();
    return jsonOut_({
      ok: true,
      hash: String(body.hash || ""),
      synced_at: new Date().toISOString(),
      counts: counts,
    });
  } catch (err) {
    return jsonOut_({ ok: false, error: String(err && err.message ? err.message : err) });
  } finally {
    lock.releaseLock();
  }
}

function ensureSheet_(ss, tabName) {
  var sheet = ss.getSheetByName(tabName);
  if (sheet) return sheet;

  if (tabName === "요약_현황") {
    var def = ss.getSheetByName("시트1") || ss.getSheetByName("Sheet1");
    if (def) {
      def.setName(tabName);
      return def;
    }
  }
  return ss.insertSheet(tabName);
}

function writeNormalizedTab_(sheet, rawRows) {
  var rows = Array.isArray(rawRows) ? rawRows : [];
  if (!rows.length) return;

  var numRows = rows.length;
  var maxCols = 1;
  for (var r = 0; r < numRows; r++) {
    if (Array.isArray(rows[r]) && rows[r].length > maxCols) {
      maxCols = rows[r].length;
    }
  }

  var normalized = new Array(numRows);
  for (var r2 = 0; r2 < numRows; r2++) {
    var src = Array.isArray(rows[r2]) ? rows[r2] : [];
    var out = new Array(maxCols);
    for (var c = 0; c < maxCols; c++) {
      var v = c < src.length ? src[c] : "";
      out[c] = v === null || v === undefined ? "" : v;
    }
    normalized[r2] = out;
  }

  var curMaxRows = sheet.getMaxRows();
  if (curMaxRows < numRows) {
    sheet.insertRowsAfter(curMaxRows, numRows - curMaxRows);
  }
  var curMaxCols = sheet.getMaxColumns();
  if (curMaxCols < maxCols) {
    sheet.insertColumnsAfter(curMaxCols, maxCols - curMaxCols);
  }

  var CHUNK = 2500;
  for (var start = 0; start < numRows; start += CHUNK) {
    var end = Math.min(start + CHUNK, numRows);
    var slice = normalized.slice(start, end);
    sheet.getRange(start + 1, 1, slice.length, maxCols).setValues(slice);
  }

  // 기존에 더 길게 남아 있던 꼬리 행/열 비우기 (데이터 손상 없이 내용만 정리)
  var afterMaxRows = sheet.getMaxRows();
  if (afterMaxRows > numRows) {
    sheet.getRange(numRows + 1, 1, afterMaxRows - numRows, sheet.getMaxColumns()).clearContent();
  }
  var afterMaxCols = sheet.getMaxColumns();
  if (afterMaxCols > maxCols) {
    sheet.getRange(1, maxCols + 1, numRows, afterMaxCols - maxCols).clearContent();
  }

  // 1행 헤더 고정 및 스타일 적용
  sheet.setFrozenRows(1);
  sheet
    .getRange(1, 1, 1, maxCols)
    .setBackground("#1F3864")
    .setFontColor("#FFFFFF")
    .setFontWeight("bold");
}
