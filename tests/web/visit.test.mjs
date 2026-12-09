import test from "node:test";
import assert from "node:assert/strict";

import {
  formatKoPhone,
  checkVisitRequest,
  buildVisitDays,
  VISIT_SLOTS,
  formatVisitTime,
  formatPreferred,
  toRequestPayload,
  visitStep,
  VISIT_STATUS,
  VISIT_SCOPES,
} from "../../apps/web/js/visit.js";

const OK = { name: "홍길동", contact: "010-1234-5678", address: "서울시 강남구 테헤란로 123", preferred_date: "2026-12-08", agree: "on" };

test("한국 전화번호 입력은 숫자에 맞춰 자동으로 하이픈이 붙는다", () => {
  assert.equal(formatKoPhone("01012345678"), "010-1234-5678");
  assert.equal(formatKoPhone("010-1234-567"), "010-123-4567");
  assert.equal(formatKoPhone("021234567"), "02-123-4567");
  assert.equal(formatKoPhone("0212345678"), "02-1234-5678");
  assert.equal(formatKoPhone("15881234"), "1588-1234");
});

test("방문 스캔 입력 검사: 필수는 이름·연락처·주소·희망 날짜·동의, 처음 걸린 칸을 알려 준다", () => {
  const now = new Date(2026, 11, 7, 15, 0);
  const field = (over) => checkVisitRequest({ ...OK, ...over }, now)?.field;
  assert.equal(field({ name: "" }), "name");
  assert.equal(field({ contact: "123" }), "contact");
  assert.equal(field({ address: "강남" }), "address");
  assert.equal(field({ preferred_date: "" }), "preferred_date");
  assert.equal(field({ preferred_date: "2026-12-06" }), "preferred_date"); // 지난 날
  assert.equal(field({ agree: undefined }), "agree");
  assert.equal(checkVisitRequest(OK, now), null);
  assert.equal(checkVisitRequest({ ...OK, preferred_slot: "am", note: "" }, now), null); // 선택 칸은 비워도 된다
});

test("희망 날짜는 내일부터 7일, 요일과 함께", () => {
  const days = buildVisitDays(new Date(2026, 11, 7, 15, 0)); // 12-07(월)
  assert.equal(days.length, 7);
  assert.deepEqual(days[0], { value: "2026-12-08", day: "8", dow: "화", month: 12 });
  assert.equal(days[6].value, "2026-12-14");
  assert.deepEqual(VISIT_SLOTS.map((s) => s.id), ["", "am", "pm"]);
});

test("희망 일정 글: 새 신청은 날짜·시간대, 예전 신청은 희망 일시", () => {
  assert.equal(formatPreferred({ preferred_date: "2026-12-08", preferred_slot: "am" }), "12월 8일 (화) 오전");
  assert.equal(formatPreferred({ preferred_date: "2026-12-08" }), "12월 8일 (화) 아무 때나");
  assert.match(formatPreferred({ preferred_at: "2026-12-08T10:00:00+09:00" }), /12월 8일.*오전 10:00/);
  assert.equal(formatPreferred({}), "");
  assert.match(formatVisitTime("2026-12-08T14:30"), /12월 8일.*오후 2:30/);
});

test("서버로 보내는 본문은 공백을 정리하고 동의는 true, 빈 선택 칸은 뺀다", () => {
  assert.deepEqual(
    toRequestPayload({ ...OK, name: "  김엘지 ", contact: "01012345678", preferred_slot: "", scope: "kitchen", note: "  주방 실측  " }),
    { name: "김엘지", contact: "010-1234-5678", address: "서울시 강남구 테헤란로 123", preferred_date: "2026-12-08",
      scope: "kitchen", note: "주방 실측", agree: true },
  );
  assert.equal(toRequestPayload({ ...OK, preferred_slot: "pm" }).preferred_slot, "pm");
  assert.ok(VISIT_SCOPES.some((s) => s.id === "kitchen"));
});

test("상태: 단계 번호와 이름. 예전 designed도 완료, 취소는 단계 밖", () => {
  assert.deepEqual(["requested", "assigned", "scheduled", "scanned", "designed"].map(visitStep), [0, 1, 2, 3, 3]);
  assert.equal(visitStep("canceled"), -1);
  assert.equal(VISIT_STATUS.designed.label, VISIT_STATUS.scanned.label);
  assert.equal(VISIT_STATUS.scheduled.label, "방문 예정");
});
