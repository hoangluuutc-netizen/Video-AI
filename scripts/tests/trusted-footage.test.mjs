import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { buildTrustedFootageArgs, resolveTrustedSceneClip } from '../lib/footage.mjs';

test('resolveTrustedSceneClip only resolves an existing trusted real-footage clip', (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'trusted-footage-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  fs.mkdirSync(path.join(root, 'clips'));
  fs.writeFileSync(path.join(root, 'clips', 'own.mp4'), 'fake');
  const own = { id: 'own', productId: 'product-1', filePath: 'clips/own.mp4' };
  const catalog = new Map([['own', own], ['other', { ...own, id: 'other', productId: 'product-2' }], ['missing', { ...own, id: 'missing', filePath: 'clips/missing.mp4' }]]);
  const scene = { type: 'real-footage', footageId: 'own' };
  assert.deepEqual(resolveTrustedSceneClip(scene, { productId: 'product-1' }, catalog, root), {
    clip: own,
    absPath: path.join(root, 'clips', 'own.mp4')
  });
  for (const [candidate, campaign] of [
    [scene, { productId: '' }],
    [scene, { productId: 'product-2' }],
    [{ ...scene, footageId: 'missing' }, { productId: 'product-1' }],
    [{ ...scene, type: 'ai-experience' }, { productId: 'product-1' }],
    [{ ...scene, footageId: '' }, { productId: 'product-1' }],
    [{ ...scene, footageId: 'unknown' }, { productId: 'product-1' }]
  ]) assert.equal(resolveTrustedSceneClip(candidate, campaign, catalog, root), null);
  assert.ok(resolveTrustedSceneClip(scene, { replaceSampleWithOwnAssets: false }, catalog, root));
});

test('buildTrustedFootageArgs loops the clip, formats start time and maps all audio cases', () => {
  const base = { clipAbs: 'clip.mp4', startSec: 2.5, durSec: 4, vf: 'vf-value', encArgs: ['-preset', 'fast'], segOut: 'out.mp4' };
  const voiced = buildTrustedFootageArgs({ ...base, audioAbs: 'voice.wav', clipHasAudio: true });
  assert.ok(voiced.indexOf('-stream_loop') < voiced.indexOf('-i'));
  assert.deepEqual(voiced.slice(voiced.indexOf('-stream_loop'), voiced.indexOf('-stream_loop') + 6), ['-stream_loop', '-1', '-ss', '2.50', '-t', '4']);
  assert.equal(voiced[voiced.lastIndexOf('-map') + 1], '1:a:0');
  assert.equal(voiced[voiced.indexOf('-vf') + 1], 'vf-value');

  const clipAudio = buildTrustedFootageArgs({ ...base, audioAbs: '', clipHasAudio: true });
  assert.equal(clipAudio[clipAudio.lastIndexOf('-map') + 1], '0:a:0');
  const silent = buildTrustedFootageArgs({ ...base, audioAbs: '', clipHasAudio: false });
  assert.ok(silent.includes('anullsrc=r=48000:cl=stereo'));
  assert.equal(silent[silent.lastIndexOf('-map') + 1], '1:a:0');
});
