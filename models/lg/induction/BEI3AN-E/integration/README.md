# BEI3AN-E web handoff (v01)

LG induction cooktop family `BEI3AN-E`: BEI3ANHLE.AKOR, BEI3ANBLE.AKOR, BEI3ANPLE.AKOR.
One shared GLB, colour selected by `KHR_materials_variants` (variant name = full SKU). Development check only; nothing was deployed.

## Files
| Path | Purpose |
|---|---|
| `web/BEI3AN-E.glb` | Render GLB. Metres, Y-up, front (control strip) +Z, origin = centre of the countertop contact plane. Textures embedded. No cameras, lights or check bodies |
| `metadata/family.json` | Shared geometry, parts, variant list (index, name, SKU) |
| `metadata/<SKU>.json` | SKU, variant index/name, official colour label, material overrides, official URL, dimensions, mount point, installation rule IDs |
| `metadata/installation/<SKU>.json` | Official installation values with source and locator. Missing values are `null` with a reason |
| `references/sources.json` | Official sources (product pages, manual MFL71922909 topics, install guide) |
| `integration/housetwin-index-entry.json` | Only the three `index.json` entries to replace (keys kept) |
| `integration/package-manifest.json` | Version, counts, file list with SHA-256, verified / not verified |
| `integration/install_check.py` | Reference implementation of the installation check (best result is "candidate", never approval) |
| `qa/` | Final-GLB renders, comparison images with official photos, appearance score, dimension deviations, installation boundary tests, web check |

## Apply
1. Copy `web/BEI3AN-E.glb` to `apps/web/models/products/`.
2. In `apps/web/models/products/index.json`, replace only `models.BEI3ANHLE`, `models.BEI3ANBLE`, `models.BEI3ANPLE` with the entries in `housetwin-index-entry.json`.
3. Revert by restoring `"file": "BEI3AN-10bcf3.glb"` for those three keys.

Korean guide with a worked example and test steps: `WEB-DEVELOPER-KO.md`.
