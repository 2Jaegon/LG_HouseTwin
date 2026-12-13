# BEI3QK-OE web handoff (v01)

LG induction cooktop family `BEI3QK-OE`: BEI3QKBLOE.AKOR, BEI3QKHLOE.AKOR.
One shared GLB, colour selected by `KHR_materials_variants` (variant name = full SKU). Same shape and mounting as the delivered BEI3AN-E (only the glass print, without the boil-alert block, and the control-strip colours differ). The browser check was skipped for this family and replaced by the GLB inspection (variants, size, origin); nothing was deployed.

## Files
| Path | Purpose |
|---|---|
| `web/BEI3QK-OE.glb` | Render GLB. Metres, Y-up, front (control strip) +Z, origin = centre of the countertop contact plane. Textures embedded. No cameras, lights or check bodies |
| `metadata/family.json` | Shared geometry, parts, variant list (index, name, SKU) |
| `metadata/<SKU>.json` | SKU, variant index/name, official colour label, material overrides, official URL, dimensions, mount point, installation rule IDs |
| `metadata/installation/<SKU>.json` | Official installation values with source and locator. Missing values are `null` with a reason |
| `references/sources.json` | Official sources (product pages, manual MFL71922911 topics, BEI3QK**** column, install guide) |
| `integration/housetwin-index-entry.json` | Only the two `index.json` entries to replace (keys kept) |
| `integration/package-manifest.json` | Version, counts, file list with SHA-256, verified / not verified |
| `integration/install_check.py` | Reference implementation of the installation check (best result is "candidate", never approval) |
| `qa/` | Final-GLB renders, comparison images with official photos, appearance score, dimension deviations, installation boundary tests, web check record (browser check skipped, GLB inspection instead) |

## Apply
1. Copy `web/BEI3QK-OE.glb` to `apps/web/models/products/`.
2. In `apps/web/models/products/index.json`, replace only `models.BEI3QKBLOE`, `models.BEI3QKHLOE` with the entries in `housetwin-index-entry.json`.
3. Revert by restoring `"file": "BEI3QK-team-r1-335922.glb"` for those two keys.

Korean guide with a worked example and test steps: `WEB-DEVELOPER-KO.md`.
