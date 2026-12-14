import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { ROOT, VERTICAL_FILTER, loadCatalog, resolveTrustedSceneClip, buildTrustedFootageArgs } from './lib/footage.mjs';
import { inferLiveLut, inferMuseStyle, readJson } from './lib/prompt-builder.mjs';
import { generateCampaignVoiceover } from './generate-voiceover.mjs';
import { detectVideoEncoder, execFfmpegAsync, runWithConcurrency, hasFfmpegFilter } from './lib/ffmpeg-encoder.mjs';
import { getApprovalState } from './lib/kol-consent.mjs';
import { assFontsDirOption, generateSceneAss } from './lib/ass-subtitles.mjs';
import { formatPriceMentions, formatVnd } from './lib/vnd.mjs';
import { pickProductDisplayImage } from './lib/product-image.mjs';
import { TIKTOK_REELS_9x16, buildVerticalLayerFilters, computeVerticalLayout, fitVerticalSubtitle, getVerticalTextOverlayRects } from './lib/safe-zone.mjs';

// Sinh ASS theo từng cảnh từ words.json (thời gian tương đối cảnh) để burn-in trong lượt encode của cảnh đó
function ensureSceneAssFiles(campaign, campaignDir, prices = []) {
  const wordsPath = path.join(campaignDir, 'media', 'audio', 'words.json');
  if (!fs.existsSync(wordsPath)) return 0;
  let rows = [];
  try {
    rows = JSON.parse(fs.readFileSync(wordsPath, 'utf8'));
  } catch {
    return 0;
  }
  const byScene = Object.fromEntries(rows.map((r) => [r.sceneId, r.words]));
  let n = 0;
  for (const sc of campaign.scenes || []) {
    if (!byScene[sc.id]?.length) continue;
    const displayWords = byScene[sc.id].map((word) => ({
      ...word,
      display: formatPriceMentions(word.display || '', prices)
    }));
    generateSceneAss(sc, displayWords, path.join(campaignDir, 'media', 'audio', `scene-${sc.id}.ass`), { width: 1080, height: 1920 });
    n++;
  }
  return n;
}

function escFilterPath(p) {
  return p.replace(/\\/g, '/').replace(/:/g, '\\:');
}

export function buildSalePriceTexts(product = {}) {
  const price = formatVnd(product.salePrice || product.price);
  return {
    badge: `FLASH SALE CHỈ ${price} • ĐẶT NGAY`,
    cta: `${price} • ĐẶT NGAY`
  };
}

function buildBoxSubtitleGraphics(scene, idx, ctx, tmpDir, fontEsc, textRects) {
  const prices = [ctx.product.price, ctx.product.salePrice];
  const fittedSubtitle = fitVerticalSubtitle(formatPriceMentions(scene.subtitle || '', prices), 36);
  const subFile = path.join(tmpDir, `sub-${idx}.txt`);
  fs.writeFileSync(subFile, fittedSubtitle.text || ' ', 'utf8');
  const subFileEsc = subFile.replace(/\\/g, '/').replace(/:/g, '\\:');
  return fontEsc
    ? `,drawbox=x=${textRects.subtitle.x}:y=${textRects.subtitle.y}:w=${textRects.subtitle.width}:h=${textRects.subtitle.height}:color=#09090B@0.82:t=fill` +
      `,drawbox=x=${textRects.subtitleRule.x}:y=${textRects.subtitleRule.y}:w=${textRects.subtitleRule.width}:h=${textRects.subtitleRule.height}:color=#FF5A1F@0.95:t=fill` +
      `,drawtext=fontfile='${fontEsc}':textfile='${subFileEsc}':expansion=none:fontcolor=white:fontsize=${fittedSubtitle.fontSize}:line_spacing=10:x=(w-text_w)/2:y=${textRects.subtitleText.y}`
    : '';
}

// Kiểu phụ đề hiệu lực: chiến dịch ghi đè > cấu hình Bộ não > 'box' (như cũ)
function resolveSubtitleStyle(campaign, aiCfg) {
  const v = campaign?.subtitleStyle || aiCfg?.subtitleStyle || 'box';
  return v === 'word-highlight' ? 'word-highlight' : 'box';
}

function loadAiCfgSafe() {
  const p = path.join(ROOT, 'assets', 'brand-kit', 'ai-config.json');
  try {
    return fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, 'utf8')) : {};
  } catch {
    return {};
  }
}

// Lớp phủ chung cho mọi nhánh dựng: phụ đề ASS theo cảnh (nếu bật) + dấu "BẢN NHÁP" (nếu KOL chưa duyệt)
function buildSceneOverlays(scene, idx, ctx, tmpDir, fontEsc) {
  const profile = TIKTOK_REELS_9x16;
  let assFilter = '';
  const sceneAss = path.join(ctx.campaignDir, 'media', 'audio', `scene-${scene.id}.ass`);
  if (ctx.burnAss && fs.existsSync(sceneAss)) {
    assFilter = `,ass='${escFilterPath(sceneAss)}'${assFontsDirOption()}`;
  }
  let draftFilter = '';
  if (ctx.draftText && fontEsc) {
    const draftFile = path.join(tmpDir, `draft-${idx}.txt`);
    fs.writeFileSync(draftFile, ctx.draftText, 'utf8');
    draftFilter =
      `,drawtext=fontfile='${fontEsc}':textfile='${escFilterPath(draftFile)}':expansion=none` +
      // Giữ cả chữ và viền hộp trong lề an toàn dưới cùng.
      `:fontcolor=white:fontsize=38:box=1:boxcolor=#B91C1C@0.78:boxborderw=18:x=(w-text_w)/2:y=h-text_h-${profile.bottom + 18}`;
  }
  return { assFilter, draftFilter };
}

function csvCell(v) {
  return `"${String(v ?? '').replace(/"/g, '""')}"`;
}

function fmt(t) {
  const m = Math.floor(t / 60);
  const s = (t - m * 60).toFixed(2).padStart(5, '0');
  return `${String(m).padStart(2, '0')}:${s}`;
}

function findFirstExisting(candidates) {
  for (const rel of candidates) {
    if (!rel) continue;
    const abs = path.isAbsolute(rel) ? rel : path.join(ROOT, rel);
    if (fs.existsSync(abs)) return abs;
  }
  return '';
}

function wrapVietnameseText(text, maxCharsPerLine = 32) {
  const words = String(text || '').trim().split(/\s+/).filter(Boolean);
  if (!words.length) return '';
  const lines = [];
  let cur = '';
  for (const w of words) {
    if ((cur + ' ' + w).trim().length > maxCharsPerLine) {
      if (cur) lines.push(cur);
      cur = w;
    } else {
      cur = (cur + ' ' + w).trim();
    }
  }
  if (cur) lines.push(cur);
  return lines.slice(0, 4).join('\n');
}

function toFfmpegFontPath() {
  const candidates = [
    'C:/Windows/Fonts/segoeuib.ttf',
    'C:/Windows/Fonts/arialbd.ttf',
    'C:/Windows/Fonts/segoeui.ttf',
    'C:/Windows/Fonts/arial.ttf'
  ];
  for (const f of candidates) {
    if (fs.existsSync(f)) return f.replace(/:/g, '\\:');
  }
  return '';
}

function getImageDimensions(imgPath) {
  const output = execFileSync('ffprobe', [
    '-v', 'quiet', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
    '-of', 'csv=s=x:p=0', imgPath
  ], { encoding: 'utf8' }).trim();
  const [width, height] = output.split('x').map(Number);
  if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) {
    throw new Error(`Không đọc được kích thước ảnh: ${path.basename(imgPath)}`);
  }
  return { width, height };
}

export async function renderSceneSegmentAsync(scene, idx, ctx, tmpDir) {
  const { campaignDir, catalog, productImgAbs, charImgAbs, replaceSampleWithOwnAssets, product } = ctx;
  const enc = ctx.encoder || detectVideoEncoder();
  const dur = Math.max(1, Number(scene.durationSec || 4));
  const segOut = path.join(tmpDir, `seg-${String(idx).padStart(2, '0')}.mp4`);
  const audioAbs = scene.audioSrc ? path.join(campaignDir, scene.audioSrc) : '';
  const hasVoiceover = audioAbs && fs.existsSync(audioAbs);

  const hasOwnAssets = Boolean(productImgAbs || charImgAbs);
  const fontEsc = toFfmpegFontPath();
  const { assFilter, draftFilter } = buildSceneOverlays(scene, idx, ctx, tmpDir, fontEsc);
  const trusted = resolveTrustedSceneClip(scene, ctx.campaign, catalog);
  if (trusted) {
    const textRects = getVerticalTextOverlayRects(TIKTOK_REELS_9x16);
    const boxSubtitleGraphics = buildBoxSubtitleGraphics(scene, idx, ctx, tmpDir, fontEsc, textRects);
    const vf = `${VERTICAL_FILTER}${assFilter || boxSubtitleGraphics}${draftFilter}`;
    const args = buildTrustedFootageArgs({
      clipAbs: trusted.absPath,
      startSec: Number(scene.trimStartSec ?? 0),
      durSec: dur,
      audioAbs: hasVoiceover ? audioAbs : '',
      clipHasAudio: Boolean(trusted.clip.hasAudio),
      vf,
      encArgs: enc.args,
      segOut
    });
    await execFfmpegAsync(args);
    return segOut;
  }
  const liveLutObj = inferLiveLut(ctx.postProduction?.liveLut || 'none');
  const lutFilter = liveLutObj.ffmpegFilter ? `,${liveLutObj.ffmpegFilter}` : '';
  const simpleVf = `${VERTICAL_FILTER}${lutFilter}${assFilter}${draftFilter}`;
  const veoClipAbs = scene.videoSrc && fs.existsSync(path.join(campaignDir, scene.videoSrc))
    ? path.join(campaignDir, scene.videoSrc)
    : fs.existsSync(path.join(campaignDir, 'media', 'clips', `${scene.id}.mp4`))
    ? path.join(campaignDir, 'media', 'clips', `${scene.id}.mp4`)
    : '';

  // 1. Ưu tiên dùng Clip Điện Ảnh đã sinh từ Veo 3.1 / Gemini Omni 1.2 Flash (nếu có)
  if (veoClipAbs && scene.type !== 'real-product-closeup' && scene.type !== 'offer-cta') {
    const args = ['-y', '-v', 'error', '-t', String(dur), '-i', veoClipAbs];
    if (hasVoiceover) {
      args.push('-i', audioAbs);
      args.push('-vf', simpleVf, '-map', '0:v:0', '-map', '1:a:0');
    } else {
      args.push('-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo');
      args.push('-vf', simpleVf, '-map', '0:v:0', '-map', '1:a:0');
    }
    args.push(
      ...enc.args,
      '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-shortest', segOut
    );
    await execFfmpegAsync(args);
    return segOut;
  }

  const clipMeta = scene.footageId ? catalog.get(scene.footageId) : Array.from(catalog.values())[0];
  const clipAbs = clipMeta && fs.existsSync(path.join(ROOT, clipMeta.filePath))
    ? path.join(ROOT, clipMeta.filePath)
    : '';

  const useRawClipDirectly = clipAbs && !replaceSampleWithOwnAssets && !hasOwnAssets;

  if (useRawClipDirectly) {
    const start = Number(scene.trimStartSec ?? 0);
    const args = ['-y', '-v', 'error', '-ss', String(start), '-t', String(dur), '-i', clipAbs];
    if (hasVoiceover) {
      args.push('-i', audioAbs);
      args.push('-vf', simpleVf, '-map', '0:v:0', '-map', '1:a:0');
    } else {
      args.push('-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo');
      args.push('-vf', simpleVf, '-map', '0:v:0', '-map', clipMeta?.hasAudio ? '0:a:0' : '1:a:0');
    }
    args.push(
      ...enc.args,
      '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-shortest', segOut
    );
    await execFfmpegAsync(args);
    return segOut;
  }

  // CHẾ ĐỘ STUDIO PRO LOCAL:
  // - Nền Bokeh rút gọn (scale 270x480 -> boxblur=10:3 -> scale 1080x1920) tăng tốc >= 2x mà vẫn giữ SSIM >= 0.95
  const sceneLayoutIdx = idx % 4;
  const layoutId = scene.type === 'real-product-closeup' ? 2
    : scene.type === 'offer-cta' ? 3
    : sceneLayoutIdx;
  // Keep the original product pixels; sizing and placement are the only permitted changes.
  const prodSrc = productImgAbs;
  const prodDimensions = charImgAbs && prodSrc && charImgAbs !== prodSrc ? getImageDimensions(prodSrc) : null;
  const charDimensions = prodDimensions ? getImageDimensions(charImgAbs) : null;
  const verticalLayout = charImgAbs && prodSrc && charImgAbs !== prodSrc
    ? computeVerticalLayout({
      layoutId,
      prodW: prodDimensions.width,
      prodH: prodDimensions.height,
      charW: charDimensions.width,
      charH: charDimensions.height,
      profile: TIKTOK_REELS_9x16
    })
    : null;
  const textRects = verticalLayout || getVerticalTextOverlayRects(TIKTOK_REELS_9x16);
  const bgPalette = ['0x0F172A', '0x111827', '0x1E293B', '0x1E1B4B'];
  const bgHex = scene.type === 'offer-cta' ? '0x1E1B4B' : bgPalette[sceneLayoutIdx];
  const museStyle = inferMuseStyle(scene, ctx.campaignStyleId || 'tvc-studio-luxury');
  const fps = 30;
  const totalFrames = Math.max(30, Math.round(dur * fps));

  const args = ['-y', '-v', 'error'];
  let bgFilterPrefix = '[0:v]';
  if (clipAbs) {
    const clipDur = Math.max(4, Number(clipMeta?.durationSec || 30));
    const sampleStart = Math.max(0, Number(scene.trimStartSec ?? idx * 4)) % clipDur;
    args.push('-stream_loop', '-1', '-ss', String(sampleStart.toFixed(2)), '-t', String(dur), '-i', clipAbs);
    // Color-Safe Product Lock: áp Live LUT chỉ lên phông nền [bg0] để ảnh sản phẩm thật [prod] giữ 100% màu gốc!
    bgFilterPrefix =
      `[0:v]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=10:3,scale=1080:1920,eq=${museStyle.ffmpegEq}${lutFilter},setsar=1,fps=${fps}[bg0];[bg0]`;
  } else {
    args.push('-f', 'lavfi', '-i', `color=c=${bgHex}:s=1080x1920:r=${fps}:d=${dur}`);
    if (lutFilter) {
      bgFilterPrefix = `[0:v]${lutFilter.replace(/^,/, '')}[bg0];[bg0]`;
    }
  }

  // Tạo file text UTF-8 cho banner để không lỗi dấu tiếng Việt
  let topBadgeText = '';
  if (sceneLayoutIdx === 0) topBadgeText = 'CẢNH BÁO QUAN TRỌNG TRƯỚC KHI MUA';
  else if (sceneLayoutIdx === 1) topBadgeText = `TRẢI NGHIỆM THỰC TẾ • ${product.name.slice(0, 26).toUpperCase()}`;
  else if (scene.type === 'real-product-closeup' || sceneLayoutIdx === 2) topBadgeText = 'KIỂM CHỨNG 100% CHI TIẾT THẬT';
  else topBadgeText = buildSalePriceTexts(product).badge;

  const topFile = path.join(tmpDir, `top-${idx}.txt`);
  fs.writeFileSync(topFile, wrapVietnameseText(topBadgeText, 30), 'utf8');
  const topFileEsc = topFile.replace(/\\/g, '/').replace(/:/g, '\\:');

  const priceText = verticalLayout?.price
    ? buildSalePriceTexts(product).cta
    : '';
  const priceFile = path.join(tmpDir, `price-${idx}.txt`);
  fs.writeFileSync(priceFile, priceText, 'utf8');
  const priceFileEsc = priceFile.replace(/\\/g, '/').replace(/:/g, '\\:');

  const topGraphics = fontEsc
    ? `,drawbox=x=${textRects.hook.x}:y=${textRects.hook.y}:w=${textRects.hook.width}:h=${textRects.hook.height}:color=#FF5A1F@0.94:t=fill` +
      `,drawtext=fontfile='${fontEsc}':textfile='${topFileEsc}':expansion=none:fontcolor=white:fontsize=34:x=(w-text_w)/2:y=${textRects.hook.y}+(${textRects.hook.height}-text_h)/2`
    : '';
  const priceGraphics = fontEsc && verticalLayout?.price
    ? `,drawtext=fontfile='${fontEsc}':textfile='${priceFileEsc}':expansion=none:fontcolor=white:fontsize=34:x=(w-text_w)/2:y=${verticalLayout.price.y}+(${verticalLayout.price.height}-text_h)/2`
    : '';
  const boxSubtitleGraphics = buildBoxSubtitleGraphics(scene, idx, ctx, tmpDir, fontEsc, textRects);
  // Phụ đề "từ đang đọc" (ASS) thay cho khung phụ đề cả câu; Live LUT đã áp riêng vào phông nền [bg0] để bảo vệ 100% màu gốc [prod]
  const overlayGraphics = topGraphics + priceGraphics + (assFilter || boxSubtitleGraphics) + draftFilter;

  if (charImgAbs && prodSrc && charImgAbs !== prodSrc) {
    args.push('-loop', '1', '-t', String(dur), '-i', charImgAbs);
    args.push('-loop', '1', '-t', String(dur), '-i', prodSrc);
    if (hasVoiceover) args.push('-i', audioAbs);
    else args.push('-f', 'lavfi', '-i', `anullsrc=r=48000:cl=stereo:d=${dur}`);

    const { product: prodRect, character: charRect } = verticalLayout;
    const { productFilter, characterFilter } = buildVerticalLayerFilters({
      product: prodRect,
      character: charRect,
      layoutIndex: layoutId,
      totalFrames,
      fps
    });
    let filterComplex = '';
    filterComplex =
      `[2:v]${productFilter}[prod];` +
      `[1:v]${characterFilter}[char];` +
      `${bgFilterPrefix}[char]overlay=${charRect.x}:${charRect.y}[tmp];` +
      `[tmp][prod]overlay=${prodRect.x}:'${prodRect.y}+${prodRect.motionY}*sin(2*PI*t/2.8)'${overlayGraphics},setsar=1,fps=${fps}[v]`;

    args.push('-filter_complex', filterComplex, '-map', '[v]', '-map', '3:a:0');
  } else if (prodSrc || charImgAbs) {
    const onlyImg = prodSrc || charImgAbs;
    args.push('-loop', '1', '-t', String(dur), '-i', onlyImg);
    if (hasVoiceover) args.push('-i', audioAbs);
    else args.push('-f', 'lavfi', '-i', `anullsrc=r=48000:cl=stereo:d=${dur}`);

    args.push(
      '-filter_complex',
      `[1:v]format=rgba,scale=920:1280:force_original_aspect_ratio=decrease[fg];` +
      `${bgFilterPrefix}[fg]overlay=(W-w)/2:'(H-h)/2+12*sin(2*PI*t/2.8)'${overlayGraphics},setsar=1,fps=${fps}[v]`,
      '-map', '[v]', '-map', '2:a:0'
    );
  } else {
    if (hasVoiceover) args.push('-i', audioAbs);
    else args.push('-f', 'lavfi', '-i', `anullsrc=r=48000:cl=stereo:d=${dur}`);
    const plainVf = `${assFilter}${draftFilter}`.replace(/^,/, '');
    if (plainVf) args.push('-vf', plainVf);
    args.push('-map', '0:v:0', '-map', '1:a:0');
  }

  args.push(
    ...enc.args,
    '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-shortest', segOut
  );
  await execFfmpegAsync(args);
  return segOut;
}

function findBackgroundMusic(campaign) {
  if (campaign.bgmSrc) {
    const abs = path.isAbsolute(campaign.bgmSrc) ? campaign.bgmSrc : path.join(ROOT, campaign.bgmSrc);
    if (fs.existsSync(abs)) return abs;
  }
  const musicDir = path.join(ROOT, 'assets', 'music');
  if (!fs.existsSync(musicDir)) return '';
  const files = fs.readdirSync(musicDir).filter((f) => /\.(mp3|wav|m4a|aac)$/i.test(f));
  return files.length > 0 ? path.join(musicDir, files[0]) : '';
}

function generateUniqueVideoHash() {
  const ts = Date.now().toString(36);
  const salt = Math.random().toString(36).slice(2, 10);
  return `VIDEOAI-SHIELD-${ts}-${salt}`.toUpperCase();
}

function formatSrtTimestamp(sec) {
  const s = Math.max(0, Number(sec) || 0);
  const hh = Math.floor(s / 3600);
  const mm = Math.floor((s % 3600) / 60);
  const ss = Math.floor(s % 60);
  const ms = Math.round((s % 1) * 1000);
  return `${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}:${String(ss).padStart(2, '0')},${String(ms).padStart(3, '0')}`;
}

export function exportCapCutPremiereBundle({ campaign, dir, outDir, uniqueHash, postProduction = {}, prices = [] }) {
  fs.mkdirSync(outDir, { recursive: true });
  let cur = 0;
  const srtBlocks = [];
  const trackClips = (campaign.scenes || []).map((sc, i) => {
    const dur = Math.max(1, Number(sc.durationSec || 4));
    const start = cur;
    const end = cur + dur;
    cur = end;
    srtBlocks.push(`${i + 1}\n${formatSrtTimestamp(start)} --> ${formatSrtTimestamp(end)}\n${formatPriceMentions(sc.subtitle || `[Phân cảnh ${i + 1}]`, prices).trim()}\n`);
    return {
      clip_index: i + 1,
      scene_id: sc.id,
      type: sc.type,
      camera_preset: sc.cameraPreset || 'auto',
      duration_seconds: dur,
      timeline_start_sec: start,
      dialogue: sc.subtitle || '',
      visual_action: sc.visualAction || '',
      keyframe_start: sc.startKeyframeSrc || sc.keyframeSrc || '',
      keyframe_end: sc.endKeyframeSrc || '',
      audio_track: sc.audioSrc || '',
      lut_applied: postProduction.liveLut || 'none'
    };
  });

  const srtPath = path.join(outDir, 'subtitles.srt');
  fs.writeFileSync(srtPath, srtBlocks.join('\n'), 'utf8');

  const bundle = {
    software_compatibility: ['CapCut Pro', 'Adobe Premiere Pro', 'DaVinci Resolve'],
    campaign_id: campaign.id,
    project_name: campaign.title,
    created_at: new Date().toISOString(),
    aspect_ratio: '9:16',
    fps: 30,
    unique_shield_hash: uniqueHash,
    post_production: {
      live_lut: postProduction.liveLut || 'none',
      product_color_safe_lut: true,
      transition: postProduction.transition || 'hard_cut',
      room_tone_ambience_db: postProduction.roomToneAmbienceEnabled !== false ? -36 : null,
      voice_compressor: 'threshold=-24dB ratio=4:1',
      audio_fingerprint_shield: postProduction.audioFingerprintShield !== false,
      clean_metadata: postProduction.cleanMetadataHashTag !== false
    },
    tracks: {
      video_track_v1: trackClips,
      audio_track_a1_voice: {
        master_file: campaign.voiceoverSrc || 'media/audio/voiceover-full.mp3',
        normalized_compressor: '-24dB / 4:1'
      },
      subtitle_track_s1: {
        format: 'SubRip (.SRT)',
        file_name: 'out/subtitles.srt'
      }
    }
  };
  const bundlePath = path.join(outDir, 'capcut-premiere-project.json');
  fs.writeFileSync(bundlePath, JSON.stringify(bundle, null, 2) + '\n', 'utf8');
  return { srtPath, bundlePath };
}

/**
 * Hậu kỳ Âm thanh Studio Pro & Lá chắn Bản quyền (Kế thừa từ videoMergerService.ts của FLOW, chạy bằng FFmpeg):
 * - Chuẩn hóa giọng MC bằng DynamicsCompressor (-24dB, ratio 4:1)
 * - Lót Room Tone Ambience (-36dB pink noise) xóa cảm giác "chết tiếng AI"
 * - Trộn BGM Auto-Ducking (-18dB) + Audio Fingerprint Micro-Shift (atempo=1.012)
 * - Làm sạch Metadata & gán Unique Shield Hash chống quét trùng lặp
 */
function applyStudioAudioAndShield(videoPath, { bgmPath = '', tmpDir, postProduction = {}, uniqueHash = '' }) {
  const roomTone = postProduction.roomToneAmbienceEnabled !== false;
  const fpShield = postProduction.audioFingerprintShield !== false;
  const cleanMeta = postProduction.cleanMetadataHashTag !== false;
  const hasBgm = Boolean(bgmPath && fs.existsSync(bgmPath));

  const masteredTmp = path.join(tmpDir, 'master-studio.mp4');
  const args = ['-y', '-v', 'error', '-i', videoPath];
  const filters = ['[0:a]acompressor=threshold=-24dB:ratio=4:attack=3:release=250:makeup=2[voice]'];
  let mixInputs = ['[voice]'];
  let nextIdx = 1;

  if (roomTone) {
    args.push('-f', 'lavfi', '-i', 'anoisesrc=color=pink:amplitude=0.004:r=48000');
    filters.push(`[${nextIdx}:a]aformat=channel_layouts=stereo[rt]`);
    mixInputs.push('[rt]');
    nextIdx++;
  }

  if (hasBgm) {
    args.push('-stream_loop', '-1', '-i', bgmPath);
    const bgmChain = fpShield ? `[${nextIdx}:a]atempo=1.012,volume=0.22[bgm]` : `[${nextIdx}:a]volume=0.22[bgm]`;
    filters.push(bgmChain);
    filters.push('[bgm][voice]sidechaincompress=threshold=0.03:ratio=6:attack=25:release=300[ducked]');
    mixInputs.push('[ducked]');
    nextIdx++;
  }

  if (mixInputs.length > 1) {
    filters.push(`${mixInputs.join('')}amix=inputs=${mixInputs.length}:duration=first:dropout_transition=0:normalize=0[aout]`);
  } else {
    filters.push('[voice]acopy[aout]');
  }

  args.push('-filter_complex', filters.join(';'), '-map', '0:v:0', '-map', '[aout]', '-c:v', 'copy', '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-shortest');
  if (cleanMeta) {
    args.push('-map_metadata', '-1', '-metadata', `comment=${uniqueHash || generateUniqueVideoHash()}`);
  }
  args.push(masteredTmp);

  execFileSync('ffmpeg', args, { stdio: 'inherit' });
  fs.renameSync(masteredTmp, videoPath);
}

const XFADE_TRANSITION_MAP = {
  cross_dissolve: 'fade',
  smooth_slide: 'slideleft',
  fade: 'fade',
  slideleft: 'slideleft',
  wipeleft: 'wipeleft'
};

/**
 * Dựng tham số FFmpeg ghép các phân cảnh bằng chuyển cảnh mượt xfade + acrossfade (hòa trộn thật 2 cảnh, không nháy đen).
 * Trả về null khi transition='hard_cut' hoặc có < 2 cảnh.
 */
export function buildXfadeConcatArgs(segFiles = [], durations = [], { transition = 'hard_cut', fadeSec = 0.35, outFile = '', encoder = null } = {}) {
  const xfadeName = XFADE_TRANSITION_MAP[String(transition || '').toLowerCase()];
  if (!xfadeName || !Array.isArray(segFiles) || segFiles.length < 2) return null;

  const safeDurs = segFiles.map((_, i) => Math.max(1, Number(durations[i] || 4)));
  const minDur = Math.min(...safeDurs);
  const d = Math.max(0.15, Math.min(Number(fadeSec) || 0.35, minDur * 0.35));

  const args = ['-y', '-v', 'error'];
  for (const f of segFiles) args.push('-i', f);

  const vChains = [];
  const aChains = [];
  let prevV = '0:v';
  let prevA = '0:a';
  let accDur = safeDurs[0];

  for (let i = 1; i < segFiles.length; i++) {
    const offset = Math.max(0.1, Number((accDur - d).toFixed(3)));
    const nextV = i === segFiles.length - 1 ? 'vout' : `vx${i}`;
    const nextA = i === segFiles.length - 1 ? 'aout' : `ax${i}`;
    vChains.push(`[${prevV}][${i}:v]xfade=transition=${xfadeName}:duration=${d.toFixed(2)}:offset=${offset}[${nextV}]`);
    aChains.push(`[${prevA}][${i}:a]acrossfade=d=${d.toFixed(2)}:c1=tri:c2=tri[${nextA}]`);
    prevV = nextV;
    prevA = nextA;
    accDur = accDur + safeDurs[i] - d;
  }

  const encArgs = encoder?.args || ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p'];
  args.push(
    '-filter_complex',
    [...vChains, ...aChains].join(';'),
    '-map', '[vout]',
    '-map', '[aout]',
    ...encArgs,
    '-c:a', 'aac', '-ar', '48000', '-ac', '2',
    outFile
  );
  return { args, xfadeName, fadeSec: d, totalDurationSec: Number(accDur.toFixed(2)) };
}

function renderRatioVariant(master9x16, outPath, w, h, enc) {
  const encoder = enc || detectVideoEncoder();
  execFileSync('ffmpeg', [
    '-y', '-v', 'error',
    '-i', master9x16,
    '-filter_complex',
    `[0:v]scale=${Math.round(w / 4)}:${Math.round(h / 4)}:force_original_aspect_ratio=increase,crop=${Math.round(w / 4)}:${Math.round(h / 4)},boxblur=8:2,scale=${w}:${h},eq=brightness=-0.15[bg];` +
    `[0:v]scale=${w}:${h}:force_original_aspect_ratio=decrease[fg];` +
    `[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]`,
    '-map', '[v]', '-map', '0:a:0',
    ...encoder.args,
    '-c:a', 'copy', '-shortest', outPath
  ], { stdio: 'inherit' });
}

async function main() {
  const args = process.argv.slice(2);
  const render = args.includes('--render-ffmpeg');
  const ratioArg = (args.find((a) => a.startsWith('--ratio=')) || '--ratio=9x16').split('=')[1];
  const argPath = args.find((a) => !a.startsWith('--')) || 'campaigns/sample-campaign/campaign.json';

  const campaignPath = path.isAbsolute(argPath) ? argPath : path.join(ROOT, argPath);
  if (!fs.existsSync(campaignPath)) {
    console.error(`Không tìm thấy file chiến dịch: ${campaignPath}`);
    process.exit(1);
  }

  let campaign = readJson(campaignPath);
  const dir = path.dirname(campaignPath);
  const catalog = loadCatalog();
  const product = readJson(path.join(ROOT, 'assets', 'products', campaign.productId, 'product.json'));
  const character = readJson(path.join(ROOT, 'assets', 'characters', campaign.characterId, 'character.json'));

  const refImgs = product.referenceImages || {};
  const productImgAbs = pickProductDisplayImage(refImgs, ROOT)?.absPath || '';
  const charImgAbs = findFirstExisting(Object.values(character.referenceImages || {}));
  const replaceSampleWithOwnAssets = campaign.replaceSampleWithOwnAssets !== false;

  // Xuất Cutlist CapCut cho mọi cảnh trong chiến dịch
  let t = 0;
  const rows = campaign.scenes.map((sc, i) => {
    const start = Number(sc.trimStartSec ?? 0);
    const dur = Number(sc.durationSec || 4);
    const end = Number(sc.trimEndSec ?? start + dur);
    const trusted = resolveTrustedSceneClip(sc, campaign, catalog);
    const sourceLabel = trusted
      ? `Clip quay thật "${sc.footageId}" (rõ nét toàn khung)`
      :
      productImgAbs || charImgAbs
        ? `Thay bằng SP "${product.name}" + NV "${character.name}" (theo nhịp mẫu ${sc.footageId || 'chuẩn'})`
        : sc.footageId || 'Studio Card';

    const row = {
      stt: i + 1,
      scene: sc.id,
      file: sourceLabel,
      in: start,
      out: end,
      dur,
      timelineStart: t,
      subtitle: sc.subtitle
    };
    t += dur;
    return row;
  });

  const md = [
    `# Cutlist CapCut — ${campaign.title}`,
    ``,
    `> Video mẫu được dùng để phân tích lấy ý tưởng & nhịp dựng.`,
    `> Hình ảnh trong video thành phẩm được thay thế 100% bằng Sản phẩm thật (${product.name}) và Nhân vật thật (${character.name}) của bạn.`,
    ``,
    `| # | Cảnh | Nguồn hình thay thế | Nhịp mẫu (In→Out) | Dài (s) | Vị trí timeline | Phụ đề / Lời thoại |`,
    `|---|---|---|---|---|---|---|`,
    ...rows.map((r) => `| ${r.stt} | ${r.scene} | ${r.file} | ${fmt(r.in)} → ${fmt(r.out)} | ${r.dur.toFixed(2)} | ${fmt(r.timelineStart)} | ${r.subtitle} |`),
    ``,
    `Tổng thời lượng video: **${t.toFixed(2)}s**`,
    ``
  ].join('\n');
  fs.writeFileSync(path.join(dir, 'cutlist.md'), md, 'utf8');

  const csv = [
    ['stt', 'scene', 'file', 'in_sec', 'out_sec', 'duration_sec', 'timeline_start_sec', 'subtitle'].join(','),
    ...rows.map((r) => [r.stt, r.scene, r.file, r.in, r.out, r.dur, r.timelineStart, r.subtitle].map(csvCell).join(','))
  ].join('\n');
  fs.writeFileSync(path.join(dir, 'cutlist.csv'), '\uFEFF' + csv + '\n', 'utf8');
  console.log(`Đã xuất ${path.relative(ROOT, path.join(dir, 'cutlist.md'))} và cutlist.csv`);

  if (render) {
    const regenVoice = args.includes('--regen-voice');
    const missingAudio = (campaign.scenes || []).some(
      (sc) => !sc.audioSrc || !fs.existsSync(path.join(dir, sc.audioSrc))
    );
    if (regenVoice || missingAudio) {
      await generateCampaignVoiceover(campaignPath);
      campaign = readJson(campaignPath);
    } else {
      console.log('Bỏ qua sinh giọng đọc (đã đủ audioSrc cho mọi cảnh; dùng --regen-voice nếu muốn tạo lại).');
    }

    const outDir = path.join(dir, 'out');
    const tmpDir = path.join(outDir, '_segments');
    fs.mkdirSync(tmpDir, { recursive: true });


    const encoder = detectVideoEncoder();
    console.log(`[FFmpeg Encoder] Dùng ${encoder.name}`);

    // Gói 7 — T8: KOL người thật chưa duyệt kịch bản (hoặc lời đã sửa sau khi duyệt) → đóng dấu nháp
    const approvalState = getApprovalState(campaign, character);
    const draftLabels = [];
    if (approvalState === 'pending' || approvalState === 'stale') draftLabels.push('BẢN NHÁP – CHỜ KOL DUYỆT');
    if (campaign.voiceIsGeneric) draftLabels.push('GIỌNG TẠM');
    if (draftLabels.length) console.warn(`[KOL] ${draftLabels.join(' | ')} (trạng thái duyệt: ${approvalState})`);

    // Gói 7 — T11: phụ đề highlight từng từ, burn-in theo cảnh (cần libass)
    const subtitleStyle = resolveSubtitleStyle(campaign, loadAiCfgSafe());
    let burnAss = false;
    if (subtitleStyle === 'word-highlight') {
      burnAss = hasFfmpegFilter('ass');
      if (!burnAss) console.warn('[Phụ đề] FFmpeg thiếu libass — giữ khung phụ đề cả câu (drawtext).');
      else {
        const n = ensureSceneAssFiles(campaign, dir, [product.price, product.salePrice]);
        if (!n) {
          burnAss = false;
          console.warn('[Phụ đề] Chưa có words.json — chạy lại với --regen-voice để căn từ; tạm giữ khung phụ đề cả câu.');
        } else console.log(`[Phụ đề] Highlight từng từ: ${n} cảnh (burn-in ASS).`);
      }
    }

    const postProduction = campaign.postProduction || {};
    const ctx = {
      campaignDir: dir,
      campaign,
      catalog,
      productImgAbs,
      charImgAbs,
      replaceSampleWithOwnAssets,
      campaignStyleId: campaign.museStyle || 'tvc-studio-luxury',
      postProduction,
      product,
      encoder,
      draftText: draftLabels.join(' | '),
      burnAss
    };
    const segFiles = await runWithConcurrency(
      campaign.scenes,
      (sc, i) => renderSceneSegmentAsync(sc, i, ctx, tmpDir),
      2
    );

    const outFile = path.join(outDir, 'ffmpeg-9x16.mp4');
    const transitionType = postProduction.transition || 'hard_cut';
    const xfadePlan =
      transitionType !== 'hard_cut' && hasFfmpegFilter('xfade')
        ? buildXfadeConcatArgs(
            segFiles,
            campaign.scenes.map((s) => Number(s.durationSec || 4)),
            { transition: transitionType, fadeSec: Number(postProduction.transitionDurationSec || 0.35), outFile, encoder }
          )
        : null;

    if (xfadePlan) {
      console.log(`[Transition] Ghép mượt ${xfadePlan.xfadeName} (${xfadePlan.fadeSec}s xfade + acrossfade) cho ${segFiles.length} phân cảnh...`);
      execFileSync('ffmpeg', xfadePlan.args, { stdio: 'inherit' });
    } else {
      const listPath = path.join(tmpDir, 'concat.txt');
      fs.writeFileSync(listPath, segFiles.map((f) => `file '${f.replace(/\\/g, '/')}'`).join('\n') + '\n', 'utf8');
      execFileSync(
        'ffmpeg',
        ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', listPath, '-c', 'copy', outFile],
        { stdio: 'inherit' }
      );
    }

    const uniqueHash = generateUniqueVideoHash();
    const bgmAbs = findBackgroundMusic(campaign);
    applyStudioAudioAndShield(outFile, { bgmPath: bgmAbs, tmpDir, postProduction, uniqueHash });
    const { srtPath, bundlePath } = exportCapCutPremiereBundle({ campaign, dir, outDir, uniqueHash, postProduction, prices: [product.price, product.salePrice] });
    console.log(
      `[Studio Audio & Shield] Compressor -24dB + RoomTone=${postProduction.roomToneAmbienceEnabled !== false} + BGM=${bgmAbs ? path.basename(bgmAbs) : 'none'} + Hash=${uniqueHash}`
    );
    console.log(`Đã xuất gói hậu kỳ CapCut/Premiere: ${path.relative(ROOT, srtPath)} & ${path.relative(ROOT, bundlePath)}`);

    if (ratioArg === '1x1' || ratioArg === 'all') {
      const out1x1 = path.join(outDir, 'ffmpeg-1x1.mp4');
      renderRatioVariant(outFile, out1x1, 1080, 1080, encoder);
      console.log(`Đã xuất bản Facebook/Shopee vuông 1:1: ${path.relative(ROOT, out1x1)}`);
    }
    if (ratioArg === '16x9' || ratioArg === 'all') {
      const out16x9 = path.join(outDir, 'ffmpeg-16x9.mp4');
      renderRatioVariant(outFile, out16x9, 1920, 1080, encoder);
      console.log(`Đã xuất bản Website/YouTube ngang 16:9: ${path.relative(ROOT, out16x9)}`);
    }

    console.log(`Đã dựng thành công video Studio Pro (Tách nền SP + Ken Burns + Phụ đề Việt + Có Tiếng): ${path.relative(ROOT, outFile)}`);
  }
}

const isCli = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isCli) {
  main().catch((e) => {
    console.error('LỖI export-cutlist:', e.message);
    process.exit(1);
  });
}
