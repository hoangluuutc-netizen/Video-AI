import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { TIKTOK_REELS_9x16 } from '../lib/safe-zone.mjs';

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const studioSafeZoneSource = fs.readFileSync(path.join(repoRoot, 'studio/src/safeZone.ts'), 'utf8');
const productAdSource = fs.readFileSync(path.join(repoRoot, 'studio/src/ProductAdVideo.tsx'), 'utf8');
const paddingMatch = studioSafeZoneSource.match(
  /TIKTOK_REELS_9x16_PADDING\s*=\s*Object\.freeze\(\{([\s\S]*?)\}\)/,
);

test('Remotion 9:16 padding matches the shared TikTok/Reels safe-zone profile', () => {
  assert.ok(paddingMatch, 'safeZone.ts must define TIKTOK_REELS_9x16_PADDING');
  const padding = Object.fromEntries(
    [...paddingMatch[1].matchAll(/(top|right|bottom|left):\s*(\d+)/g)].map(([, side, value]) => [side, Number(value)]),
  );

  assert.deepEqual(padding, {
    top: TIKTOK_REELS_9x16.top,
    right: TIKTOK_REELS_9x16.right,
    bottom: TIKTOK_REELS_9x16.bottom,
    left: TIKTOK_REELS_9x16.left,
  });
  assert.match(productAdSource, /TIKTOK_REELS_9x16_PADDING\.top/);
  assert.match(productAdSource, /TIKTOK_REELS_9x16_PADDING\.right/);
  assert.match(productAdSource, /TIKTOK_REELS_9x16_PADDING\.bottom/);
  assert.match(productAdSource, /TIKTOK_REELS_9x16_PADDING\.left/);
});
