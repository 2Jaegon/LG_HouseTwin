// 집 안 요소마다 짧은 해시번호 (#a3f9c). 서버 core/objhash.py와 같은 규칙: FNV-1a 32비트("종류:id") 16진수 8자리,
// 보여 줄 때는 앞 5자리이고 같은 집에서 겹치면 겹치지 않을 때까지 늘린다. 저장하지 않고 늘 id에서 계산한다.
export const SHORT = 5;

export function fnv1a(text) {
  let h = 0x811c9dc5;
  for (const b of new TextEncoder().encode(text)) h = Math.imul(h ^ b, 0x01000193) >>> 0;
  return h.toString(16).padStart(8, "0");
}

/** Map(key → 8자리) → Map(key → 겹치지 않는 가장 짧은 앞자리) */
export function shorten(fulls) {
  const out = new Map();
  for (const [k, f] of fulls) {
    let n = SHORT;
    while (n < f.length && [...fulls].some(([kk, o]) => kk !== k && o.slice(0, n) === f.slice(0, n))) n++;
    out.set(k, f.slice(0, n));
  }
  return out;
}

/** 이 집 요소들 [[종류, id], ...] → Map("종류:id" → 번호) */
export function houseHashes(items) {
  return shorten(new Map(items.map(([kind, id]) => [`${kind}:${id}`, fnv1a(`${kind}:${id}`)])));
}
