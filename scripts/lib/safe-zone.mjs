/**
 * Conservative TikTok/Reels safe-zone profile for 1080×1920 video.
 * The ranges summarized in docs/toi-uu/VONG_1.md (P2) vary by source:
 * Adkit (https://adkit.so/tools/safe-zones/tiktok), Socialync
 * (https://www.socialync.io/tools/safe-zones/tiktok), House of Marketers
 * (https://www.houseofmarketers.com/guide-to-safe-zones-tiktok-facebook-instagram-stories),
 * and Emplifi (https://emplifi.io/resources/blog/tiktok-ad-specs). These wider
 * clearances account for captions, account details, and the right-side action rail.
 */
export const TIKTOK_REELS_9x16 = Object.freeze({
  width: 1080,
  height: 1920,
  top: 120,
  bottom: 480,
  left: 60,
  right: 150
});

const HOOK_PANEL_HEIGHT = 86;
const SUBTITLE_PANEL_HEIGHT = 245;
const SUBTITLE_PANEL_GAP = 12;
const DRAFT_BADGE_HEIGHT = 82;
const SUBTITLE_TEXT_TOP_INSET = 32;
const SUBTITLE_TEXT_HEIGHT = 205;
const PRODUCT_MAX_WIDTH = 790;
const PRODUCT_MAX_HEIGHT = 620;
const CLOSEUP_PRODUCT_MAX_HEIGHT = 760;
const PRODUCT_FLOAT_AMPLITUDE = 14;

export function getVerticalTextOverlayRects(profile = TIKTOK_REELS_9x16) {
  const safeRight = profile.width - profile.right;
  const safeBottom = profile.height - profile.bottom;
  const contentWidth = safeRight - profile.left;
  const draft = {
    x: profile.left,
    y: safeBottom - DRAFT_BADGE_HEIGHT,
    width: contentWidth,
    height: DRAFT_BADGE_HEIGHT
  };
  const subtitle = {
    x: profile.left,
    y: draft.y - SUBTITLE_PANEL_GAP - SUBTITLE_PANEL_HEIGHT,
    width: contentWidth,
    height: SUBTITLE_PANEL_HEIGHT
  };

  return {
    hook: { x: profile.left, y: profile.top, width: contentWidth, height: HOOK_PANEL_HEIGHT },
    hookText: { x: profile.left, y: profile.top, width: contentWidth, height: HOOK_PANEL_HEIGHT },
    subtitle,
    subtitleRule: { x: subtitle.x, y: subtitle.y, width: subtitle.width, height: 6 },
    subtitleText: {
      x: profile.left,
      y: subtitle.y + SUBTITLE_TEXT_TOP_INSET,
      width: contentWidth,
      height: SUBTITLE_TEXT_HEIGHT
    },
    draft
  };
}

function fitImageRect(sourceWidth, sourceHeight, maxWidth, maxHeight) {
  if (![sourceWidth, sourceHeight, maxWidth, maxHeight].every(Number.isFinite) ||
      sourceWidth <= 0 || sourceHeight <= 0 || maxWidth <= 0 || maxHeight <= 0) {
    throw new TypeError('image dimensions and bounds must be positive finite numbers');
  }
  const scale = Math.min(maxWidth / sourceWidth, maxHeight / sourceHeight);
  // FFmpeg's force_divisible_by=2 rounds each output side down to an even pixel.
  return {
    width: Math.max(2, Math.floor(sourceWidth * scale / 2) * 2),
    height: Math.max(2, Math.floor(sourceHeight * scale / 2) * 2)
  };
}

/** Pure 9:16 layout for product and character layers plus every text block. */
export function computeVerticalLayout({ layoutId, prodW, prodH, charW, charH, profile = TIKTOK_REELS_9x16 }) {
  const layoutIndex = typeof layoutId === 'string' ? Number(layoutId.replace(/^layout-/, '')) : layoutId;
  if (!Number.isInteger(layoutIndex) || layoutIndex < 0 || layoutIndex > 3) {
    throw new RangeError('layoutId must be 0, 1, 2, 3, or layout-0 through layout-3');
  }
  const safeRight = profile.width - profile.right;
  const contentWidth = safeRight - profile.left;
  const productSize = fitImageRect(
    prodW,
    prodH,
    PRODUCT_MAX_WIDTH,
    layoutIndex === 2 ? CLOSEUP_PRODUCT_MAX_HEIGHT : PRODUCT_MAX_HEIGHT
  );
  const characterBounds = [
    { width: 410, height: 850 },
    { width: 360, height: 850 },
    { width: 360, height: 740 },
    { width: 410, height: 850 }
  ][layoutIndex];
  const characterSize = fitImageRect(charW, charH, characterBounds.width, characterBounds.height);
  const productY = layoutIndex === 2 ? 300 : 320;
  const productX = [
    profile.left + (contentWidth - productSize.width) / 2,
    safeRight - productSize.width,
    profile.left,
    profile.left + (contentWidth - productSize.width) / 2
  ][layoutIndex];
  const characterX = [
    profile.left,
    profile.left,
    safeRight - characterSize.width,
    safeRight - characterSize.width
  ][layoutIndex];
  const text = getVerticalTextOverlayRects(profile);

  return {
    ...text,
    product: { x: productX, y: productY, ...productSize, motionY: PRODUCT_FLOAT_AMPLITUDE },
    character: { x: characterX, y: 215, ...characterSize },
    price: layoutIndex === 3 ? { ...text.hook } : null
  };
}

/** Filters for the original product layer and the restored animated character layer. */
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
  return {
    left: profile.left,
    top: profile.top,
    right: profile.width - profile.right,
    bottom: profile.height - profile.bottom
  };
}

function isValidRect(rect) {
  return rect &&
    Number.isFinite(rect.x) && Number.isFinite(rect.y) &&
    Number.isFinite(rect.width) && Number.isFinite(rect.height) &&
    rect.width >= 0 && rect.height >= 0;
}

export function isInsideSafeZone(rect, profile = TIKTOK_REELS_9x16) {
  if (!isValidRect(rect)) return false;
  const bounds = safeBounds(profile);
  return rect.x >= bounds.left && rect.y >= bounds.top &&
    rect.x + rect.width <= bounds.right &&
    rect.y + rect.height <= bounds.bottom;
}

export function fitRectIntoSafeZone(rect, profile = TIKTOK_REELS_9x16) {
  if (!isValidRect(rect)) throw new TypeError('rect must have finite x, y, width, and height');
  const bounds = safeBounds(profile);
  const maxWidth = bounds.right - bounds.left;
  const maxHeight = bounds.bottom - bounds.top;
  const width = Math.min(rect.width, maxWidth);
  const height = Math.min(rect.height, maxHeight);
  const x = Math.min(Math.max(rect.x, bounds.left), bounds.right - width);
  const y = Math.min(Math.max(rect.y, bounds.top), bounds.bottom - height);
  return { x, y, width, height };
}
