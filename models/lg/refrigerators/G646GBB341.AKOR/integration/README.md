# G646GBB341.AKOR web developer handoff

This is an interactive asset handoff, not a deployment of housetwin.pages.dev.
The editable BLEND/F3D/STEP are in `../source/v2`; current GLBs are in `../web`.
Read the QA status before treating the asset as a completed visual replica.

## Target app connection

The public app inspected on 2026-11-30 uses Three.js r160, a GLTFLoader and
`js/viewer.js`'s `loadVariant`/`loadModel` pipeline. Its exact catalog key is
`G646GBB341`, linked to the old `G646-KnockOn-b36-e3f079.glb`. This alias is
specific to this verified model; do not strip suffixes from arbitrary SKUs.
The shared-space access token is not included in this handoff.

Copy the interactive GLB, `metadata/parts-motion.json` and this integration folder
to your own static assets. Update that one product index entry using
`housetwin-index-entry.json`. The current loader returns a cloned scene and
discards product animation clips, so changing the filename alone does not create
door controls. Bind the controller to each placed clone.

```js
import { createG646Controller } from './g646/g646-controller.mjs';
const spec = await fetch('./g646/parts-motion.json').then(r => r.json());
const g = await gltf.loadAsync('./g646/G646GBB341-interactive.glb');
const placedModel = g.scene.clone(true);
placementGroup.add(placedModel);
// placementGroup retains HouseTwin's position and yaw convention:
// rotation.y = -((placement.yaw_rad ?? Math.PI / 2) - Math.PI / 2).
const lamp = new THREE.PointLight(0xdceeff, 0, 1.4);
lamp.position.set(.20, 1.7, .13);
placedModel.add(lamp);
const controls = createG646Controller(placedModel, spec, { light: lamp });
controls.setDoor('door_upper_left', 55, { animate: true }); // DEGREES
// In your existing render loop:
controls.update(deltaSeconds);
// Once a corresponding door is sufficiently open:
controls.setDrawer('drawer_upper_left_produce', .5); // FRACTION, 0..1
controls.setKnockOn(true); // automatically off after 10 seconds
controls.reset();         // closes all parts; preserves placement/yaw
// Before replacing/removing this particular placement:
controls.dispose();      // does not dispose shared cloned mesh geometry
```

In the inspected `js/viewer.js`, bind the product clone AFTER its existing
`m.traverse(...)` material/shadow pass and BEFORE `g.add(m)`. Otherwise that host
pass can overwrite the controller's transparent-shadow settings. Bind regular
placements, not temporary drag previews whose opacity is deliberately changed.
Keep controllers in a map keyed by `placement_id`, update them in the render
loop, and dispose the old controller when the app rebuilds a placement.
Bind to the model clone, not to the room or the product placement group.

## Coordinate and rendering contract

- GLB: meters, Y-up, +Z front, floor-center origin, scale 1. CAD: mm, Z-up,
  -Y front. Do not apply another 0.001 conversion or another up-axis rotation.
- Use the closed envelope 0.914 x 1.860 x 0.709 m for product registration.
  Do not recenter or rescale using an open-door bounding box.
- Preserve hierarchy, node names and original PBR materials. Do not merge all
  meshes, flatten the scene, bake a product yaw into the child vertices, or give
  every mesh the same product color. The controller only changes local hinges.
- Transparent materials need a lit environment and appropriate transparency
  handling. The controller isolates mutable clear materials per placement and
  turns off their depth writes and cast shadows. Keep your app's tone mapping.
- `surface.js` currently changes materials matching `__door_finish`,
  `__trim_finish`, `__panel_` and `__case_finish` patterns. This asset's material
  names deliberately preserve its supplied CMF; do not rename all materials to
  `finish` or `glass`, which would trigger broader app overrides.
- Use the controller OR play animation clips on the same parts. Do not run an
  AnimationMixer and direct hinge control concurrently on the same nodes.
  The controller couples the folding mullion to the left upper door. Mixer users
  must coordinate the separate `mullion_fold` clip with that door themselves.

## Motion contract and limits

Four full doors have stable IDs `door_upper_left`, `door_upper_right`,
`door_lower_left`, `door_lower_right`. Ten drawer IDs and their travel are in
the metadata. `setDoor` accepts absolute degrees, clamps input and never adds
turns. `setDrawer` accepts a normalized fraction and checks the associated door.
Closing a door first retracts its associated drawers. Left/right signs are
already correct for GLB Y-up: do not add a minus sign in your app.
Both the hinge's local position and rotation change. Ship `g646-kinematics.mjs`
beside `g646-controller.mjs`; applying yaw alone loses the inward travel.
The four serialized door clips contain both position and rotation tracks.

Upper doors: official product specification 0..110 degrees. Lower doors:
temporary software 0..110 cap; their actual official maximum is unconfirmed.
The G646-specific path moves inward while rotating. Its endpoint follows the
exact G646 installation drawing's 110-degree pose, 135 mm side projection,
442 mm projection from the rear door line, and 66 mm panel thickness.
The virtual two-axis coefficients and intermediate angle law are derived,
not LG factory linkage dimensions. The top-plan drawing does not establish
the freezer's independent stop angle or its internal hinge construction.
`metadata/hinge-motion.json` records this distinction. Do not use the asset
as an installation approval or apply this profile to other refrigerator models.
The official M625 built-in example (108 degrees / 22 mm side gap) is different
from G646 Fit & Max (110-degree upper door / 4 mm side gap); neither value is
a universal rule for built-in or freestanding refrigerators.

Sources: [G646 product](https://www.lge.co.kr/product/refrigerators/g646gbb341),
[exact G646 installation section](https://www.lge.co.kr/story/setup-guide/refrigerator-installation-guide),
[LG dual-axis explanation](https://www.lge.co.kr/story/buying-guide/choicecrossroad-fit-and-max-refrigerator).

## Reproducible checks

From repository root:

```powershell
git lfs pull
node tools/modeling/viewer/verify-door-motion.mjs
node tools/modeling/viewer/verify-controller.mjs
node tools/modeling/viewer/verify-host-r160.mjs
node tools/modeling/viewer/verify-installation-motion.mjs
python tools/modeling/serve_viewer.py --port 8767
python tools/modeling/inspect_g646_glb.py
python tools/modeling/package_g646_web.py
```

The host r160 check uses a pinned task-local dependency under `tmp/three160`;
install it with `npm install --prefix tmp/three160 three@0.160.0 --ignore-scripts`.
No cloud credentials or production write access are needed for these tests.
