# BEI3ASML-OE web handoff (v01)

LG induction cooktop family `BEI3ASML-OE`: BEI3ASMLOE.AKOR (one SKU).
One GLB with `KHR_materials_variants` (variant name = full SKU). Same shape as the delivered BEI3QH-E: one frameless black glass sheet 575 × 515 mm (no control-strip seam), same lower body, mounting and cutout as BEI3AN-E, glass corners rounded to R9.0 (photo estimate). The print adds the boil-alert block (0.5 L / 1.0 L / 1.5 L). The variant changes the whole glass (`CeramicGlass`): Matte Line matte black. The glass maker mark printed on the real glass (SCHOTT CERAN) is left out of the print. Targets group BEI3A-LOE was split into `BEI3AMBL-OE` and `BEI3ASML-OE` because the Matte Line photos show rounder glass corners and a much fainter print than the Miradur photos, which one shared GLB could not match. The browser check was skipped for this family and replaced by the GLB inspection (variants, size, origin). Nothing was deployed.

## Files
| Path | Purpose |
|---|---|
| `web/BEI3ASML-OE.glb` | Render GLB. Metres, Y-up, front (control side) +Z, origin = centre of the countertop contact plane. Textures embedded. No cameras, lights or check bodies |
| `metadata/family.json` | Shared geometry, parts, variant list (index, name, SKU) |
| `metadata/BEI3ASMLOE.json` | SKU, variant index/name, official colour label, material overrides, official URL, dimensions, mount point, installation rule IDs |
| `metadata/installation/BEI3ASMLOE.json` | Official installation values with source and locator. Missing values are `null` with a reason |
| `references/sources.json` | Official sources (product page, manual MFL71922909 topics, BEI3AMB***/BEI3AS***** columns, install guide) |
| `integration/housetwin-index-entry.json` | Only the `index.json` entry to replace (key kept) |
| `integration/package-manifest.json` | Version, counts, file list with SHA-256, verified / not verified |
| `integration/install_check.py` | Reference implementation of the installation check (best result is "candidate", never approval) |
| `qa/` | Final-GLB renders, comparison images with official photos, appearance score, dimension deviations, installation boundary tests, web check record (browser check skipped, GLB inspection instead) |

## Apply
1. Copy `web/BEI3ASML-OE.glb` to `apps/web/models/products/`.
2. In `apps/web/models/products/index.json`, replace only `models.BEI3ASMLOE` with the entry in `housetwin-index-entry.json`.
   - `BEI3ASMLOE` currently uses `BEI3ASML-O-b22-039a3c.glb` (no other key uses it) and has no `variant`. The new entry adds `"variant": "BEI3ASMLOE.AKOR"`.
3. To revert, restore the old entry.

Korean guide with a worked example and test steps: `WEB-DEVELOPER-KO.md`.
