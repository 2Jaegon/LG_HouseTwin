// 공통: API 호출, 라벨, 알림
import { NO_SERVER } from "./loadfail.js";
export const $app = document.getElementById("app");
export const cleanup = [];
// 화면에는 놓을 수 없는 것만 알린다: 조건부(옆·뒤 여유 모름 등)는 적합으로 보인다 (판정 자체는 서버 값 그대로)
export const SOFT_FIT_NOTES = new Set(["clearance_unknown", "scan_based"]);
export const shownVerdict = (v, reasons = null) => {
  if (v !== "conditional") return v;
  if (!Array.isArray(reasons)) return "fit";
  return reasons.some((r) => r && r.verdict === "conditional" && !SOFT_FIT_NOTES.has(r.code)) ? "conditional" : "fit";
};
// 들어가긴 하는데 LG 자료에 옆·위·뒤 여유가 없어 제품 크기만으로 본 것: 초록 '가능' 대신 '확인 필요'로 말한다
export const CLEARANCE_OPEN = { head: "몸체는 들어가요", why: "설치 여유는 확인 필요" };
export const clearanceOpen = (reasons) => (Array.isArray(reasons) ? reasons.find((r) => r?.code === "clearance_unknown") || null : null);
export const LABEL = { fit: "적합", conditional: "현장 점검", no_fit: "부적합", unknown: "판정 불가" };
export { PURPOSE } from "./areas.js"; // 영역 용도 표는 한 곳에만
export const CATEGORY = {
  refrigerator: "냉장고", freezer: "냉동고", kimchi_refrigerator: "김치냉장고", wine_cellar: "와인셀러", dishwasher: "식기세척기",
  oven: "광파오븐", microwave: "전자레인지", cooktop: "인덕션", water_purifier: "정수기",
  washer: "세탁기", dryer: "건조기", wash_tower: "워시타워", washer_dryer: "워시콤보", styler: "스타일러", shoe_care: "슈케어",
  tv: "TV", portable_tv: "스탠바이미", air_conditioner: "에어컨", air_purifier: "공기청정기", humidifier: "가습기",
  dehumidifier: "제습기", vacuum: "청소기", massage_chair: "안마의자", plant_grower: "식물재배기",
};
// 제품 서랍 위 큰 분류 (LGE.COM 메뉴 묶음과 같은 순서)
// 가전을 고를 때 먼저 묻는 공간 용도 (카탈로그 zone_fit 값)
export const USE = { kitchen: "주방", living: "거실", bedroom: "침실", utility: "세탁실·다용도실", entrance: "현관" };
export const CATEGORY_GROUP = [
  ["kitchen", "주방", ["refrigerator", "freezer", "kimchi_refrigerator", "wine_cellar", "dishwasher", "oven", "microwave", "cooktop", "water_purifier"]],
  ["laundry", "세탁·의류", ["washer", "dryer", "wash_tower", "washer_dryer", "styler", "shoe_care"]],
  ["living", "TV·거실", ["tv", "portable_tv", "air_conditioner", "massage_chair", "plant_grower"]],
  ["air", "공기·청소", ["air_purifier", "humidifier", "dehumidifier", "vacuum"]],
];
export const DIM = { width: "폭", height: "높이", depth: "깊이", front: "앞 공간 (문 열림)" };
export const OBJ = { chair: "의자", table: "테이블", storage: "수납장", sofa: "소파", bed: "침대", refrigerator: "냉장고", stove: "레인지",
  sink: "싱크", washer_dryer: "세탁기", oven: "오븐", dishwasher: "식기세척기", television: "TV", toilet: "변기", bathtub: "욕조", fireplace: "벽난로", stairs: "계단",
  tvstand: "거실장", plant: "화분", lamp: "조명" };
export const VCOLOR = { fit: "var(--fit)", conditional: "var(--cond)", no_fit: "var(--nofit)", unknown: "var(--unk)" };
export const NOTE = { clearance_unknown: "이격 정보 없음", scan_based: "스캔값 사용(실측 필요)", no_wall_in_zone: "영역에 벽 없음", front_space_assumed: "문 열림 공간 정보 없음(기본값으로 가정)", lid_path_unknown: "뚜껑 개방 높이·인출 경로 확인 필요" };

// ---------- 공통 ----------
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const safeHex = (v, fallback = "#fff") => {
  const s = String(v ?? "").trim();
  return /^#[0-9a-fA-F]{3,8}$/.test(s) ? s : fallback;
};
export const safeHref = (url) => {
  if (typeof url !== "string") return "";
  const s = url.trim();
  if (!/^https?:\/\//i.test(s)) return "";
  try {
    const u = new URL(s);
    return u.protocol === "http:" || u.protocol === "https:" ? u.href : "";
  } catch {
    return "";
  }
};
export const mm = (v) => (v == null ? "–" : `${Math.round(v).toLocaleString()}`);
// API 서버 주소. config.js에서 정한다 (비우면 웹과 같은 서버)
export const API_BASE = String(window.LGB_API || "").replace(/\/+$/, "");
export const apiUrl = (path) => (path.startsWith("/api/") ? API_BASE + path : path);
// ---------- 로그인 상태 ----------
// 웹과 API가 다른 사이트라 쿠키 대신 토큰을 Authorization 헤더로 보낸다. 서버에는 토큰 해시만 남는다.
const AUTH_KEY = "lgb.auth";
const authListeners = new Set();
let authState = (() => { try { const a = JSON.parse(localStorage.getItem(AUTH_KEY) || "null"); return a?.token ? a : null; } catch { return null; } })();
export const currentUser = () => authState?.user || null;
export const authToken = () => authState?.token || null;
export function setAuth(token, user) {
  // 로그아웃하면 이 브라우저에 남은 '최근에 만든 집'·마지막 집 기억도 지운다 (같은 PC를 여럿이 쓴다)
  if (!token && authState) { try { localHomes().forEach((h) => localStorage.removeItem(THUMB_KEY(h.pid))); } catch { /* 괜찮다 */ } writeStore(HOMES_KEY, null); writeStore(HOME_KEY, null); }
  authState = token ? { token, user } : null;
  try { authState ? localStorage.setItem(AUTH_KEY, JSON.stringify(authState)) : localStorage.removeItem(AUTH_KEY); } catch { /* 저장 못 해도 이번 창에선 로그인 유지 */ }
  [...authListeners].forEach((f) => f(currentUser())); // 사본으로: 듣는 쪽이 새로 그리며 다시 등록해도 끝없이 돌지 않게
}
export const onAuth = (f) => { authListeners.add(f); return () => authListeners.delete(f); };

export async function api(path, opt = {}) {
  const headers = { ...(opt.body && !(opt.body instanceof FormData) ? { "content-type": "application/json" } : {}), ...(opt.headers || {}) };
  const tok = authToken();
  if (tok && path.startsWith("/api/")) headers.authorization = `Bearer ${tok}`;
  // 집을 바꾸는 요청은 그 집 링크를 가진 사람만 (서버 api/gate.py): 아는 링크 토큰을 같이 보낸다
  const share = path.match(/^\/api\/projects\/([^/?]+)\//);
  if (share && !headers["x-share-token"]) { const t = shareTokenFor(share[1]); if (t) headers["x-share-token"] = t; }
  // 서버에 닿지 못하면(꺼짐·다시 켜는 중·응답에 허용 헤더 없음) 브라우저는 "Failed to fetch"만 준다: 우리말 안내로 바꾼다
  const r = await fetch(apiUrl(path), { ...opt, headers }).catch((e) => { throw e?.name === "AbortError" ? e : new Error(NO_SERVER); });
  // 토큰이 만료됐거나 계정이 정지되면 로그아웃 상태로 돌린다
  if (r.status === 401 && tok && authToken() === tok) setAuth(null);
  if (r.status === 204) return null;
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    // 까닭 없는 서버 오류(프록시의 502 등)는 HTTP/2에서 statusText도 비어 있다: 빈 알림 대신 안내와 코드
    // 형식 검사 오류(422)는 목록이라 사람이 못 읽고, 넣은 값(비밀번호 포함)까지 들어 있다: 그대로 보이지 않는다
    const why = typeof data.detail === "string" ? data.detail : r.status === 422 && data.detail && "입력한 값을 다시 확인해 주세요";
    const err = new Error(why || (r.status >= 500 ? `${NO_SERVER} (오류 ${r.status})` : r.statusText));
    err.status = r.status;
    throw err;
  }
  return data;
}
export const post = (p, b) => api(p, { method: "POST", body: JSON.stringify(b) });
export const put = (p, b) => api(p, { method: "PUT", body: JSON.stringify(b) });
let toastT;
export function toast(msg, err = false, act = null) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.className = "on" + (err ? " err" : "") + (act ? " act" : "");
  if (act) { // 지운 뒤에는 그 자리에서 바로 되돌릴 수 있게 (안내 글만 보고 도구줄을 찾지 않게)
    const b = document.createElement("button");
    b.type = "button"; b.textContent = act.label;
    b.onclick = () => { t.className = ""; act.run(); };
    t.append(" ", b);
  }
  clearTimeout(toastT);
  toastT = setTimeout(() => (t.className = ""), act ? 6000 : 2800);
}
// 서버를 기다리는 동안: 방금 누른 버튼은 '처리 중'(aria-busy)이고 또 눌러도 한 번 더 보내지 않는다, 화면 전체는 기다림 커서
// (지예: 배치하기·수정하기가 잘 안 먹는다. 몇 초 동안 아무 표시가 없어 안 눌린 줄 알고, 또 누르면 두 번 놓였다)
let pressed = null, busyN = 0;
document.addEventListener?.("click", (e) => { pressed = { el: e.target?.closest?.("button") || null, t: Date.now() }; }, true);
export const guard = (fn) => async (...a) => {
  const b = pressed && Date.now() - pressed.t < 500 ? pressed.el : null;
  pressed = null;
  if (b?.getAttribute("aria-busy") === "true") return;
  b?.setAttribute("aria-busy", "true");
  if (busyN++ === 0) document.documentElement?.classList.add("busy");
  try { await fn(...a); } catch (e) { toast(e.message, true); } finally {
    b?.removeAttribute("aria-busy");
    if (--busyN === 0) document.documentElement?.classList.remove("busy");
  }
};


// ---------- 내 집 기억하기: 다른 화면에 다녀와도 스캔한 집과 보던 화면을 그대로 이어 간다 ----------
// 브라우저 저장소는 막혀 있을 수 있어서(사생활 보호 창 등) 실패해도 화면은 그냥 돌아간다.
const HOME_KEY = "lgb.home", UI_KEY = (pid) => `lgb.ui.${pid}`;
const readStore = (k) => { try { return JSON.parse(localStorage.getItem(k) || "null"); } catch { return null; } };
const writeStore = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)); } catch { /* 저장 못 해도 괜찮다 */ } };
/** 마지막으로 열어 본 집 {pid, token} 또는 null */
export const lastHome = () => { const h = readStore(HOME_KEY); return h && typeof h.pid === "string" ? h : null; };
// 이 브라우저에서 열어 본 집들 [{pid, token}] (최근 것이 앞). 로그인하지 않아도 첫 화면 ‘최근에 만든 집’에 보인다.
const HOMES_KEY = "lgb.homes", HOMES_MAX = 12;
export const localHomes = () => { const l = readStore(HOMES_KEY); return Array.isArray(l) ? l.filter((h) => h && typeof h.pid === "string") : []; };
export const rememberHome = (pid, token) => {
  const old = lastHome(), known = localHomes().find((h) => h.pid === pid);
  const tok = token || known?.token || (old?.pid === pid ? old.token : "");
  writeStore(HOME_KEY, { pid, token: tok });
  const all = [{ pid, token: tok }, ...localHomes().filter((h) => h.pid !== pid)];
  all.slice(HOMES_MAX).forEach((h) => { try { localStorage.removeItem(`lgb.thumb.${h.pid}`); } catch { /* 괜찮다 */ } });
  writeStore(HOMES_KEY, all.slice(0, HOMES_MAX));
};
/** 이 집의 고객 링크 토큰: 지금 주소의 ?t=, 아니면 이 브라우저가 기억하는 집 */
export function shareTokenFor(pid) {
  const [hp, q] = location.hash.slice(1).split("?");
  if (hp.split("/").filter(Boolean)[1] === pid) { const t = new URLSearchParams(q || "").get("t"); if (t) return t; }
  const last = lastHome();
  return (last?.pid === pid && last.token) || localHomes().find((h) => h.pid === pid)?.token || "";
}
export const forgetHome = (pid) => {
  if (!pid || lastHome()?.pid === pid) writeStore(HOME_KEY, null);
  if (pid) writeStore(HOMES_KEY, localHomes().filter((h) => h.pid !== pid));
  if (pid) { try { localStorage.removeItem(THUMB_KEY(pid)); } catch { /* 괜찮다 */ } }
};
// 집 미리보기 사진 (이 브라우저에만 둔다). 자리가 모자라면 그냥 넘어간다
const THUMB_KEY = (pid) => `lgb.thumb.${pid}`;
export const homeThumb = (pid) => { try { const v = localStorage.getItem(THUMB_KEY(pid)); return v && /^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(v) ? v : null; } catch { return null; } };
export const saveHomeThumb = (pid, url) => { try { localStorage.setItem(THUMB_KEY(pid), url); } catch { /* 저장 못 해도 괜찮다 */ } };
// 샘플 집은 한 번 만들면 같은 집을 다시 연다 (누를 때마다 새 집이 생기지 않게)
const SAMPLES_KEY = "lgb.samples";
export const sampleHome = (name) => { const m = readStore(SAMPLES_KEY); return m && m[name] && typeof m[name].pid === "string" ? m[name] : null; };
export const rememberSample = (name, home) => writeStore(SAMPLES_KEY, { ...(readStore(SAMPLES_KEY) || {}), [name]: home });
export const homeHref = (h = lastHome()) => (h ? `#/c/${encodeURIComponent(h.pid)}${h.token ? `?t=${encodeURIComponent(h.token)}` : ""}` : "#/new");
/** 집마다 보던 화면(보기·탭·살아 보기·카메라) */
export const uiState = (pid) => readStore(UI_KEY(pid)) || {};
export const saveUiState = (pid, patch) => writeStore(UI_KEY(pid), { ...uiState(pid), ...patch });
