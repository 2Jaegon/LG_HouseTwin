import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const source = readFileSync(new URL('../../apps/web/js/remodel.js', import.meta.url), 'utf8');
function actual(name, env) {
  const start = source.indexOf(`\n  const ${name} =`);
  const end = source.indexOf('\n  };', start);
  assert.ok(start >= 0 && end > start, name);
  return vm.runInNewContext(`(${source.slice(source.indexOf('=',start)+1,end+4)})`, env);
}

function fixture() {
  const source = { preview: 'plans' };
  const editor = { photoPreviewActive: () => true, photoPreviewSource: () => source };
  const scene = { placements: [{ placement_id: 'draft_1', sku: 'G646GBB031' }] };
  const original = { type: 'image/webp' };
  const reference = { editor, original };
  const env = { project: { scene_state: scene }, realState: {}, renderPhotoReferences: new WeakMap([[source, reference]]), runEd: editor };
  env.activePhotoRender = actual('activePhotoRender', env);
  const shot = { image: 'current-3d', mask: 'current-mask', objects: [{ ref: 'draft_1' }] };
  return { env, reference, shot, original };
}

test('photo preview submits the actual original attachment with the viewport snapshot', async () => {
  const { env, reference, shot, original } = fixture();
  let seen;
  env.FileReader = class {
    readAsDataURL(file) { seen = file; this.result = 'data:image/webp;base64,original'; this.onload(); }
  };
  const body = await actual('photoRenderInput', env)(shot, reference);
  assert.equal(seen, original);
  assert.equal(body.reference_image, 'data:image/webp;base64,original');
  assert.equal(body.image, shot.image);
  assert.equal(body.mask, shot.mask);
  assert.equal(body.objects[0].sku, 'G646GBB031');
  assert.equal(shot.objects[0].sku, undefined);
});

test('only the same live photo preview can use the attachment', async () => {
  const { env, reference, shot } = fixture();
  let open;
  env.FileReader = class {
    readAsDataURL() { open = () => { this.result = 'data:image/webp;base64,original'; this.onload(); }; }
  };
  const make = actual('photoRenderInput', env);
  const pending = make(shot, reference);
  env.runEd.photoPreviewSource = () => ({ preview: 'plans' });
  assert.equal(env.activePhotoRender(), null);
  open();
  assert.equal(await pending, null);
  assert.equal(await make(shot, null), shot);
});
