# BEI3HK-E web handoff (v01)

LG induction cooktop family `BEI3HK-E`: BEI3HKHLE.AKOR, BEI3HKBLE.AKOR, BEI3HKSLE.AKOR.
One shared GLB, colour selected by `KHR_materials_variants` (variant name = full SKU). Same shape and mounting as the delivered BEI3AN-E (only the glass print and control-strip colours differ). The browser check was skipped for this family and replaced by the GLB inspection (variants, size, origin); nothing was deployed.

## Files
| Path | Purpose |
|---|---|
| `web/BEI3HK-E.glb` | Render GLB. Metres, Y-up, front (control strip) +Z, origin = centre of the countertop contact plane. Textures embedded. No cameras, lights or check bodies |
| `metadata/family.json` | Shared geometry, parts, variant list (index, name, SKU) |
| `metadata/<SKU>.json` | SKU, variant index/name, official colour label, material overrides, official URL, dimensions, mount point, installation rule IDs |
| `metadata/installation/<SKU>.json` | Official installation values with source and locator. Missing values are `null` with a reason |
| `references/sources.json` | Official sources (product pages, manual MFL71922911 topics, install guide) |
| `integration/housetwin-index-entry.json` | Only the three `index.json` entries to replace (keys kept) |
| `integration/package-manifest.json` | Version, counts, file list with SHA-256, verified / not verified |
| `integration/install_check.py` | Reference implementation of the installation check (best result is "candidate", never approval) |
| `qa/` | Final-GLB renders, comparison images with official photos, appearance score, dimension deviations, installation boundary tests, web check record (browser check skipped, GLB inspection instead) |

## Apply
1. Copy `web/BEI3HK-E.glb` to `apps/web/models/products/`.
2. In `apps/web/models/products/index.json`, replace only `models.BEI3HKHLE`, `models.BEI3HKBLE`, `models.BEI3HKSLE` with the entries in `housetwin-index-entry.json`.
3. Revert by restoring `"file": "BEI3HK-batch07-5989a1.glb"` for those three keys.

Korean guide with a worked example and test steps: `WEB-DEVELOPER-KO.md`.
