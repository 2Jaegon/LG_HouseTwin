# G646 motion completion

User narrowed scope: prior 0cab1f2 level is sufficient for internal design.
Keep the current refined source; do not roll it back or continue micro-detail work.

Read references/installation/motion-research.json and the three G646 diagrams.
Upper official max110; lower official max remains null, temporary cap110.
Fit & Max uses inward path motion; do not apply a generic rear-fixed hinge to
this model or generalize a legacy M625 built-in 108-degree example to every SKU.

Next: guide-constrained movement in BLEND/GLB/controller; exact current GLB r160
UI open/close, rotation and reset. Check static and animated transform parity.
Use python tools/modeling/serve_viewer.py --port8767 (host-visible execution) to
avoid stale r180 modules cached on the earlier 8766 origin. No live deployment.
Commit and push meaningful stages to origin/jiyeonson; verify remote/LFS bytes.
