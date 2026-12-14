import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { buildReferencePlan, buildScenePrompt, readJson } from './lib/prompt-builder.mjs';
import { checkConsistencyPreFlight } from './lib/triad-sync.mjs';
import { FAL_IMAGE_ENDPOINTS, FAL_VIDEO_ENDPOINTS, generateFalImage, generateFalVideo } from './lib/fal-client.mjs';
import { PRICE_TABLE_USD, estimateAiCost, assertWithinBudget, recordCost, falBilledSeconds } from './lib/cost-ledger.mjs';
import { aiCacheKey, getCachedAi, putCachedAi } from './lib/ai-cache.mjs';
import { DEFAULT_QC_THRESHOLD, applyVisionQcReport, evaluateKeyframeWithVision, shouldRetryKeyframe } from './lib/vision-qc.mjs';

function hashFiles(paths) {
  return (paths || [])
    .filter((p) => p && fs.existsSync(p))
    .map((p) => crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex'));
}

const ROOT = process.cwd();
const INTERACTIONS_URL = 'https://generativelanguage.googleapis.com/v1beta/interactions';

function loadEnvFile() {
  const envPath = path.join(ROOT, '.env');
  if (!fs.existsSync(envPath)) return;
  const lines = fs.readFileSync(envPath, 'utf8').split(/\r?\n/);
  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const eqIdx = trimmed.indexOf('=');
    if (eqIdx === -1) continue;
    const key = trimmed.slice(0, eqIdx).trim();
    const val = trimmed.slice(eqIdx + 1).trim().replace(/^["']|["']$/g, '');
    if (key && !process.env[key]) {
      process.env[key] = val;
    }
  }
}

function loadAiConfig() {
  const cfgPath = path.join(ROOT, 'assets', 'brand-kit', 'ai-config.json');
  if (!fs.existsSync(cfgPath)) return {};
  try {
    return JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
  } catch {
    return {};
  }
}

function parseArgs(argv) {
  let campaignArg = 'campaigns/sample-campaign/campaign.json';
  let mode = '';
  let sceneFilter = '';
  let dryRun = false;
  let selective = false;
  let autoQc = false;
  let autoApproveQc = false;
  let chainFrames = false;

  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--mode' && argv[i + 1]) {
      mode = argv[++i];
    } else if (arg === '--scene' && argv[i + 1]) {
      sceneFilter = argv[++i];
    } else if (arg === '--dry-run') {
      dryRun = true;
    } else if (arg === '--selective') {
      selective = true;
    } else if (arg === '--auto-qc') {
      autoQc = true;
    } else if (arg === '--auto-approve-qc') {
      autoApproveQc = true;
      autoQc = true;
    } else if (arg === '--chain-frames') {
      chainFrames = true;
    } else if (!arg.startsWith('--')) {
      campaignArg = arg;
    }
  }
  return { campaignArg, mode, sceneFilter, dryRun, selective, autoQc, autoApproveQc, chainFrames };
}

function extractLastFrameFromVideo(videoAbs, outPngAbs) {
  if (!videoAbs || !fs.existsSync(videoAbs)) return '';
  fs.mkdirSync(path.dirname(outPngAbs), { recursive: true });
  try {
    execFileSync('ffmpeg', ['-y', '-v', 'error', '-sseof', '-0.12', '-i', videoAbs, '-frames:v', '1', outPngAbs]);
    if (fs.existsSync(outPngAbs) && fs.statSync(outPngAbs).size > 512) return outPngAbs;
  } catch {
    try {
      execFileSync('ffmpeg', ['-y', '-v', 'error', '-i', videoAbs, '-frames:v', '1', outPngAbs]);
      if (fs.existsSync(outPngAbs) && fs.statSync(outPngAbs).size > 512) return outPngAbs;
    } catch { /* ignore */ }
  }
  return '';
}

function findFirstExistingAbs(obj = {}, baseDir = ROOT) {
  for (const rel of Object.values(obj || {})) {
    if (!rel) continue;
    const abs = path.isAbsolute(rel) ? rel : path.join(baseDir, rel);
    if (fs.existsSync(abs)) return abs;
  }
  return '';
}

function guessMimeType(filePath) {
  const ext = path.extname(filePath).toLowerCase();
  if (ext === '.png') return 'image/png';
  if (ext === '.webp') return 'image/webp';
  return 'image/jpeg';
}

function toImagePart(absPath) {
  const data = fs.readFileSync(absPath).toString('base64');
  return { type: 'image', data, mime_type: guessMimeType(absPath) };
}

function collectReferenceParts(product, character) {
  const parts = [];
  const candidates = [
    ...Object.values(product.referenceImages || {}),
    ...Object.values(character.referenceImages || {})
  ];
  for (const rel of candidates) {
    if (!rel) continue;
    const abs = path.isAbsolute(rel) ? rel : path.join(ROOT, rel);
    if (fs.existsSync(abs)) {
      parts.push(toImagePart(abs));
    }
  }
  return parts;
}

async function callInteractionsApi(apiKey, model, input, extraPayload = {}) {
  const res = await fetch(INTERACTIONS_URL, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-goog-api-key': apiKey
    },
    body: JSON.stringify({ model, input, ...(extraPayload || {}) })
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`HTTP ${res.status}: ${errText}`);
  }
  return res.json();
}

function extractVideoUri(response) {
  if (response?.output_video?.uri) return response.output_video.uri;
  if (Array.isArray(response?.outputs)) {
    const found = response.outputs.find((o) => o.type === 'video' && o.uri);
    if (found) return found.uri;
  }
  return null;
}

async function downloadMediaFromUri(uri, apiKey) {
  const res = await fetch(uri, {
    headers: { 'x-goog-api-key': apiKey }
  });
  if (!res.ok) {
    throw new Error(`Không tải được video từ URI (HTTP ${res.status})`);
  }
  const ab = await res.arrayBuffer();
  return Buffer.from(ab);
}

function extractBase64Media(response, kind) {
  if (kind === 'image' && response.output_image?.data) {
    return response.output_image.data;
  }
  if (kind === 'video' && response.output_video?.data) {
    return response.output_video.data;
  }
  if (Array.isArray(response.outputs)) {
    const found = response.outputs.find((o) => o.type === kind && o.data);
    if (found) return found.data;
  }
  return null;
}

async function renderKeyframeOnce({ absOut, model, keyframePrompt, refAbs, apiKey, falKey, sceneId, campaignDir }) {
  const cacheKey = aiCacheKey({ endpoint: `keyframe:${model}`, payload: { keyframePrompt }, imageHashes: hashFiles(refAbs) });
  const cachedFile = getCachedAi(cacheKey, 'png');
  fs.mkdirSync(path.dirname(absOut), { recursive: true });
  if (cachedFile) {
    fs.copyFileSync(cachedFile, absOut);
    recordCost(campaignDir, { step: 'keyframe', model, usd: 0, cacheHit: true, sceneId });
    console.log(`[AI Cache][keyframe] Cảnh "${sceneId}" -> $0`);
    return { cacheHit: true };
  }

  if (FAL_IMAGE_ENDPOINTS[model]) {
    if (!falKey) throw new Error(`Thiếu FAL_KEY để gọi ${model}.`);
    const buf = await generateFalImage({ apiKey: falKey, modelKey: model, prompt: keyframePrompt, referenceImagePaths: refAbs });
    fs.writeFileSync(absOut, buf);
  } else {
    const refParts = refAbs.map(toImagePart);
    const input = [...refParts, { type: 'text', text: keyframePrompt }];
    const response = await callInteractionsApi(apiKey, model, input);
    const b64 = extractBase64Media(response, 'image');
    if (!b64) {
      throw new Error(`Không nhận được dữ liệu ảnh từ API cho cảnh "${sceneId}"`);
    }
    fs.writeFileSync(absOut, Buffer.from(b64, 'base64'));
  }
  putCachedAi(cacheKey, absOut, 'png');
  recordCost(campaignDir, { step: 'keyframe', model, usd: PRICE_TABLE_USD[model] ?? 0, cacheHit: false, sceneId });
  return { cacheHit: false };
}

async function processSceneKeyframe(scene, ctx) {
  const { campaign, campaignDir, product, character, apiKey, falKey, dryRun, autoQc, autoApproveQc, qcThreshold } = ctx;
  const sceneIdx = Math.max(0, (campaign.scenes || []).findIndex((s) => s.id === scene.id));
  const refPlan = buildReferencePlan(scene, product, character, {
    campaign,
    campaignDir,
    sceneIdx,
    mode: 'keyframe',
    root: ROOT
  });
  const built = buildScenePrompt(scene, product, character, sceneIdx, campaign.museStyle, campaign.flowLock || {}, {
    refMapPrompt: refPlan.refMapPrompt
  });
  const model = process.env.GEMINI_IMAGE_MODEL || 'gemini-nano-banana-2.1';
  const relOut = path.posix.join('media', 'keyframes', `${scene.id}.png`);
  const absOut = path.join(campaignDir, relOut);

  if (dryRun) {
    console.log(
      `[DRY-RUN][keyframe] Cảnh "${scene.id}" | model=${model} | productOnly=${refPlan.productOnly} | refs=${refPlan.absPaths.length} | out=${relOut}`
    );
    if (refPlan.refMapPrompt) console.log(`  ${refPlan.refMapPrompt}`);
    return { sceneId: scene.id, updated: false };
  }

  await renderKeyframeOnce({
    absOut,
    model,
    keyframePrompt: built.keyframePrompt,
    refAbs: refPlan.absPaths,
    apiKey,
    falKey,
    sceneId: scene.id,
    campaignDir
  });

  scene.keyframeSrc = relOut;
  scene.qcStatus = 'pending';

  // Auto-QC Vision Gate: chấm 4 tiêu chí & tự sửa prompt vẽ lại tối đa 1 lần nếu dưới ngưỡng
  if (autoQc) {
    const prodAbs = findFirstExistingAbs(product.referenceImages, ROOT);
    const charAbs = findFirstExistingAbs(character.referenceImages, ROOT);
    const s1Rel = sceneIdx > 0 ? campaign.scenes?.[0]?.keyframeSrc || '' : '';
    const s1Abs = s1Rel ? (path.isAbsolute(s1Rel) ? s1Rel : path.join(campaignDir, s1Rel)) : '';
    let qcReport = await evaluateKeyframeWithVision({
      generatedImgAbs: absOut,
      productImgAbs: prodAbs,
      charImgAbs: charAbs,
      scene1ImgAbs: s1Abs,
      scene,
      product,
      character,
      flowLock: campaign.flowLock || {},
      isProductOnly: refPlan.productOnly,
      threshold: qcThreshold || DEFAULT_QC_THRESHOLD,
      apiKey,
      root: ROOT
    });

    if (shouldRetryKeyframe(qcReport, qcThreshold || DEFAULT_QC_THRESHOLD)) {
      console.warn(
        `[Auto-QC] Cảnh "${scene.id}" đạt minScore=${qcReport.minScore} (< ${qcThreshold || DEFAULT_QC_THRESHOLD}). Tự sửa prompt và vẽ lại 1 lần: ${qcReport.fixDirective}`
      );
      const retryBuilt = buildScenePrompt(scene, product, character, sceneIdx, campaign.museStyle, campaign.flowLock || {}, {
        refMapPrompt: refPlan.refMapPrompt,
        qcFixDirective: qcReport.fixDirective
      });
      await renderKeyframeOnce({
        absOut,
        model,
        keyframePrompt: retryBuilt.keyframePrompt,
        refAbs: refPlan.absPaths,
        apiKey,
        falKey,
        sceneId: scene.id,
        campaignDir
      });
      qcReport = await evaluateKeyframeWithVision({
        generatedImgAbs: absOut,
        productImgAbs: prodAbs,
        charImgAbs: charAbs,
        scene1ImgAbs: s1Abs,
        scene,
        product,
        character,
        flowLock: campaign.flowLock || {},
        isProductOnly: refPlan.productOnly,
        threshold: qcThreshold || DEFAULT_QC_THRESHOLD,
        apiKey,
        root: ROOT
      });
      qcReport.retried = true;
    }

    applyVisionQcReport(scene, qcReport, autoApproveQc);
    const qcLabel = qcReport.evaluated === false ? 'CHƯA CHẤM' : qcReport.passed ? 'PASS' : 'NEEDS_REVIEW';
    const qcNote = qcReport.evaluated === false ? ` ${qcReport.note || qcReport.issues?.join(' ') || 'Cần kiểm tra ảnh.'}; qcStatus=pending` : '';
    console.log(`[Auto-QC][${qcReport.source}] Cảnh "${scene.id}": ${qcLabel} (min=${qcReport.minScore}, avg=${qcReport.avgScore})${qcNote}`);
  }

  return { sceneId: scene.id, updated: true, out: relOut };
}

async function processSceneVideo(scene, ctx) {
  const { campaign, campaignDir, product, character, apiKey, falKey, dryRun, chainFrames } = ctx;
  if (scene.qcStatus !== 'approved') {
    console.warn(`[BỎ QUA][video] Cảnh "${scene.id}" có qcStatus="${scene.qcStatus || 'pending'}" (chưa được duyệt "approved").`);
    return { sceneId: scene.id, updated: false, skipped: true };
  }
  const keyframeAbs = scene.keyframeSrc
    ? (path.isAbsolute(scene.keyframeSrc) ? scene.keyframeSrc : path.join(campaignDir, scene.keyframeSrc))
    : '';
  if (!keyframeAbs || !fs.existsSync(keyframeAbs)) {
    console.warn(`[BỎ QUA][video] Cảnh "${scene.id}" thiếu file keyframe hợp lệ (${scene.keyframeSrc || 'trống'}).`);
    return { sceneId: scene.id, updated: false, skipped: true };
  }

  const sceneIdx = Math.max(0, (campaign.scenes || []).findIndex((s) => s.id === scene.id));
  const model = process.env.GEMINI_VIDEO_MODEL || 'gemini-omni-1.2-flash';
  const endKeyframeAbs = scene.endKeyframeSrc
    ? (path.isAbsolute(scene.endKeyframeSrc) ? scene.endKeyframeSrc : path.join(campaignDir, scene.endKeyframeSrc))
    : '';
  const refPlan = buildReferencePlan(scene, product, character, {
    campaign,
    campaignDir,
    sceneIdx,
    mode: 'video',
    keyframeAbs,
    endKeyframeAbs,
    prevLastFrameAbs: chainFrames ? ctx.prevLastFrameAbs || '' : '',
    root: ROOT,
    maxRefs: model.includes('veo') ? 3 : 6
  });
  const { videoPrompt, veo3Prompt, compactMotionPrompt, omniFlashR2VPrompt } = buildScenePrompt(
    scene,
    product,
    character,
    sceneIdx,
    campaign.museStyle,
    campaign.flowLock || {},
    { videoRefMapPrompt: refPlan.refMapPrompt }
  );
  const relOut = path.posix.join('media', 'clips', `${scene.id}.mp4`);
  const absOut = path.join(campaignDir, relOut);

  if (dryRun) {
    console.log(
      `[DRY-RUN][video] Cảnh "${scene.id}" | model=${model} | keyframe=${scene.keyframeSrc} | refs=${refPlan.absPaths.length} | chain=${Boolean(chainFrames)} | out=${relOut}`
    );
    if (refPlan.refMapPrompt) console.log(`  ${refPlan.refMapPrompt}`);
    return { sceneId: scene.id, updated: false };
  }

  const dur = Number(scene.durationSec || 5);
  const chosenPrompt = FAL_VIDEO_ENDPOINTS[model]
    ? (compactMotionPrompt || veo3Prompt || videoPrompt)
    : model.includes('omni')
    ? omniFlashR2VPrompt
    : (veo3Prompt || videoPrompt);
  const cacheKey = aiCacheKey({
    endpoint: `video:${model}`,
    payload: { prompt: chosenPrompt, dur },
    imageHashes: hashFiles(refPlan.absPaths)
  });
  const cachedFile = getCachedAi(cacheKey, 'mp4');
  fs.mkdirSync(path.dirname(absOut), { recursive: true });

  if (cachedFile) {
    fs.copyFileSync(cachedFile, absOut);
    recordCost(campaignDir, { step: 'video', model, usd: 0, cacheHit: true, sceneId: scene.id });
    console.log(`[AI Cache][video] Cảnh "${scene.id}" -> $0`);
    scene.videoSrc = relOut;
    if (chainFrames) {
      const lfRel = path.posix.join('media', 'keyframes', `${scene.id}-lastframe.png`);
      const lfAbs = extractLastFrameFromVideo(absOut, path.join(campaignDir, lfRel));
      if (lfAbs) {
        scene.lastFrameSrc = lfRel;
        ctx.prevLastFrameAbs = lfAbs;
      }
    }
    return { sceneId: scene.id, updated: true, out: relOut };
  }

  if (FAL_VIDEO_ENDPOINTS[model]) {
    if (!falKey) throw new Error(`Thiếu FAL_KEY để gọi ${model}.`);
    const buf = await generateFalVideo({
      apiKey: falKey,
      modelKey: model,
      prompt: chosenPrompt,
      startImagePath: keyframeAbs,
      endImagePath: endKeyframeAbs,
      durationSec: dur
    });
    fs.writeFileSync(absOut, buf);
  } else {
    // Truyền ảnh đúng 100% thứ tự Dynamic REF MAP (First-Frame, End-Frame, Last-Frame cảnh trước, SP, MC)
    const input = [...refPlan.absPaths.map(toImagePart), { type: 'text', text: chosenPrompt }];
    const omniDur = Math.min(15, Math.max(3, Math.round(dur)));
    const extraPayload = model.includes('omni')
      ? {
          response_format: {
            type: 'video',
            delivery: 'uri',
            aspect_ratio: '9:16',
            duration: `${omniDur}s`,
            resolution: '720p'
          }
        }
      : {};
    const response = await callInteractionsApi(apiKey, model, input, extraPayload);
    const b64 = extractBase64Media(response, 'video');
    const videoUri = b64 ? null : extractVideoUri(response);
    if (b64) {
      fs.writeFileSync(absOut, Buffer.from(b64, 'base64'));
    } else if (videoUri) {
      const buf = await downloadMediaFromUri(videoUri, apiKey);
      fs.writeFileSync(absOut, buf);
    } else {
      throw new Error(`Không nhận được dữ liệu video từ API cho cảnh "${scene.id}" (outputs=${JSON.stringify(response?.outputs || []).slice(0, 220)})`);
    }
  }
  putCachedAi(cacheKey, absOut, 'mp4');
  recordCost(campaignDir, { step: 'video', model, usd: Math.round(dur * (PRICE_TABLE_USD[model] ?? 0) * 100) / 100, cacheHit: false, sceneId: scene.id });
  scene.videoSrc = relOut;
  if (chainFrames) {
    const lfRel = path.posix.join('media', 'keyframes', `${scene.id}-lastframe.png`);
    const lfAbs = extractLastFrameFromVideo(absOut, path.join(campaignDir, lfRel));
    if (lfAbs) {
      scene.lastFrameSrc = lfRel;
      ctx.prevLastFrameAbs = lfAbs;
      console.log(`[Last-Frame Chain] Đã trích khung cuối "${scene.id}" -> ${lfRel} làm neo cho cảnh kế tiếp.`);
    }
  }
  return { sceneId: scene.id, updated: true, out: relOut };
}

async function main() {
  loadEnvFile();
  const aiCfg = loadAiConfig();
  if (!process.env.GEMINI_API_KEY && aiCfg.geminiApiKey) process.env.GEMINI_API_KEY = aiCfg.geminiApiKey;
  if (!process.env.FAL_KEY && aiCfg.falApiKey) process.env.FAL_KEY = aiCfg.falApiKey;
  if (!process.env.GEMINI_IMAGE_MODEL && aiCfg.imageModel) process.env.GEMINI_IMAGE_MODEL = aiCfg.imageModel;
  if (!process.env.GEMINI_VIDEO_MODEL && aiCfg.videoModel) process.env.GEMINI_VIDEO_MODEL = aiCfg.videoModel;
  const { campaignArg, mode, sceneFilter, dryRun, selective, autoQc, autoApproveQc, chainFrames } = parseArgs(process.argv.slice(2));

  if (mode !== 'keyframe' && mode !== 'video') {
    console.error('Cách dùng: node scripts/generate-media.mjs <campaign.json> --mode <keyframe|video> [--scene <id>] [--selective] [--auto-qc] [--chain-frames] [--dry-run]');
    process.exit(1);
  }

  const campaignPath = path.isAbsolute(campaignArg) ? campaignArg : path.join(ROOT, campaignArg);
  if (!fs.existsSync(campaignPath)) {
    console.error(`Không tìm thấy chiến dịch: ${campaignPath}`);
    process.exit(1);
  }

  const activeModel = mode === 'keyframe' ? (process.env.GEMINI_IMAGE_MODEL || 'gemini-nano-banana-2.1') : (process.env.GEMINI_VIDEO_MODEL || 'gemini-omni-1.2-flash');
  const usesFal = Boolean(FAL_IMAGE_ENDPOINTS[activeModel] || FAL_VIDEO_ENDPOINTS[activeModel]);
  const apiKey = process.env.GEMINI_API_KEY || '';
  const falKey = process.env.FAL_KEY || '';
  if (!dryRun && !usesFal && !apiKey) {
    console.error('Thiếu GEMINI_API_KEY trong biến môi trường hoặc file .env (dùng --dry-run để kiểm tra thử).');
    process.exit(1);
  }
  if (!dryRun && usesFal && !falKey) {
    console.error(`Thiếu FAL_KEY để gọi ${activeModel} (thêm vào .env hoặc Cấu hình Bộ não).`);
    process.exit(1);
  }

  const campaign = readJson(campaignPath);
  if (campaign.mode === 'real-footage') {
    console.error('TỪ CHỐI: Chiến dịch ở chế độ "real-footage" (Zero-AI-Pixel) — không được dùng AI sinh ảnh/video.');
    console.error('Dùng: node scripts/export-cutlist.mjs <campaign.json> [--render-ffmpeg] hoặc Remotion (studio/).');
    process.exit(1);
  }
  const product = readJson(path.join(ROOT, 'assets', 'products', campaign.productId, 'product.json'));
  const character = readJson(path.join(ROOT, 'assets', 'characters', campaign.characterId, 'character.json'));
  const campaignDir = path.dirname(campaignPath);

  // Pre-flight Check: Chặn rò rỉ mặt (Zero Face Leakage) & kiểm tra lệch thời lượng Veo 8s
  const preFlight = checkConsistencyPreFlight({ campaign, product, character, aiConfig: aiCfg });
  if (!preFlight.ok) {
    for (const err of preFlight.errors) console.error(err);
    process.exit(1);
  }
  for (const warn of preFlight.warnings) console.warn(`[Pre-flight] ${warn}`);

  let targets = campaign.scenes.filter((s) => {
    const isAi = s.type === 'ai-lifestyle' || s.type === 'ai-experience';
    if (!isAi) return false;
    return sceneFilter ? s.id === sceneFilter : true;
  });

  const selectiveAiCount = Math.min(8, Math.max(1, Number(aiCfg.selectiveAiCount ?? 1)));
  if ((selective || aiCfg.selectiveAiOnly) && !sceneFilter && targets.length > selectiveAiCount) {
    console.log(`[Selective AI] Giới hạn chỉ sinh AI cho ${selectiveAiCount} cảnh đầu (${targets.slice(0, selectiveAiCount).map((t) => t.id).join(', ')}), các cảnh sau giữ nguyên ảnh thật.`);
    targets = targets.slice(0, selectiveAiCount);
  }

  const estVideoModel = process.env.GEMINI_VIDEO_MODEL || aiCfg.videoModel || 'ffmpeg-bokeh-cinema';
  const est = estimateAiCost({
    imageModel: process.env.GEMINI_IMAGE_MODEL || aiCfg.imageModel || 'ffmpeg-real-composite',
    videoModel: estVideoModel,
    ttsModel: aiCfg.ttsModel || 'google-vi-natural',
    // Fal tính theo clip (5s/10s), không theo đúng durationSec của cảnh
    aiScenes: mode === 'video'
      ? targets.map((t) => ({
          durationSec: FAL_VIDEO_ENDPOINTS[estVideoModel] ? falBilledSeconds(t.durationSec, estVideoModel) : Number(t.durationSec || 5)
        }))
      : [],
    keyframes: mode === 'keyframe' ? targets.length : 0
  });
  const maxUsd = Number(aiCfg.maxCostUsdPerVideo ?? 0.5);
  console.log(`[Ước tính chi phí] Tổng=$${est.totalUsd} / ngưỡng $${maxUsd} (${est.items.map((it) => `${it.step}:${it.model}=$${it.usd}`).join(', ')})`);
  if (!dryRun) {
    assertWithinBudget(est, maxUsd);
  }

  if (targets.length === 0) {
    console.log('Không có cảnh AI nào khớp điều kiện để xử lý.');
    return;
  }

  const useAutoQc = autoQc || Boolean(aiCfg.autoVisionQc);
  const useChainFrames = chainFrames || Boolean(campaign.flowLock?.chainLastFrame);
  const ctx = {
    campaign,
    campaignDir,
    product,
    character,
    apiKey,
    falKey,
    dryRun,
    autoQc: useAutoQc,
    autoApproveQc,
    qcThreshold: Number(aiCfg.visionQcThreshold || DEFAULT_QC_THRESHOLD),
    chainFrames: useChainFrames,
    prevLastFrameAbs: ''
  };
  const worker = mode === 'keyframe' ? processSceneKeyframe : processSceneVideo;
  // Chạy tuần tự khi vẽ keyframe (Cảnh 2..N nhận Cảnh 1 Anchor) HOẶC khi bật Last-Frame Continuity Chain cho video
  let results;
  if ((mode === 'keyframe' || useChainFrames) && targets.length > 1) {
    results = [];
    for (const sc of targets) {
      try {
        results.push({ status: 'fulfilled', value: await worker(sc, ctx) });
      } catch (reason) {
        results.push({ status: 'rejected', reason });
      }
    }
  } else {
    results = await Promise.allSettled(targets.map((s) => worker(s, ctx)));
  }

  let hasUpdated = false;
  let hasError = false;
  for (const r of results) {
    if (r.status === 'fulfilled') {
      if (r.value.updated) {
        hasUpdated = true;
        console.log(`OK [${mode}] ${r.value.sceneId} -> ${r.value.out}`);
      }
    } else {
      hasError = true;
      console.error(`LỖI [${mode}]:`, r.reason?.message || r.reason);
    }
  }

  if (hasUpdated) {
    fs.writeFileSync(campaignPath, JSON.stringify(campaign, null, 2) + '\n', 'utf8');
    console.log(`Đã cập nhật ${path.relative(ROOT, campaignPath)}`);
  }
  if (hasError) process.exit(1);
}

main();
