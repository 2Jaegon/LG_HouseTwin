import test from "node:test";
import assert from "node:assert/strict";
import { gapNotes, placementWarnings } from "../../apps/web/js/gapnote.js";

const ok = { mm: 4, need_mm: 4, ok: true, kind: "placement", line: [[0, 0], [1, 0]] };

test("잘 들어가면 아무것도 띄우지 않는다", () => {
  assert.deepEqual(gapNotes({ left: ok, right: { mm: 1963, need_mm: 4, ok: true, kind: "wall" }, back: { mm: 30, need_mm: null, ok: null, kind: "wall" }, top: { mm: 500, need_mm: 15, ok: true } }), []);
});

test("필요한 값이 없는 틈(가구)은 말하지 않는다", () => {
  assert.deepEqual(gapNotes({ left: { mm: 0, need_mm: 0, ok: true, kind: "wall" }, right: { mm: 2, need_mm: null, ok: null, kind: "wall" } }), []);
});

test("모자란 틈은 무엇과 얼마나 띄워야 하는지 한 문장으로", () => {
  const n = gapNotes({ left: { mm: 2, need_mm: 4, ok: false, kind: "placement", line: [[0, 0], [1, 0]] }, back: { mm: 40, need_mm: 50, ok: false, kind: "wall", line: [[0, 0], [0, 1]] }, top: { mm: 9, need_mm: 15, ok: false, kind: "ceiling" } });
  assert.deepEqual(n.map((x) => x.text), ["왼쪽 제품과 2 mm 더 띄워야 해요 (현재 2 / 필요 4 mm)", "뒤 벽과 10 mm 더 띄워야 해요 (현재 40 / 필요 50 mm)", "천장과 6 mm 더 띄워야 해요 (현재 9 / 필요 15 mm)"]);
  assert.equal(n[0].key, "left");
});

test("겹쳐 있으면 필요한 값만큼, 소수는 올림", () => {
  assert.equal(gapNotes({ right: { mm: 0, need_mm: 4, ok: false, kind: "wall" } })[0].text, "오른쪽 벽과 4 mm 더 띄워야 해요 (현재 0 / 필요 4 mm)");
  assert.equal(gapNotes({ right: { mm: 1.5, need_mm: 4, ok: false, kind: "object" } })[0].text, "오른쪽 가구와 2.5 mm 더 띄워야 해요 (현재 1.5 / 필요 4 mm)");
});

test("양옆 부족량이 같아도 제품 기준 양쪽을 구분한다", () => {
  const side = { mm: 0, need_mm: 4, ok: false, kind: "object" };
  const n = gapNotes({ left: { ...side, line: [[0, 0], [1, 0]] }, right: side });
  assert.deepEqual(n.map((x) => x.text), ["왼쪽 가구와 4 mm 더 띄워야 해요 (현재 0 / 필요 4 mm)", "오른쪽 가구와 4 mm 더 띄워야 해요 (현재 0 / 필요 4 mm)"]);
});

test("실제 상부장·선반을 천장이라고 부르지 않는다",()=>{
  assert.equal(gapNotes({top:{mm:10,need_mm:20,ok:false,kind:'placement'}})[0].text,'위 가구와 10 mm 더 띄워야 해요 (현재 10 / 필요 20 mm)');
  assert.equal(gapNotes({top:{mm:10,need_mm:20,ok:false,kind:'object'}})[0].text,'위 가구와 10 mm 더 띄워야 해요 (현재 10 / 필요 20 mm)');
});

test("편측100은 좌우합계가 아니라 한쪽확보로 안내한다",()=>{
  const n=gapNotes({side_any:{mm:40,need_mm:100,ok:false,kind:'placement'}});
  assert.equal(n.length,1);
  assert.equal(n[0].text,'왼쪽이나 오른쪽 한쪽에 60 mm 더 확보해야 해요 (현재 40 / 필요 100 mm)');
});

test("문 앞 실제 거리와 개방 후 통로를 각각 표시한다", () => {
  const first = gapNotes({front: {mm:350, need_mm:580, ok:false, kind:"wall", basis:"official"}});
  const second = gapNotes({front: {mm:150, need_mm:580, ok:false, kind:"wall", basis:"official"}});
  assert.deepEqual(first.map(x => x.text), ["문 앞 벽까지 230 mm 더 필요해요 (현재 350 / 필요 580 mm)"]);
  assert.deepEqual(second.map(x => x.text), ["문 앞 벽까지 430 mm 더 필요해요 (현재 150 / 필요 580 mm)"]);
  const path = gapNotes({front:{mm:740,need_mm:590,ok:true,basis:"official"},
    passage:{mm:150,need_mm:600,ok:false,kind:"wall",basis:"design"}});
  assert.deepEqual(path.map(x => x.text), ["문을 연 뒤 통로가 450 mm 부족해요 (현재 150 / 필요 600 mm · 일반 통행 기준)"]);
});

test("개폐의 추정값과 공식 미확인을 수치 단위와 구분한다", () => {
  const estimated = gapNotes({front:{mm:450,need_mm:600,ok:false,kind:"placement",basis:"assumed"}});
  const unknown = gapNotes({front:{mm:450,need_mm:null,ok:null,kind:"placement",basis:"unknown"}});
  assert.match(estimated[0].text, /150 mm.*추정 600 mm.*기준 확인 필요/);
  assert.equal(unknown[0].text, "문 앞 거리 450 mm · 개폐 기준 확인 필요");
  assert.equal(unknown[0].line, null);
});

test("개폐 거리 미정이면 제품 앞 통로이고, 모델 조건의 수치도 같은 경고에 붙인다", () => {
  const rows = placementWarnings({
    gaps:{passage:{mm:150,need_mm:600,ok:false,kind:"wall",basis:"design",after_opening:false}},
    placement_checks:[
      {code:"cabinet_w",label:"장 폭 부족",status:"no_fit",have_mm:580,need_mm:600,short_mm:20},
      {code:"appliance_site_back",label:"뒤쪽 배관 (현재 20 mm / 최소 100 mm)",status:"blocked",have_mm:20,need_mm:100,short_mm:80},
    ],
  });
  assert.deepEqual(rows.map(x => [x.status, x.text]), [
    ["check", "제품 앞 통로가 450 mm 부족해요 (현재 150 / 필요 600 mm · 일반 통행 기준)"],
    ["blocked", "장 폭 부족 (20 mm 부족 · 현재 580 / 필요 600 mm)"],
    ["blocked", "뒤쪽 배관 (현재 20 mm / 최소 100 mm) (80 mm 부족)"],
  ]);
});

test("문 열림 추정을 뺀 통로는 해당 기준이 추정임을 표시한다", () => {
  const notes = gapNotes({front:{mm:700,need_mm:600,ok:true,basis:"assumed"},
    passage:{mm:100,need_mm:600,ok:false,kind:"wall",basis:"design",after_opening:true}});
  assert.match(notes.find(row => row.key === "passage").text, /현재 100 \/ 필요 600 mm · 일반 통행 기준 · 문 열림 추정 적용/);
});

test("현재 거리와 필요 거리가 소수이면 큰 부족량도 같은 정밀도로 표시한다", () => {
  const notes = gapNotes({front:{mm:481.5,need_mm:590,ok:false,kind:"wall",basis:"official"}});
  assert.equal(notes[0].text, "문 앞 벽까지 108.5 mm 더 필요해요 (현재 481.5 / 필요 590 mm)");
});

test("같은 방향과 치수의 모델별 환기 경고를 반복 표시하지 않는다", () => {
  const rows = placementWarnings({gaps:{left:{mm:15,need_mm:30,ok:false,kind:"wall"}},placement_checks:[
    {code:"appliance_site_ventilation_left",label:"제품 왼쪽 설치 여유",status:"blocked",have_mm:15,need_mm:30,short_mm:15},
    {code:"appliance_site_ventilation_right",label:"제품 오른쪽 설치 여유",status:"blocked",have_mm:5,need_mm:40,short_mm:35},
  ]});
  assert.deepEqual(rows.map(x=>x.key),["left","appliance_site_ventilation_right"]);
});
