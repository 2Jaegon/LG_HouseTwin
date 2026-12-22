// 새 집 화면(#/new)에 들어가면 도면·스캔 칸에 미리 올려 두는 파일. 바로 '3D로 만들기'를 눌러 볼 수 있게.
// 칸의 ×로 빼거나 다른 파일을 고르면 바뀐다. 파일은 apps/web/preset/ 에 둔다.
export const PRESET_FILES = [
  { kind: "plan", url: "preset/plan.jpg", name: "집도면.jpg", type: "image/jpeg" },
  { kind: "scan", url: "preset/RoomPlan.usdz", name: "RoomPlan.usdz", type: "model/vnd.usdz+zip" },
];

/** 미리 올릴 파일을 받아 [{ kind, file }]로. 못 받은 파일은 빼고, 다 못 받으면 빈 목록 */
export async function loadPresets(fetchFn = fetch) {
  const got = await Promise.all(PRESET_FILES.map(async (p) => {
    try {
      const res = await fetchFn(p.url);
      if (!res.ok) return null;
      return { kind: p.kind, file: new File([await res.blob()], p.name, { type: p.type }) };
    } catch { return null; }
  }));
  return got.filter(Boolean);
}
