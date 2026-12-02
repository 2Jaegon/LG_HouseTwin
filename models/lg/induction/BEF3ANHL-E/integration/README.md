# BEF3ANHL-E web handoff (v01)

LG induction cooktop family `BEF3ANHL-E`: BEF3ANHLE.AKOR, BEF3ANHLOE.AKOR.
One shared GLB with `KHR_materials_variants` (variant name = full SKU). Same shape and mounting as the delivered BEI3AN-E. Only the glass print differs: a wide-zone burner layout (WIDE 22 × 18 cm front/rear + 18 cm right burner) and a WIDE icon in the control strip. Both SKUs have the same official control-strip colour (Mist Essence White), so the two variants look identical; they differ only in burner power (turbo), which is metadata. The browser check was skipped for this family and replaced by the GLB inspection (variants, size, origin). Nothing was deployed.

## Files
| Path | Purpose |
|---|---|
| `web/BEF3ANHL-E.glb` | Render GLB. Metres, Y-up, front (control strip) +Z, origin = centre of the countertop contact plane. Textures embedded. No cameras, lights or check bodies |
| `metadata/family.json` | Shared geometry, parts, variant list (index, name, SKU) |
| `metadata/<SKU>.json` | SKU, variant index/name, official colour label, material overrides, official URL, dimensions, mount point, installation rule IDs |
| `metadata/installation/<SKU>.json` | Official installation values with source and locator. Missing values are `null` with a reason |
| `references/sources.json` | Official sources (product pages, manual MFL71922910 topics, BEF3AN**** column, install guide) |
| `integration/housetwin-index-entry.json` | Only the two `index.json` entries to replace (keys kept) |
| `integration/package-manifest.json` | Version, counts, file list with SHA-256, verified / not verified |
| `integration/install_check.py` | Reference implementation of the installation check (best result is "candidate", never approval) |
| `qa/` | Final-GLB renders, comparison images with official photos, appearance score, dimension deviations, installation boundary tests, web check record (browser check skipped, GLB inspection instead) |

## Apply
1. Copy `web/BEF3ANHL-E.glb` to `apps/web/models/products/`.
2. In `apps/web/models/products/index.json`, replace only `models.BEF3ANHLE` and `models.BEF3ANHLOE` with the entries in `housetwin-index-entry.json`.
   - `BEF3ANHLE` currently points to `BEF3AN-b23-c113df.glb`, which BEF3ANBLE, BEF3ANPLE and BEF3ANSLE also use. Keep that file.
   - `BEF3ANHLOE` currently points to `BEF3AN-O-b24-f144bd.glb` with no `variant`. The new entry adds `"variant": "BEF3ANHLOE.AKOR"`.
3. To revert, restore the two old entries (`BEF3AN-b23-c113df.glb` + variant `BEF3ANHLE.AKOR`; `BEF3AN-O-b24-f144bd.glb` without variant).

Korean guide with a worked example and test steps: `WEB-DEVELOPER-KO.md`.
