# BEF3ASML-E web handoff (v01)

LG induction cooktop family `BEF3ASML-E`: BEF3ASMLE.AKOR, BEF3ASMLOE.AKOR.
One shared GLB with `KHR_materials_variants` (variant name = full SKU). The shape, Matteline glass material and print brightness are the same as the delivered BEI3ASML-OE: one black glass sheet, 575 × 515 mm, frameless, corner radius 9.5 mm (estimated from photos). Only the glass print differs. It has a wide-zone burner layout (WIDE 22 × 18 cm front and rear, plus an 18 cm right burner) and a WIDE icon in the control strip. Both SKUs use the same official glass (Matteline, matte black), so the two variants look the same. They differ only in burner power: BEF3ASMLOE has no WIDE turbo. That difference is metadata only. The browser check was skipped for this family, and the GLB inspection (variants, size, origin) was used instead. Nothing was deployed.

## Files
| Path | Purpose |
|---|---|
| `web/BEF3ASML-E.glb` | Render GLB. Metres, Y-up, front (control strip) +Z, origin = centre of the countertop contact plane. Textures embedded. No cameras, lights or check bodies |
| `metadata/family.json` | Shared geometry, parts, variant list (index, name, SKU) |
| `metadata/<SKU>.json` | SKU, variant index/name, official colour label, material overrides, official URL, dimensions, mount point, installation rule IDs |
| `metadata/installation/<SKU>.json` | Official installation values with source and locator. Missing values are `null` with a reason |
| `references/sources.json` | Official sources: product pages, manual MFL71922910 topics (BEF3AMB**·BEF3ASM***·BEF3AB**** column) and the install guide |
| `integration/housetwin-index-entry.json` | Only the two `index.json` entries to replace (keys kept) |
| `integration/package-manifest.json` | Version, counts, file list with SHA-256, verified / not verified |
| `integration/install_check.py` | Reference implementation of the installation check (best result is "candidate", never approval) |
| `qa/` | Final-GLB renders, comparison images with official photos, appearance score, dimension deviations, installation boundary tests and the web check record (browser check skipped, GLB inspection instead) |

## Apply
1. Copy `web/BEF3ASML-E.glb` to `apps/web/models/products/`.
2. In `apps/web/models/products/index.json`, replace only `models.BEF3ASMLE` and `models.BEF3ASMLOE` with the entries in `housetwin-index-entry.json`.
   - `BEF3ASMLE` currently points to `BEF3A-team-r1-5f524b.glb`, which BEF3AMB4E also uses. Keep that file.
   - `BEF3ASMLOE` currently points to `BEF3ASML-O-b24-67edf4.glb` with no `variant`. The new entry adds `"variant": "BEF3ASMLOE.AKOR"`.
3. To revert, restore the two old entries: `BEF3A-team-r1-5f524b.glb` with variant `BEF3ASMLE.AKOR`, and `BEF3ASML-O-b24-67edf4.glb` without a variant.

See `WEB-DEVELOPER-KO.md` for the Korean guide, with a worked example and test steps.
