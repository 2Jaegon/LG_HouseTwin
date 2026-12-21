// 맞춤장 부위 → 마감, 마감 종류 → 재질 값. THREE 없이 쓰는 순수 함수 (node 테스트, worker glb.finish_role과 같은 규칙).

/** 부재 역할 → {group, id}. 걸레받이(kick)는 포인트 마감(accent)이 있으면 그것, 없으면 몸통 마감 */
export function finishRole(cab, role, partName = "") {
  const fin = cab?.finish || {};
  if (fin.side && (partName === "end_panel" || /(?:^|_)(?:side|end)_[lr](?:_void\d+)?$/.test(partName) || partName.startsWith("waterfall_")))
    return { group: "side", id: fin.side };
  if (role === "glass") return { group: "glass", id: cab?.glass || "clear" };
  if (role === "handle" || role === "frame") return { group: "handle", id: fin.handle === "push" ? "steel" : fin.handle };
  if (role === "top") return { group: "top", id: fin.top };
  if (role === "front") return { group: "panel", id: fin.front };
  if (role === "kick") return { group: "panel", id: fin.accent || fin.body };
  return { group: "panel", id: fin.body };
}

export function withSurfaceTint(cab, slot, material) {
  if (!["front", "top", "side", "body"].includes(slot)) return material;
  const tint = cab?.finish_tints?.[slot];
  if (!tint || tint.id !== cab?.finish?.[slot] || tint.id !== material?.id
    || typeof tint.hex !== "string" || !/^#[0-9a-f]{6}$/i.test(tint.hex)) return material;
  const appearance = { ...material, hex: tint.hex.toUpperCase() };
  if (["wood", "metal", "stone_veined"].includes(material.kind)) {
    if (material.kind === "metal") appearance.sampled = true;
    if (["h", "v", "diag"].includes(tint.grain)) appearance.grain = tint.grain;
    if (["fine", "medium", "bold"].includes(tint.pattern)) appearance.pattern = tint.pattern;
    if (typeof tint.detail_hex === "string" && /^#[0-9a-f]{6}$/i.test(tint.detail_hex)) {
      if (material.kind === "wood") appearance.grain_hex = tint.detail_hex.toUpperCase();
      if (material.kind === "stone_veined") appearance.vein_hex = tint.detail_hex.toUpperCase();
    }
  }
  return appearance;
}

/** 마감 항목 → 재질 값. map은 cabinet3d.js의 캔버스 무늬 이름 (사진 픽셀 없이 코드로 그린 무늬) */
export function matSpec(f) {
  const kind = f?.kind, id = f?.id;
  switch (kind) {
    case "gloss": return { type: "physical", roughness: 0.16, metalness: 0, clearcoat: 1, map: null, transparent: false };
    case "wood": return { type: "standard", roughness: 0.62, metalness: 0, clearcoat: 0, map: f?.grain === "h" ? "wood_h" : "wood", transparent: false };
    case "stone": return { type: "physical", roughness: id === "ceramic_dark" ? 0.5 : 0.28, metalness: 0, clearcoat: id === "ceramic_dark" ? 0.2 : 0.5, map: "stone", transparent: false };
    case "stone_veined": return { type: "physical", roughness: 0.3, metalness: 0, clearcoat: 0.45, map: "vein", transparent: false };
    case "travertine": return { type: "standard", roughness: 0.55, metalness: 0, clearcoat: 0, map: "travertine", transparent: false };
    case "plaster": return { type: "standard", roughness: 0.9, metalness: 0, clearcoat: 0, map: "plaster", transparent: false };
    case "metal": {
      const brushed = Boolean(f?.grain || /^steel.*brushed/.test(id ?? ""));
      if (f.sampled && brushed) return { type: "physical", roughness: 0.34, metalness: 0.8,
        anisotropy: 0.55, clearcoat: 0.1, map: "brushed", transparent: false };
      return { type: "standard", roughness: id === "black" ? 0.45 : 0.28, metalness: id === "black" ? 0.4 : 0.95,
        clearcoat: 0, map: brushed ? "brushed" : null, transparent: false };
    }
    case "light": return { type: "standard", roughness: 0.4, metalness: 0, clearcoat: 0, map: null, transparent: false, emissive: true };
    case "glass":
    case "glass_ribbed":
      return { type: "physical", roughness: kind === "glass_ribbed" ? 0.35 : 0.04, metalness: 0, clearcoat: 0, map: kind === "glass_ribbed" ? "rib" : null,
        transparent: true, opacity: f?.opacity ?? 0.15 };
    default: return { type: "standard", roughness: 0.88, metalness: 0, clearcoat: 0, map: null, transparent: false }; // 무광
  }
}
