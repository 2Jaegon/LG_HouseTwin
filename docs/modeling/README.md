# Refrigerator modeling

Target remote: https://github.com/2Jaegon/LG_HouseTwin.git, branch `jiyeonson`.
The original handoff directory is read-only input. Only the active SKU's inputs are copied.

Canonical layout (replaces the older work/revisions paths):

- `models/lg/refrigerators/<full-SKU>/source/baseline/`: unchanged selected b36 sources.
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
