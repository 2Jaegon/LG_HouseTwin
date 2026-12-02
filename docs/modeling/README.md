# Refrigerator modeling

Target remote: https://github.com/2Jaegon/LG_HouseTwin.git, branch `jiyeonson`.
The original handoff directory is read-only input. Only the active SKU's inputs are copied.

Canonical layout (replaces the older work/revisions paths):

- `models/lg/refrigerators/<full-SKU>/source/baseline/`: unchanged selected sources (G646 b36; M876 b125).
- `source/v2/`: editable revised F3D, STEP and BLEND.
- `web/`: actual exported closed, open and interactive GLBs.
- `metadata/`: provenance, parts, pivots and operation contract.
- `references/`: official images, selected manual content and source register.
- `qa/`: fixed checklist, comparison renders and actual-file checks.
- `tools/modeling/`: reproducible SKU-specific revision/export/inspection scripts.
- `docs/modeling/progress.json` and `NEXT.md`: authoritative state and restart instructions.

Environment: Fusion MCP plus local Blender 5.3. Nominal CAD coordinates are mm,
Z-up, -Y front. Blender uses meters Z-up, -Y front; GLB exporter converts to
meters Y-up, +Z front. Floor center is the origin. Scale conversion happens once.

The 90/100 closed and open targets are reference-comparison review scores, not
physical accuracy percentages. Both scores and all hard gates must pass. WIP is
not a finished model. Invisible mechanism dimensions and hinge paths inferred
from photos must stay labeled as reconstruction estimates.

Binary assets use scoped Git LFS. Do not commit the complete handoff ZIP, OBJ
caches, backups, credentials or unrelated work. Stage exact files only.

M876GBB582.AKOR delivery entry is its `README-KO.md` and
`metadata/delivery-manifest.json`. Use `integration/README-KO.md` to bind the six
independent/nested door controls. The final32-item review and actual r160 UI
evidence are in its `qa/` folder. Geometry rebuild must be followed by
`finish_m876_materials.py`; shared geometric palette alone is not the final PBR pass.
Its freestanding upper main official135 is separate from lower software135 and
outer software110. Do not replace these with G646's limits or translating path.

A202S.AKOR continues the actual A202-b77 original (12 CAD components/85 original
history items and20 BLEND meshes). Its one right-hinged freezer door and seven
internal pullout tiers are distinct from the previous multi-door refrigerators.
Use its model README and delivery manifest for current approval status.135deg,
all runner lengths, the fixed axis and hinge-side clearance geometry are reconstructed.
P606's old pending gate is historical; the current inspection-v1 actual browser record supersedes that status.

## Current additional inspection revision

Read inspection-delivery-summary.json, the model delivery manifest, source/v3 and integration/INSPECTION-KO.md. Old source/v2 and accepted geometry are preserved. The new actual GLB is <model>-inspection.glb. Public/reconstructed inspection never constitutes site installation approval or production integration.
