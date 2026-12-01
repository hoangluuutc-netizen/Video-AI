import test from 'node:test';
import assert from 'node:assert/strict';
import {
  TIKTOK_REELS_9x16,
  fitRectIntoSafeZone,
  isInsideSafeZone,
  getVerticalTextOverlayRects,
  computeVerticalLayout,
  buildVerticalLayerFilters
} from '../lib/safe-zone.mjs';

test('TikTok/Reels 9:16 profile keeps the approved conservative margins', () => {
  assert.deepEqual(TIKTOK_REELS_9x16, {
    width: 1080,
    height: 1920,
    top: 120,
    bottom: 480,
    left: 60,
    right: 150
  });
});

test('isInsideSafeZone includes all four edges and rejects any overflow', () => {
  assert.equal(isInsideSafeZone({ x: 60, y: 120, width: 870, height: 1320 }), true);
  assert.equal(isInsideSafeZone({ x: 59, y: 120, width: 870, height: 1320 }), false);
  assert.equal(isInsideSafeZone({ x: 60, y: 119, width: 870, height: 1320 }), false);
  assert.equal(isInsideSafeZone({ x: 60, y: 120, width: 871, height: 1320 }), false);
  assert.equal(isInsideSafeZone({ x: 60, y: 120, width: 870, height: 1321 }), false);
});

test('fitRectIntoSafeZone clamps position and shrinks rectangles that are too large', () => {
  const fitted = fitRectIntoSafeZone({ x: -20, y: 2000, width: 1200, height: 2000 });
  assert.deepEqual(fitted, { x: 60, y: 120, width: 870, height: 1320 });
  assert.equal(isInsideSafeZone(fitted), true);
});

test('mọi lớp chữ dọc của cutlist đều nằm trọn trong hồ sơ an toàn', () => {
  const rects = getVerticalTextOverlayRects();
  assert.deepEqual(Object.keys(rects), ['hook', 'hookText', 'subtitle', 'subtitleRule', 'subtitleText', 'draft']);
  for (const [name, rect] of Object.entries(rects)) {
    assert.equal(isInsideSafeZone(rect), true, `${name} nằm ngoài vùng an toàn: ${JSON.stringify(rect)}`);
  }
  assert.ok(rects.subtitle.y + rects.subtitle.height <= TIKTOK_REELS_9x16.height - TIKTOK_REELS_9x16.bottom);
  assert.ok(rects.draft.y + rects.draft.height <= TIKTOK_REELS_9x16.height - TIKTOK_REELS_9x16.bottom);
});

test('4 bố cục giữ ảnh sản phẩm nguyên tỷ lệ, trong safe-zone và không bị chữ che', () => {
  const productSizes = [
    { prodW: 1000, prodH: 1000, label: 'square' },
    { prodW: 900, prodH: 1600, label: 'portrait' },
    { prodW: 1600, prodH: 900, label: 'landscape' }
  ];
  const characterSizes = [
    { charW: 1000, charH: 1000 },
    { charW: 900, charH: 1600 },
    { charW: 1600, charH: 900 }
  ];
  const textRects = getVerticalTextOverlayRects();

  for (const { prodW, prodH, label } of productSizes) {
    for (let layoutId = 0; layoutId < 4; layoutId++) {
      const charSize = characterSizes[layoutId % characterSizes.length];
      const result = computeVerticalLayout({ layoutId, prodW, prodH, ...charSize });
      const { product, character, hook, subtitle, price } = result;
      const margin = product.motionY;
      const productMotionBounds = {
        x: product.x,
        y: product.y - margin,
        width: product.width,
        height: product.height + margin * 2
      };
      const textBlocks = { hook, subtitle, price, ...textRects };
      const textEntries = Object.entries(textBlocks).filter(([, rect]) => rect);
      const overlaps = (a, b) => a.x < b.x + b.width && a.x + a.width > b.x &&
        a.y < b.y + b.height && a.y + a.height > b.y;

      // (a) All text rectangles stay within the profile.
      for (const [name, rect] of textEntries) {
        assert.ok(isInsideSafeZone(rect), `${label}/layout-${layoutId}: ${name} outside safe-zone`);
      }
      // (b) Product does not intersect text, including its full +/-14px motion envelope.
      for (const [name, rect] of textEntries) {
        assert.equal(overlaps(productMotionBounds, rect), false, `${label}/layout-${layoutId}: product intersects ${name}`);
      }
      // (c) Product and its full movement envelope stay inside safe-zone.
      assert.ok(isInsideSafeZone(productMotionBounds), `${label}/layout-${layoutId}: product outside safe-zone`);
      // (d) No text block overlaps the top 35% face region of the character.
      const face = { ...character, height: character.height * 0.35 };
      for (const [name, rect] of textEntries) {
        assert.equal(overlaps(face, rect), false, `${label}/layout-${layoutId}: ${name} covers character face`);
      }
      // (e) Product remains visually prominent at one of the two approved minimums.
      assert.ok(
        product.width >= TIKTOK_REELS_9x16.width * 0.55 ||
        product.height >= (TIKTOK_REELS_9x16.height - TIKTOK_REELS_9x16.top - TIKTOK_REELS_9x16.bottom) * 0.45,
        `${label}/layout-${layoutId}: product too small (${product.width}x${product.height})`
      );
      // Fitted dimensions preserve the source aspect ratio to within rounding tolerance.
      assert.ok(Math.abs(product.width / product.height - prodW / prodH) < 0.01);
    }
  }
});

test('(f) filter cả 4 bố cục có Ken Burns crop cho nhân vật, giữ nguyên crop-free cho sản phẩm', () => {
  for (let layoutIndex = 0; layoutIndex < 4; layoutIndex++) {
    const layout = computeVerticalLayout({
      layoutId: layoutIndex,
      prodW: 1000,
      prodH: 1000,
      charW: 900,
      charH: 1600
    });
    const { productFilter, characterFilter } = buildVerticalLayerFilters({
      product: layout.product,
      character: layout.character,
      layoutIndex,
      totalFrames: 90,
      fps: 30
    });

    assert.match(characterFilter, /crop=iw\*0\.86:ih\*0\.72:iw\*0\.07:ih\*0\.04/);
    assert.match(characterFilter, /force_original_aspect_ratio=increase,crop=/);
    assert.match(characterFilter, /zoompan=z='min\(zoom\+/);
    assert.ok(characterFilter.includes(`s=${layout.character.width}x${layout.character.height}:fps=30`));
    assert.doesNotMatch(productFilter, /(?:^|,)crop=/);
  }
});

test('(g) cảnh cận sản phẩm đạt 70% bề rộng hoặc 55% chiều cao vùng an toàn cho đủ 3 tỷ lệ ảnh', () => {
  const productSizes = [
    { prodW: 1000, prodH: 1000, label: 'square' },
    { prodW: 900, prodH: 1600, label: 'portrait' },
    { prodW: 1600, prodH: 900, label: 'landscape' }
  ];
  const safeHeight = TIKTOK_REELS_9x16.height - TIKTOK_REELS_9x16.top - TIKTOK_REELS_9x16.bottom;
  for (const { prodW, prodH, label } of productSizes) {
    const { product } = computeVerticalLayout({
      layoutId: 2,
      prodW,
      prodH,
      charW: 900,
      charH: 1600
    });
    assert.ok(
      product.width >= (TIKTOK_REELS_9x16.width - TIKTOK_REELS_9x16.left - TIKTOK_REELS_9x16.right) * 0.7 ||
      product.height >= safeHeight * 0.55,
      `${label}: closeup too small (${product.width}x${product.height})`
    );
    assert.ok(product.width > 620 || product.height > 620, `${label}: closeup did not grow from the previous 620px cap`);
  }
});
