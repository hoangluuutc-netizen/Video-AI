/** TikTok/Reels 9:16 coordinate profile and approved fixed composition boxes. */
export const TIKTOK_REELS_9x16 = Object.freeze({
  width: 1080,
  height: 1920,
  top: 120,
  bottom: 480,
  left: 60,
  right: 150
});

const TEXT_RECTS = Object.freeze({
  hook: Object.freeze({ x: 60, y: 120, width: 870, height: 86 }),
  subtitle: Object.freeze({ x: 60, y: 1250, width: 870, height: 190 }),
  subtitleText: Object.freeze({ x: 84, y: 1270, width: 822, height: 160 }),
  price: Object.freeze({ x: 60, y: 1170, width: 870, height: 60 })
});

const LAYOUTS = Object.freeze([
  { character: { x: 60, y: 226, width: 460, height: 600 }, productBox: { x: 450, y: 450, width: 480, height: 700 } },
  { character: { x: 160, y: 226, width: 670, height: 700 }, productBox: { x: 245, y: 700, width: 500, height: 502 } },
  { character: { x: 60, y: 226, width: 270, height: 290 }, productBox: { x: 60, y: 352, width: 870, height: 850 } },
  { character: { x: 260, y: 226, width: 470, height: 540 }, productBox: { x: 160, y: 430, width: 670, height: 712 } }
]);

const PRODUCT_FLOAT_AMPLITUDE = 14;

export function getVerticalTextOverlayRects() {
  return {
    hook: { ...TEXT_RECTS.hook },
    hookText: { ...TEXT_RECTS.hook },
    subtitle: { ...TEXT_RECTS.subtitle },
    subtitleRule: { x: 60, y: 1250, width: 870, height: 6 },
    subtitleText: { ...TEXT_RECTS.subtitleText },
    draft: null
  };
}

function fitImageRect(sourceWidth, sourceHeight, box) {
  if (![sourceWidth, sourceHeight, box.width, box.height].every(Number.isFinite) ||
      sourceWidth <= 0 || sourceHeight <= 0 || box.width <= 0 || box.height <= 0) {
    throw new TypeError('image dimensions and bounds must be positive finite numbers');
  }
  const scale = Math.min(box.width / sourceWidth, box.height / sourceHeight);
  const width = Math.max(2, Math.floor(sourceWidth * scale / 2) * 2);
  const height = Math.max(2, Math.floor(sourceHeight * scale / 2) * 2);
  return {
    x: box.x + (box.width - width) / 2,
    y: box.y + (box.height - height) / 2,
    width,
    height
  };
}

/** Fit caption text to the fixed three-line subtitle area without overflow. */
export function fitVerticalSubtitle(text, maxCharsPerLine = 36) {
  const wrap = (value) => {
    const lines = [];
    let current = '';
    for (const word of String(value || '').trim().split(/\s+/).filter(Boolean)) {
      if (current && `${current} ${word}`.length > maxCharsPerLine) {
        lines.push(current);
        current = word;
      } else current = current ? `${current} ${word}` : word;
    }
    if (current) lines.push(current);
    return lines;
  };
  let lines = wrap(text);
  let fontSize = 34;
  if (lines.length > 3) fontSize = 30;
  if (lines.length > 3) {
    lines = lines.slice(0, 3);
    let last = lines[2];
    while (last && wrap(`${lines.slice(0, 2).join(' ')} ${last}…`).length > 3) last = last.slice(0, -1).trimEnd();
    lines[2] = `${last.replace(/[.,;:!?…]+$/, '').trimEnd()}…`;
  }
  return { text: lines.join('\n'), fontSize, lineCount: lines.length };
}

/** Pure 9:16 layout using the four approved, fixed rectangles. */
export function computeVerticalLayout({ layoutId, prodW, prodH, charW, charH }) {
  const layoutIndex = typeof layoutId === 'string' ? Number(layoutId.replace(/^layout-/, '')) : layoutId;
  if (!Number.isInteger(layoutIndex) || layoutIndex < 0 || layoutIndex > 3) {
    throw new RangeError('layoutId must be 0, 1, 2, 3, or layout-0 through layout-3');
  }
  const { character, productBox } = LAYOUTS[layoutIndex];
  const product = fitImageRect(prodW, prodH, productBox);
  return {
    ...getVerticalTextOverlayRects(),
    product: { ...product, motionY: PRODUCT_FLOAT_AMPLITUDE },
    productBox: { ...productBox },
    character: { ...character },
    price: layoutIndex === 3 ? { ...TEXT_RECTS.price } : null
  };
}

/** Preserve the existing portrait crop and Ken Burns motion for the character. */
export function buildVerticalLayerFilters({ product, character, layoutIndex, totalFrames, fps }) {
  const zoom = [
    { increment: '0.0007', maximum: '1.08' },
    { increment: '0.0007', maximum: '1.09' },
    { increment: '0.0006', maximum: '1.07' },
    { increment: '0.0005', maximum: '1.06' }
  ][layoutIndex];
  if (!zoom) throw new RangeError('layoutIndex must be 0, 1, 2, or 3');

  const productFilter = `format=rgba,scale=${product.width}:${product.height}:force_original_aspect_ratio=decrease:force_divisible_by=2`;
  const characterFilter =
    `crop=iw*0.86:ih*0.72:iw*0.07:ih*0.04,` +
    `scale=${character.width}:${character.height}:force_original_aspect_ratio=increase,` +
    `crop=${character.width}:${character.height},` +
    `zoompan=z='min(zoom+${zoom.increment},${zoom.maximum})':d=${totalFrames}:` +
    `x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':` +
    `s=${character.width}x${character.height}:fps=${fps},format=rgba`;
  return { productFilter, characterFilter };
}

function safeBounds(profile) {
  return { left: profile.left, top: profile.top, right: profile.width - profile.right, bottom: profile.height - profile.bottom };
}

function isValidRect(rect) {
  return rect && Number.isFinite(rect.x) && Number.isFinite(rect.y) &&
    Number.isFinite(rect.width) && Number.isFinite(rect.height) && rect.width >= 0 && rect.height >= 0;
}

export function isInsideSafeZone(rect, profile = TIKTOK_REELS_9x16) {
  if (!isValidRect(rect)) return false;
  const bounds = safeBounds(profile);
  return rect.x >= bounds.left && rect.y >= bounds.top &&
    rect.x + rect.width <= bounds.right && rect.y + rect.height <= bounds.bottom;
}

export function fitRectIntoSafeZone(rect, profile = TIKTOK_REELS_9x16) {
  if (!isValidRect(rect)) throw new TypeError('rect must have finite x, y, width, and height');
  const bounds = safeBounds(profile);
  const width = Math.min(rect.width, bounds.right - bounds.left);
  const height = Math.min(rect.height, bounds.bottom - bounds.top);
  const x = Math.min(Math.max(rect.x, bounds.left), bounds.right - width);
  const y = Math.min(Math.max(rect.y, bounds.top), bounds.bottom - height);
  return { x, y, width, height };
}
