import test from 'node:test';
import assert from 'node:assert/strict';
import {
  TIKTOK_REELS_9x16,
  fitRectIntoSafeZone,
  isInsideSafeZone,
  getVerticalTextOverlayRects,
  computeVerticalLayout,
  buildVerticalLayerFilters,
  fitVerticalSubtitle
} from '../lib/safe-zone.mjs';

const approved = [
  { character: { x: 60, y: 226, width: 460, height: 600 }, productBox: { x: 450, y: 450, width: 480, height: 700 } },
  { character: { x: 160, y: 226, width: 670, height: 700 }, productBox: { x: 245, y: 700, width: 500, height: 502 } },
  { character: { x: 60, y: 226, width: 270, height: 290 }, productBox: { x: 60, y: 352, width: 870, height: 850 } },
  { character: { x: 260, y: 226, width: 470, height: 540 }, productBox: { x: 160, y: 430, width: 670, height: 712 } }
];
const productSizes = [
  { prodW: 1000, prodH: 1000, label: '1:1' },
  { prodW: 900, prodH: 1600, label: '9:16' },
  { prodW: 1600, prodH: 900, label: '16:9' }
];
const overlap = (a, b) => a.x < b.x + b.width && a.x + a.width > b.x &&
  a.y < b.y + b.height && a.y + a.height > b.y;
const verticalMotion = (rect, margin) => ({ x: rect.x, y: rect.y - margin, width: rect.width, height: rect.height + margin * 2 });

test('1 — computeVerticalLayout khớp bảng tọa độ cố định và căn giữa ảnh sản phẩm trong ô', () => {
  for (let layoutId = 0; layoutId < approved.length; layoutId++) {
    for (const { prodW, prodH } of productSizes) {
      const result = computeVerticalLayout({ layoutId, prodW, prodH, charW: 900, charH: 1600 });
      const { character, productBox } = approved[layoutId];
      assert.deepEqual(result.character, character, `character layout ${layoutId}`);
      assert.deepEqual(result.productBox, productBox, `product box layout ${layoutId}`);
      assert.ok(Math.abs((result.product.x + result.product.width / 2) - (productBox.x + productBox.width / 2)) <= 1);
      assert.ok(Math.abs((result.product.y + result.product.height / 2) - (productBox.y + productBox.height / 2)) <= 1);
      assert.ok(result.product.width <= productBox.width && result.product.height <= productBox.height);
      assert.ok(Math.abs(result.product.width / result.product.height - prodW / prodH) < 0.01);
    }
  }
  const text = getVerticalTextOverlayRects();
  assert.deepEqual(text.hook, { x: 60, y: 120, width: 870, height: 86 });
  assert.deepEqual(text.subtitle, { x: 60, y: 1250, width: 870, height: 190 });
  assert.deepEqual(text.subtitleRule, { x: 60, y: 1250, width: 870, height: 6 });
  assert.deepEqual(computeVerticalLayout({ layoutId: 3, prodW: 1, prodH: 1, charW: 1, charH: 1 }).price,
    { x: 60, y: 1170, width: 870, height: 60 });
  assert.equal(computeVerticalLayout({ layoutId: 2, prodW: 1, prodH: 1, charW: 1, charH: 1 }).price, null);
});

test('2 — mọi tỷ lệ sản phẩm và bố cục cùng đạt safe-zone, tách chữ, mặt người và khoảng chuyển động', () => {
  const textRects = getVerticalTextOverlayRects();
  const safeWidth = TIKTOK_REELS_9x16.width - TIKTOK_REELS_9x16.left - TIKTOK_REELS_9x16.right;
  for (const { prodW, prodH, label } of productSizes) {
    for (let layoutId = 0; layoutId < approved.length; layoutId++) {
      const { product, character, hook, subtitle, price } = computeVerticalLayout({ layoutId, prodW, prodH, charW: 900, charH: 1600 });
      const productMotion = verticalMotion(product, 14);
      const textBlocks = [hook, subtitle, ...(price ? [price] : [])];
      for (const [i, rect] of textBlocks.entries()) {
        assert.ok(isInsideSafeZone(rect), `${label}/layout-${layoutId}: text outside safe-zone`);
        assert.equal(overlap(rect, character), false, `${label}/layout-${layoutId}: text intersects character`);
        assert.equal(overlap(rect, productMotion), false, `${label}/layout-${layoutId}: text intersects product`);
        for (const other of textBlocks.slice(i + 1)) assert.equal(overlap(rect, other), false, `${label}/layout-${layoutId}: text blocks overlap`);
      }
      assert.ok(isInsideSafeZone(character), `${label}/layout-${layoutId}: character outside safe-zone`);
      assert.ok(isInsideSafeZone(productMotion), `${label}/layout-${layoutId}: product motion outside safe-zone`);
      const face = { ...character, height: character.height * 0.35 };
      assert.equal(overlap(productMotion, face), false, `${label}/layout-${layoutId}: product covers face`);
      assert.ok(isInsideSafeZone(textRects.subtitleRule));
      if (layoutId === 2) assert.ok(approved[layoutId].productBox.width >= safeWidth * 0.7);
    }
  }
  assert.deepEqual(TIKTOK_REELS_9x16, { width: 1080, height: 1920, top: 120, bottom: 480, left: 60, right: 150 });
  assert.deepEqual(fitRectIntoSafeZone({ x: -20, y: 2000, width: 1200, height: 2000 }), { x: 60, y: 120, width: 870, height: 1320 });
});

test('3 — mọi filter giữ Ken Burns cho nhân vật và ảnh sản phẩm không có crop', () => {
  for (let layoutIndex = 0; layoutIndex < 4; layoutIndex++) {
    const layout = computeVerticalLayout({ layoutId: layoutIndex, prodW: 1000, prodH: 1000, charW: 900, charH: 1600 });
    const { productFilter, characterFilter } = buildVerticalLayerFilters({ product: layout.product, character: layout.character, layoutIndex, totalFrames: 90, fps: 30 });
    assert.match(characterFilter, /crop=iw\*0\.86:ih\*0\.72:iw\*0\.07:ih\*0\.04/);
    assert.match(characterFilter, /force_original_aspect_ratio=increase,crop=/);
    assert.match(characterFilter, /zoompan=z='min\(zoom\+/);
    assert.ok(characterFilter.includes(`s=${layout.character.width}x${layout.character.height}:fps=30`));
    assert.match(productFilter, /force_original_aspect_ratio=decrease/);
    assert.doesNotMatch(productFilter, /(?:^|,)crop=/);
  }
});

test('4 — phụ đề tự giảm cỡ chữ rồi cắt có dấu ba chấm để vừa tối đa ba dòng', () => {
  const threeLines = fitVerticalSubtitle(Array.from({ length: 50 }, () => 'từ').join(' '));
  assert.equal(threeLines.fontSize, 30);
  assert.ok(threeLines.lineCount <= 3);
  const overlong = fitVerticalSubtitle(Array.from({ length: 120 }, (_, i) => `từ${i}`).join(' '));
  assert.equal(overlong.fontSize, 30);
  assert.equal(overlong.lineCount, 3);
  assert.ok(overlong.text.endsWith('…'));
  assert.ok(overlong.text.split('\n').every((line) => line.length <= 36));
});
