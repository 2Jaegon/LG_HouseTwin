import test from 'node:test';
import assert from 'node:assert/strict';
import { layout } from '../../apps/web/js/cabinet.js';

test('display has long transparent doors, thin frames and actual inner light strips', () => {
  const cab={kind:'glass_tall',outer_mm:{w:600,h:2280,d:400},parts:{side_l:18,side_r:18,back:9,toe_kick:80,shelves:5,doors:1,display:true,frame_w:14,internal_light:true},finish:{handle:'push'}};
  const parts=layout(cab).parts;
  assert(parts.some(p=>p.role==='glass'&&p.box[4]-p.box[1]>2000));
  assert.equal(parts.filter(p=>p.role==='light').length,2);
  assert(parts.filter(p=>p.name.endsWith('_frame_l')).every(p=>p.box[3]-p.box[0]===14));
});

test('chimney is exposed metal with a hollow duct and no fake cabinet door', () => {
  const cab={kind:'hood_cab',outer_mm:{w:600,h:400,d:350},parts:{hood_style:'chimney'},finish:{handle:'push'}};
  const parts=layout(cab).parts;
  assert(parts.some(p=>p.name.startsWith('hood_filter')));
  assert(parts.some(p=>p.name.startsWith('hood_duct')));
  assert(!parts.some(p=>p.role==='front'));
});
