# BEF3AMB4-E web handoff (v01)

LG induction cooktop family `BEF3AMB4-E`: BEF3AMB4E.AKOR (one SKU).
One GLB with `KHR_materials_variants` (variant name = full SKU). Black Miradur glass with a **metal frame**: the product outline 575 × 515 mm is the outer edge of the frame; the glass sheet inside is 552 × 492 mm. The frame is 11.5 mm wide and slopes down from the glass top (4 mm) to 2 mm at its outer edge, outer corners R8.5. Frame size, slope and colour are estimates from the official photos (the manual and spec sheet give no frame dimensions). Glass, frame, lower body, mounting and cutout are the same as BEI3AMB4-E (and BEF3ASML-E), so the frame does not change installation. The print is the wide-zone layout of BEF3ASML-E (two WIDE 22 × 18 cm zones + right 18 cm burner, WIDE select icon, boil-alert block 0.5 L / 1.0 L / 1.5 L) plus the glass maker mark (SCHOTT CERAN® Miradur, drawn with similar fonts), with positions fitted to this SKU's photo. The variant changes only the glass (`CeramicGlass`). The browser check was skipped for this family and replaced by the GLB inspection (variants, size, origin). Nothing was deployed.

## Files
| Path | Purpose |
|---|---|
| `web/BEF3AMB4-E.glb` | Render GLB. Metres, Y-up, front (control side) +Z, origin = centre of the countertop contact plane. Textures embedded. No cameras, lights or check bodies |
| `metadata/family.json` | Shared geometry, parts, variant list (index, name, SKU) |
| `metadata/BEF3AMB4E.json` | SKU, variant index/name, official colour label, material overrides, official URL, dimensions, mount point, installation rule IDs |
| `metadata/installation/BEF3AMB4E.json` | Official installation values with source and locator. Missing values are `null` with a reason |
| `references/sources.json` | Official sources (product page, manual MFL71922910 topics, BEF3AMB** columns, install guide) |
| `integration/housetwin-index-entry.json` | Only the `index.json` entry to replace (key kept) |
| `integration/package-manifest.json` | Version, counts, file list with SHA-256, verified / not verified |
| `integration/install_check.py` | Reference implementation of the installation check (best result is "candidate", never approval) |
| `qa/` | Final-GLB renders, comparison images with official photos, appearance score, dimension deviations, installation boundary tests, web check record (browser check skipped, GLB inspection instead) |

## Apply
1. Copy `web/BEF3AMB4-E.glb` to `apps/web/models/products/`.
2. In `apps/web/models/products/index.json`, replace only `models.BEF3AMB4E` with the entry in `housetwin-index-entry.json`.
   - `BEF3AMB4E` currently uses `BEF3A-team-r1-5f524b.glb` with variant `BEF3AMB4E.AKOR`, shared with `BEF3ASMLE`. Only the `file` of `BEF3AMB4E` changes. Once `BEF3ASMLE` is also switched to `BEF3ASML-E.glb` (BEF3ASML-E v01), no key uses the old file (checked at jiye `e0b686b`); whether to delete it is the web developer's call.
3. To revert, restore the old entry.

Korean guide with a worked example and test steps: `WEB-DEVELOPER-KO.md`.
