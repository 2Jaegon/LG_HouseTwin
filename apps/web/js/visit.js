// 기사 방문 스캔 신청 화면 도우미 (전화번호 형식, 희망 날짜, 입력 검사, 상태, 내 신청 저장)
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
  requested: { label: "접수", tone: "open" },
  assigned: { label: "기사 배정", tone: "src" },
  scheduled: { label: "방문 예정", tone: "fit" },
  scanned: { label: "완료", tone: "unknown" },
  designed: { label: "완료", tone: "unknown" },
  canceled: { label: "취소", tone: "no_fit" },
};

/** 진행 막대 단계 이름. visitStep(status)가 이 안의 번호, 취소는 -1 */
export const VISIT_STEPS = ["접수", "기사 배정", "방문 예정", "완료"];
export function visitStep(status) {
  return { requested: 0, assigned: 1, scheduled: 2, scanned: 3, designed: 3 }[status] ?? -1;
}

/** 진행 막대 HTML. step = visitStep 값(0~3) */
export function stepBar(step) {
  return `<ol class="visit-bar" aria-label="진행 ${step + 1}/${VISIT_STEPS.length}단계">${VISIT_STEPS.map((s, i) =>
    `<li class="${i < step ? "done" : i === step ? "now" : ""}"${i === step ? ' aria-current="step"' : ""}>${s}</li>`).join("")}</ol>`;
}

export const VISIT_SLOTS = [
  { id: "", label: "아무 때나" },
  { id: "am", label: "오전 9~12시" },
  { id: "pm", label: "오후 1~6시" },
];
const SLOT_WORD = { am: "오전", pm: "오후" };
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
const ymd = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;

/** 희망 날짜 고르기: 내일부터 7일 */
export function buildVisitDays(now = new Date()) {
  return Array.from({ length: 7 }, (_, i) => {
    const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1 + i);
    return { value: ymd(d), day: String(d.getDate()), dow: DAY_KO[d.getDay()], month: d.getMonth() + 1 };
  });
}

/** 신청의 희망 일정 한 줄. 예전 신청은 preferred_at(일시) */
export function formatPreferred(r) {
  const m = String(r?.preferred_date || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!m) return formatVisitTime(r?.preferred_at);
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  return `${Number(m[2])}월 ${Number(m[3])}일 (${DAY_KO[d.getDay()]}) ${SLOT_WORD[r.preferred_slot] || "아무 때나"}`;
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

  const day = String(values?.preferred_date || "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || day < ymd(now)) {
    return { field: "preferred_date", msg: "희망 날짜를 골라 주세요" };
  }
  if (!values?.agree) return { field: "agree", msg: "개인정보 수집·이용에 동의해야 신청할 수 있어요" };
  return null;
}

/** 폼 값을 API POST /api/requests 요청 본문으로 정리한다 */
export function toRequestPayload(values) {
  const out = {
    name: String(values?.name || "").trim(),
    contact: formatKoPhone(values?.contact || "") || String(values?.contact || "").trim(),
    address: String(values?.address || "").trim(),
    preferred_date: String(values?.preferred_date || ""),
  };
  if (values?.preferred_slot) out.preferred_slot = values.preferred_slot;
  const scope = String(values?.scope || "").trim();
  if (scope) out.scope = scope;
  const note = String(values?.note || "").trim();
  if (note) out.note = note;
  out.agree = true;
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

/** 이 기기에 신청 기록을 남긴다. 확인 토큰도 여기에만 있다. front=false면 순서는 두고 값만 바꾼다 */
export function saveLocalVisit(receipt, front = true) {
  try {
    const prev = readLocalVisits().filter((x) => x && x.request_id !== receipt.request_id);
    const at = front ? 0 : Math.max(0, readLocalVisits().findIndex((x) => x?.request_id === receipt.request_id));
    const next = [...prev.slice(0, at), receipt, ...prev.slice(at)].slice(0, 10);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    return next;
  } catch {
    return [receipt];
  }
}
