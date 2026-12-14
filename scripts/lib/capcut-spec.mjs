import fs from 'node:fs';
import path from 'node:path';
import { loadCatalog, resolveTrustedSceneClip } from './footage.mjs';
import { pickProductDisplayImage } from './product-image.mjs';
import { TIKTOK_REELS_9x16, fitVerticalSubtitle, getVerticalTextOverlayRects } from './safe-zone.mjs';
import { formatPriceMentions, formatVnd } from './vnd.mjs';

const IMAGE_EXTS = new Set(['.png', '.jpg', '.jpeg', '.webp', '.bmp']);

function readJsonSafe(filePath, fallback = null) {
  try {
    if (!fs.existsSync(filePath)) return fallback;
    return JSON.parse(fs.readFileSync(filePath, 'utf8'));
  } catch {
    return fallback;
  }
}

function findFirstExisting(candidates, root) {
  for (const cand of candidates) {
    if (!cand) continue;
    const abs = path.isAbsolute(cand) ? cand : path.resolve(root, cand);
    if (fs.existsSync(abs) && fs.statSync(abs).isFile()) return abs;
  }
  return null;
}

export function defaultCapCutDraftsDir() {
  if (process.env.CAPCUT_DRAFTS_DIR && process.env.CAPCUT_DRAFTS_DIR.trim()) {
    return path.resolve(process.env.CAPCUT_DRAFTS_DIR.trim());
  }
  const localApp = process.env.LOCALAPPDATA || '';
  if (localApp) {
    return path.join(localApp, 'CapCut', 'User Data', 'Projects', 'com.lveditor.draft');
  }
  return path.join(process.env.HOME || process.env.USERPROFILE || '', 'AppData', 'Local', 'CapCut', 'User Data', 'Projects', 'com.lveditor.draft');
}

export function findKvaiPython(root = process.cwd()) {
  const candidates = [
    path.join(root, 'dung-video', '.venv', 'Scripts', 'python.exe'),
    path.join(root, 'dung-video', '.venv', 'bin', 'python')
  ];
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  return process.platform === 'win32' ? 'python' : 'python3';
}

function resolveSceneVisual(scene, campaign, campaignDir, catalog, productImg, root) {
  // 1. Ưu tiên tuyệt đối clip tự quay đã gắn đúng sản phẩm (Zero-AI-Pixel)
  const trusted = resolveTrustedSceneClip(scene, campaign, catalog, root);
  if (trusted) {
    return {
      path: trusted.absPath,
      kind: 'video',
      srcStart: Number(scene.trimStartSec ?? 0),
      trustedRealFootage: true,
      width: Number(trusted.clip?.width || 1080),
      height: Number(trusted.clip?.height || 1920),
      duration: Number(trusted.clip?.durationSec || 0) || null
    };
  }

  // 2. Clip video cảnh đã duyệt / keyframe cục bộ
  const mediaDir = path.join(campaignDir, 'media');
  const videoCand = findFirstExisting(
    [
      scene.videoPath,
      scene.clipPath,
      path.join(mediaDir, 'videos', `${scene.id}.mp4`),
      path.join(mediaDir, 'clips', `${scene.id}.mp4`)
    ],
    root
  );
  if (videoCand) {
    return {
      path: videoCand,
      kind: 'video',
      srcStart: Number(scene.trimStartSec ?? 0),
      trustedRealFootage: false,
      width: 1080,
      height: 1920,
      duration: null
    };
  }

  const imageCand = findFirstExisting(
    [
      scene.keyframePath,
      scene.imagePath,
      path.join(mediaDir, 'keyframes', `${scene.id}.png`),
      path.join(mediaDir, 'keyframes', `${scene.id}.jpg`),
      productImg?.absPath
    ],
    root
  );
  if (imageCand) {
    return {
      path: imageCand,
      kind: IMAGE_EXTS.has(path.extname(imageCand).toLowerCase()) ? 'photo' : 'video',
      srcStart: 0,
      trustedRealFootage: false,
      width: 1080,
      height: 1920,
      duration: null
    };
  }
  return null;
}

/**
 * Chuyển đổi campaign.json sang CapCutSpec v1 (9:16 vùng an toàn, giữ nguyên ảnh sản phẩm gốc,
 * định dạng giá VND, chỉ dùng tính năng Free/Pro cục bộ - 0 AI Credits).
 */
export function buildCampaignCapCutSpec({
  campaignPath,
  root = process.cwd(),
  name = ''
}) {
  const absCampaign = path.isAbsolute(campaignPath) ? campaignPath : path.resolve(root, campaignPath);
  const campaignDir = path.dirname(absCampaign);
  const campaign = readJsonSafe(absCampaign, null);
  if (!campaign) {
    throw new Error(`Không đọc được campaign.json: ${absCampaign}`);
  }

  const productPath = path.join(root, 'assets', 'products', String(campaign.productId || ''), 'product.json');
  const product = readJsonSafe(productPath, {}) || {};
  const productImg = pickProductDisplayImage(product.referenceImages || {}, root);
  const catalog = loadCatalog();
  const prices = [product.price, product.salePrice].filter(Boolean);
  const rects = getVerticalTextOverlayRects();

  const videos = [];
  const audios = [];
  const texts = [];

  const audioDir = path.join(campaignDir, 'media', 'audio');
  const fullVoicePath = findFirstExisting(
    [
      path.join(audioDir, 'voiceover-full.wav'),
      path.join(audioDir, 'voiceover-full.mp3'),
      path.join(audioDir, 'voiceover.wav'),
      path.join(audioDir, 'voiceover.mp3')
    ],
    root
  );

  let cursor = 0;
  let hasPerSceneAudio = false;
  const scenes = Array.isArray(campaign.scenes) ? campaign.scenes : [];

  for (let idx = 0; idx < scenes.length; idx++) {
    const scene = scenes[idx];
    const dur = Math.max(0.5, Number(scene.durationSec || 3));
    const outStart = Number(cursor.toFixed(3));
    const outEnd = Number((cursor + dur).toFixed(3));

    const sceneAudio = findFirstExisting(
      [
        scene.audioPath,
        path.join(audioDir, `scene-${scene.id}.wav`),
        path.join(audioDir, `scene-${scene.id}.mp3`)
      ],
      root
    );
    if (sceneAudio) {
      hasPerSceneAudio = true;
      audios.push({
        path: sceneAudio,
        out_start: outStart,
        out_end: outEnd,
        src_start: 0,
        volume: 1.0,
        fade_in_ms: 20,
        fade_out_ms: 20,
        track: 0,
        name: path.basename(sceneAudio)
      });
    }

    const visual = resolveSceneVisual(scene, campaign, campaignDir, catalog, productImg, root);
    const hasExternalVoice = Boolean(sceneAudio || fullVoicePath);
    if (visual) {
      videos.push({
        path: visual.path,
        kind: visual.kind,
        out_start: outStart,
        out_end: outEnd,
        src_start: visual.srcStart,
        src_duration: visual.duration,
        src_width: visual.width,
        src_height: visual.height,
        volume: visual.trustedRealFootage && !hasExternalVoice ? 1.0 : 0.0,
        track: 0,
        name: `${scene.id || `scene-${idx + 1}`}`
      });
    }

    // Đặt ảnh sản phẩm tách nền gốc (Zero-AI-Pixel) trên Track 1 cho cảnh không phải footage tự quay toàn khung
    if (productImg?.absPath && (!visual || (!visual.trustedRealFootage && visual.path !== productImg.absPath))) {
      videos.push({
        path: productImg.absPath,
        kind: 'photo',
        out_start: outStart,
        out_end: outEnd,
        src_start: 0,
        src_width: 1080,
        src_height: 1080,
        scale_x: 0.56,
        scale_y: 0.56,
        pos_x: 0.0,
        pos_y: -0.02,
        alpha: 1.0,
        volume: 0.0,
        track: 1,
        name: path.basename(productImg.absPath)
      });
    }

    // Phụ đề cảnh trong vùng an toàn 9:16
    const rawSub = String(scene.subtitle || scene.narration || '').trim();
    if (rawSub) {
      const formatted = formatPriceMentions(rawSub, prices);
      const fitted = fitVerticalSubtitle(formatted, 34);
      texts.push({
        text: fitted.text,
        out_start: outStart,
        out_end: outEnd,
        y_center_px: Math.round(rects.subtitleText.y + rects.subtitleText.height / 2),
        font_size: 7.2,
        color: '#FFFFFF',
        stroke_color: '#000000',
        stroke_width: 0.08,
        shadow: true,
        box_color: '#09090B',
        box_alpha: 0.76,
        track: 0,
        kind: 'subtitle'
      });
    }

    // Chữ Hook / Tiêu đề cảnh / Giá VND trong vùng an toàn trên cùng
    const rawHeadline = String(scene.onScreenText || (idx === 0 ? campaign.hook || '' : '')).trim();
    if (rawHeadline) {
      texts.push({
        text: formatPriceMentions(rawHeadline, prices),
        out_start: outStart,
        out_end: outEnd,
        y_center_px: Math.round(rects.hook.y + rects.hook.height / 2),
        font_size: 8.4,
        color: '#FFD400',
        stroke_color: '#000000',
        stroke_width: 0.09,
        shadow: true,
        box_color: '#111827',
        box_alpha: 0.72,
        track: 1,
        kind: 'text'
      });
    }

    // Cảnh cuối thêm thẻ giá VND + CTA gọn
    if (idx === scenes.length - 1 && (product.salePrice || product.price)) {
      const priceText = formatVnd(product.salePrice || product.price);
      texts.push({
        text: `${priceText} • ĐẶT NGAY`,
        out_start: outStart,
        out_end: outEnd,
        y_center_px: 1195,
        font_size: 8.0,
        color: '#FFFFFF',
        stroke_color: '#000000',
        stroke_width: 0.07,
        shadow: true,
        box_color: '#EA580C',
        box_alpha: 0.92,
        track: 2,
        kind: 'text'
      });
    }

    cursor = outEnd;
  }

  if (!hasPerSceneAudio && fullVoicePath && cursor > 0) {
    audios.push({
      path: fullVoicePath,
      out_start: 0,
      out_end: cursor,
      src_start: 0,
      volume: 1.0,
      fade_in_ms: 20,
      fade_out_ms: 40,
      track: 0,
      name: path.basename(fullVoicePath)
    });
  }

  const draftName = (name || `ChienDich - ${campaign.title || campaign.id || path.basename(campaignDir)}`).trim();
  return {
    version: 1,
    name: draftName,
    width: TIKTOK_REELS_9x16.width,
    height: TIKTOK_REELS_9x16.height,
    fps: 30.0,
    source_origin: 'campaign',
    videos,
    audios,
    texts
  };
}
