# BEI3QH-E web handoff (v01)

LG induction cooktop family `BEI3QH-E`: BEI3QEBLOE.AKOR, BEI3QMBLOE.AKOR, BEI3HRBLE.AKOR, BEI3HSBLE.AKOR.
One shared GLB with `KHR_materials_variants` (variant name = full SKU). First black-glass family: one frameless black glass sheet 575 × 515 mm (no control-strip seam), same lower body, mounting and cutout as the delivered BEI3AN-E. The variant changes the whole glass (`CeramicGlass`): ceramic black for QE, HR and HS, Miradur black (purple tint) for QM. The glass maker mark printed on the real glass differs per SKU (eurokera / SCHOTT CERAN / none) and is left out of the shared print. The browser check was skipped for this family and replaced by the GLB inspection (variants, size, origin). Nothing was deployed.

## Files
| Path | Purpose |
|---|---|
| `web/BEI3QH-E.glb` | Render GLB. Metres, Y-up, front (control side) +Z, origin = centre of the countertop contact plane. Textures embedded. No cameras, lights or check bodies |
| `metadata/family.json` | Shared geometry, parts, variant list (index, name, SKU) |
| `metadata/<SKU>.json` | SKU, variant index/name, official colour label, material overrides, official URL, dimensions, mount point, installation rule IDs |
| `metadata/installation/<SKU>.json` | Official installation values with source and locator. Missing values are `null` with a reason |
| `references/sources.json` | Official sources (product pages, manual MFL71922911 topics, BEI3QEBL**/QMBL** and BEI3H**** columns, install guide) |
| `integration/housetwin-index-entry.json` | Only the four `index.json` entries to replace (keys kept) |
| `integration/package-manifest.json` | Version, counts, file list with SHA-256, verified / not verified |
| `integration/install_check.py` | Reference implementation of the installation check (best result is "candidate", never approval) |
| `qa/` | Final-GLB renders, comparison images with official photos, appearance score, dimension deviations, installation boundary tests, web check record (browser check skipped, GLB inspection instead) |

## Apply
1. Copy `web/BEI3QH-E.glb` to `apps/web/models/products/`.
2. In `apps/web/models/products/index.json`, replace only `models.BEI3QEBLOE`, `models.BEI3QMBLOE`, `models.BEI3HRBLE` and `models.BEI3HSBLE` with the entries in `housetwin-index-entry.json`.
   - `BEI3QEBLOE` and `BEI3QMBLOE` currently share `BEI3QE-QM-b25-5d7e14.glb` (no other key uses it).
   - `BEI3HRBLE` (`BEI3HR-batch08-7a2c05.glb`) and `BEI3HSBLE` (`BEI3HS-batch08-703eb6.glb`) have no `variant`. The new entries add `"variant": "BEI3HRBLE.AKOR"` / `"BEI3HSBLE.AKOR"`.
3. To revert, restore the four old entries.

Korean guide with a worked example and test steps: `WEB-DEVELOPER-KO.md`.
