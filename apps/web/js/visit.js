// 기사 방문 스캔 신청 화면 도우미 (전화번호 형식, 빠른 일정 칩, 입력 검사, 내 신청 저장)
const STORAGE_KEY = "lgb.visitRequests";
const DAY_KO = ["일", "월", "화", "수", "목", "금", "토"];

export const VISIT_SCOPES = [
  { id: "kitchen", label: "주방 · 빌트인 중심", desc: "냉장고·식기세척기·오븐 자리 실측" },
  { id: "living_kitchen", label: "거실 + 주방", desc: "공용 공간 동선·채광·와이파이까지" },
  { id: "whole", label: "집 전체 스캔", desc: "방·드레스룸·욕실까지 3D 구성" },
];

export const VISIT_NOTE_PRESETS = [
  "도면을 미리 가지고 있어요",
  "공동현관 호출/비밀번호 필요",
  "기존 냉장고·가구 철거 예정",
  "입주·리모델링 일정이 정해졌어요",
];

export const VISIT_STATUS = {
  requested: { label: "접수 대기", tone: "conditional" },
  scanned: { label: "스캔 완료", tone: "fit" },
};

export function scopeLabel(id) {
  return VISIT_SCOPES.find((s) => s.id === id)?.label || "";
}

/** 숫자만 뽑아 한국 전화번호에 맞게 하이픈(-)을 붙인다 */
export function formatKoPhone(raw) {
  const d = String(raw || "").replace(/\D/g, "").slice(0, 11);
  if (!d) return "";
  if (d.startsWith("02")) {
    const s = d.slice(0, 10);
    if (s.length <= 2) return s;
    if (s.length <= 5) return `${s.slice(0, 2)}-${s.slice(2)}`;
    if (s.length <= 9) return `${s.slice(0, 2)}-${s.slice(2, 5)}-${s.slice(5)}`;
    return `${s.slice(0, 2)}-${s.slice(2, 6)}-${s.slice(6)}`;
  }
  if (/^(15|16|18)/.test(d) && d.length <= 8) {
    return d.length <= 4 ? d : `${d.slice(0, 4)}-${d.slice(4)}`;
  }
  if (d.length <= 3) return d;
  if (d.length <= 6) return `${d.slice(0, 3)}-${d.slice(3)}`;
  if (d.length <= 10) return `${d.slice(0, 3)}-${d.slice(3, 6)}-${d.slice(6)}`;
  return `${d.slice(0, 3)}-${d.slice(3, 7)}-${d.slice(7)}`;
}

const pad2 = (n) => String(n).padStart(2, "0");

export function toLocalDateTimeValue(d) {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}T${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
}

export function minDateTimeLocal(now = new Date()) {
  return toLocalDateTimeValue(now);
}

/** 오늘 기준 빠른 방문 희망 일시 칩 목록 */
export function buildVisitSlots(now = new Date()) {
  const at = (daysAhead, hour, minute) => {
    const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + daysAhead, hour, minute, 0, 0);
    return toLocalDateTimeValue(d);
  };
  const dow = now.getDay();
  const satOffset = dow === 6 ? 7 : 6 - dow;
  return [
    { id: "any", label: "일정 상관없음", value: "" },
    { id: "tmrw_am", label: "내일 오전 10시", value: at(1, 10, 0) },
    { id: "tmrw_pm", label: "내일 오후 2시", value: at(1, 14, 0) },
    { id: "weekend", label: "주말 오전 11시", value: at(satOffset, 11, 0) },
  ];
}

/** "2026-12-08T10:00" 또는 ISO 문자열을 사람이 읽기 쉬운 한국어 시각으로 바꾼다 */
export function formatVisitTime(iso) {
  const s = String(iso || "").trim();
  if (!s) return "";
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
  if (!m) return "";
  const dt = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4]), Number(m[5]));
  if (Number.isNaN(dt.getTime())) return "";
  const hh = Number(m[4]);
  const ap = hh < 12 ? "오전" : "오후";
  const h12 = hh % 12 || 12;
  return `${Number(m[2])}월 ${Number(m[3])}일 (${DAY_KO[dt.getDay()]}) ${ap} ${h12}:${m[5]}`;
}

function parseLocalDateTime(val) {
  const m = String(val || "").trim().match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
  if (!m) return null;
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4]), Number(m[5]));
  return Number.isNaN(d.getTime()) ? null : d;
}

/** 보내기 전 방문 스캔 신청 입력 검사. 처음 걸리는 {field, msg}, 없으면 null */
export function checkVisitRequest(values, now = new Date()) {
  const name = String(values?.name || "").trim();
  if (!name) return { field: "name", msg: "이름을 입력해 주세요" };

  const digits = String(values?.contact || "").replace(/\D/g, "");
  if (!/^\d{8,11}$/.test(digits)) {
    return { field: "contact", msg: "연락처를 정확히 입력해 주세요 (예: 010-1234-5678)" };
  }

  const address = String(values?.address || "").trim();
  if (address.length < 5) {
    return { field: "address", msg: "방문하실 주소를 자세히 입력해 주세요 (동·호수 포함)" };
  }

  const pref = String(values?.preferred_at || "").trim();
  if (pref) {
    const dt = parseLocalDateTime(pref);
    if (!dt || dt.getTime() < now.getTime() - 60 * 60 * 1000) {
      return { field: "preferred_at", msg: "희망 방문 일시는 현재 시각 이후로 골라 주세요" };
    }
  }
  return null;
}

/** 폼 값을 API POST /api/requests 요청 본문으로 정리한다 */
export function toRequestPayload(values) {
  const out = {
    name: String(values?.name || "").trim(),
    contact: formatKoPhone(values?.contact || "") || String(values?.contact || "").trim(),
    address: String(values?.address || "").trim(),
  };
  const pref = String(values?.preferred_at || "").trim();
  if (pref) out.preferred_at = pref.length === 16 ? `${pref}:00+09:00` : pref;
  const scope = String(values?.scope || "").trim();
  if (scope) out.scope = scope;
  const note = String(values?.note || "").trim();
  if (note) out.note = note;
  return out;
}

export function readLocalVisits() {
  try {
    const arr = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(arr) ? arr : [];
  } catch {
    return [];
  }
}

export function saveLocalVisit(receipt) {
  try {
    const prev = readLocalVisits().filter((x) => x && x.request_id !== receipt.request_id);
    const next = [receipt, ...prev].slice(0, 10);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    return next;
  } catch {
    return [receipt];
  }
}
