import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fromHash, parseHex, hslHex, prepare, nearest} from '../web/colours.mjs';

test('hex handoffs accept only a six-digit colour', () => {
  assert.equal(fromHash('#colour=aB89D2'), 'AB89D2');
  assert.equal(parseHex('#Aaff00'), 'AAFF00');
  for (const bad of ['#colour=12345', '#colour=abcdef&name=picture', '#colour=blue', '#foo=abcdef', '#colour=abcdef00']) {
    assert.equal(fromHash(bad), null);
  }
});

test('museum HSL swatches map to sRGB', () => {
  assert.equal(hslHex({h:120, s:100, l:50}), '00FF00');
  assert.equal(hslHex({h:360, s:100, l:50}), 'FF0000');
  assert.equal(hslHex({h:72, s:0, l:50}), '808080');
  assert.equal(hslHex({h:72, s:101, l:50}), null);
});

test('real colour index has public-domain images, dated sources and distinct decades', () => {
  const data = JSON.parse(readFileSync(new URL('../web/data/colours.json', import.meta.url)));
  const index = prepare(data.records);
  assert.equal(index.length, data.records.length);
  assert.ok(index.length > 100);
  assert.equal(new Set(index.map(x=>x.row.id)).size, index.length);
  assert.ok(Number.isFinite(Date.parse(data.indexedAt)));
  assert.equal(prepare([{...index[0].row, is_public_domain:false}]).length, 0);
  const picks = nearest(index, index[0].hex);
  assert.equal(picks[0].distance, 0);
  assert.equal(new Set(picks.map(p=>p.decade)).size,3);
  assert.deepEqual(nearest(index,'xyz'),[]);
});
