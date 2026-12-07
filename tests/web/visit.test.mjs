import test from "node:test";
import assert from "node:assert/strict";

import {
  formatKoPhone,
  checkVisitRequest,
  buildVisitSlots,
  formatVisitTime,
  toRequestPayload,
  VISIT_SCOPES,
} from "../../apps/web/js/visit.js";

test("한국 전화번호 입력은 숫자에 맞춰 자동으로 하이픈이 붙는다", () => {
  assert.equal(formatKoPhone("01012345678"), "010-1234-5678");
  assert.equal(formatKoPhone("010-1234-567"), "010-123-4567");
  assert.equal(formatKoPhone("021234567"), "02-123-4567");
  assert.equal(formatKoPhone("0212345678"), "02-1234-5678");
  assert.equal(formatKoPhone("15881234"), "1588-1234");
});

test("방문 스캔 입력 검사는 빈 칸·잘못된 전화번호·짧은 주소·과거 일시를 잡는다", () => {
  const now = new Date(2026, 11, 7, 15, 0);
  assert.equal(checkVisitRequest({ name: "", contact: "010-1234-5678", address: "서울시 강남구 테헤란로 123" }, now)?.field, "name");
  assert.equal(checkVisitRequest({ name: "홍길동", contact: "123", address: "서울시 강남구 테헤란로 123" }, now)?.field, "contact");
  assert.equal(checkVisitRequest({ name: "홍길동", contact: "010-1234-5678", address: "강남" }, now)?.field, "address");
  assert.equal(
    checkVisitRequest({ name: "홍길동", contact: "010-1234-5678", address: "서울시 강남구 테헤란로 123", preferred_at: "2026-12-06T10:00" }, now)?.field,
    "preferred_at",
  );
  assert.equal(
    checkVisitRequest({ name: "홍길동", contact: "010-1234-5678", address: "서울시 강남구 테헤란로 123", preferred_at: "2026-12-08T10:00" }, now),
    null,
  );
});

test("빠른 방문 시간 칩은 내일 오전·오후·주말·일정 상관없음을 오늘 날짜 기준으로 만든다", () => {
  // 2026-12-07(월) 15:00
  const slots = buildVisitSlots(new Date(2026, 11, 7, 15, 0));
  assert.deepEqual(
    slots.map((s) => [s.id, s.value]),
    [
      ["any", ""],
      ["tmrw_am", "2026-12-08T10:00"],
      ["tmrw_pm", "2026-12-08T14:00"],
      ["weekend", "2026-12-12T11:00"],
    ],
  );
  assert.match(formatVisitTime("2026-12-08T10:00"), /12월 8일.*오전 10:00/);
  assert.equal(formatVisitTime(""), "");
});

test("서버 전송 payload는 공백을 정리하고 희망 일시에 KST 오프셋(+09:00)을 붙인다", () => {
  const payload = toRequestPayload({
    name: "  김엘지 ",
    contact: "01012345678",
    address: " 서울 영등포구 여의대로 128 ",
    preferred_at: "2026-12-09T14:00",
    scope: "kitchen",
    note: "  주방 빌트인 실측  ",
  });
  assert.deepEqual(payload, {
    name: "김엘지",
    contact: "010-1234-5678",
    address: "서울 영등포구 여의대로 128",
    preferred_at: "2026-12-09T14:00:00+09:00",
    scope: "kitchen",
    note: "주방 빌트인 실측",
  });
  assert.ok(VISIT_SCOPES.some((s) => s.id === "kitchen"));
});
