import fs from 'node:fs';
import path from 'node:path';

// Đối chiếu bảng giá Dashboard & Fal.ai ngày 2026-11-16 (lấy cận trên của khoảng giá).
// Nhóm video tính theo USD/giây; nhóm ảnh tính theo USD/ảnh; nhóm TTS tính theo USD/video.
export const PRICE_TABLE_USD = {
  // LLM ($0 / video hoặc theo token)
  'local-ecommerce-director': 0,
  'ollama:qwen3.5:9b': 0,
  'gemini-3.5-flash-lite': 0.0005,
  'gemini-3-flash-preview': 0.001,
  'gemini-4-hydrogen': 0.002,
  'gemini-3.1-pro-preview': 0.01,
  'gemini-4-argon': 0.015,

  // Image (USD / ảnh)
  'ffmpeg-real-composite': 0,
  'photoroom-bg-remove': 0.02,
  'fal-flux-kontext': 0.04,
  'gemini-3.1-flash-image': 0.04,
  'claid-ai-studio': 0.06,
  'gemini-nano-banana-2.1': 0.08,
  'gemini-3-pro-image': 0.15,

  // Video (USD / giây)
  'ffmpeg-bokeh-cinema': 0,
  'fal-wan-i2v': 0.05,
  'fal-kling-turbo': 0.07,
  'fal-seedance-pro': 0.15,
  'veo-3.1-fast-generate-001': 0.15,
  'fal-kling-pro': 0.24,
  'gemini-omni-1.2-flash': 0.25,
  'veo-3.1-generate-001': 0.40,

  // TTS (USD / video)
  'windows-sapi-vi': 0,
  'google-vi-natural': 0,
  'sidecar-kokoro': 0,
  'voicestudio-voxcpm2': 0,
  'sidecar-voxcpm2': 0,
  'fpt-vi': 0.006,
  'vbee-vi': 0.01,
  'gemini-3.8-flash-tts': 0.02,
  'elevenlabs-v3': 0.05
};

export const DEFAULT_USD_TO_VND = Number(process.env.USD_TO_VND) || 25500;

function roundUsd(v) {
  return Math.round(Number(v || 0) * 100) / 100;
}

export function usdToVnd(usd, rate = DEFAULT_USD_TO_VND) {
  return Math.round(Number(usd || 0) * Number(rate || DEFAULT_USD_TO_VND));
}

export function estimateTaskTokens({ step, model = '', units = 1 } = {}) {
  const m = String(model || '').toLowerCase();
  if (!m || m.startsWith('local-') || m.startsWith('ollama:') || m.startsWith('ffmpeg-') || m.startsWith('windows-') || m.startsWith('google-vi-') || m.startsWith('sidecar-') || m.startsWith('voicestudio-')) {
    return 0;
  }
  if (step === 'llm') return 5000;
  if (step === 'keyframe') return m.includes('gemini') ? Math.round(units * 1500) : 0;
  if (step === 'video') return m.includes('gemini') || m.includes('veo') ? Math.round(units * 260) : 0;
  if (step === 'tts') return 450;
  return 0;
}

export function estimateAiCost({
  llmModel = '',
  imageModel = 'ffmpeg-real-composite',
  videoModel = 'ffmpeg-bokeh-cinema',
  ttsModel = 'google-vi-natural',
  aiScenes = [],
  keyframes = 0,
  usdToVndRate = DEFAULT_USD_TO_VND
} = {}) {
  const items = [];
  const rate = Number(usdToVndRate) || DEFAULT_USD_TO_VND;

  if (llmModel) {
    const unitPrice = PRICE_TABLE_USD[llmModel] ?? 0;
    const usd = roundUsd(unitPrice);
    items.push({
      step: 'llm',
      label: 'Kịch bản & Hook (LLM)',
      model: llmModel,
      units: 1,
      unitLabel: '1 lần',
      tokens: estimateTaskTokens({ step: 'llm', model: llmModel, units: 1 }),
      usd,
      vnd: usdToVnd(usd, rate)
    });
  }

  if (keyframes > 0) {
    const unitPrice = PRICE_TABLE_USD[imageModel] ?? 0;
    const usd = roundUsd(keyframes * unitPrice);
    items.push({
      step: 'keyframe',
      label: 'Tạo/Ghép ảnh Keyframe',
      model: imageModel,
      units: keyframes,
      unitLabel: `${keyframes} ảnh`,
      tokens: estimateTaskTokens({ step: 'keyframe', model: imageModel, units: keyframes }),
      usd,
      vnd: usdToVnd(usd, rate)
    });
  }

  const totalSec = (aiScenes || []).reduce((sum, s) => sum + Math.max(0, Number(s?.durationSec || 0)), 0);
  if (totalSec > 0) {
    const unitPrice = PRICE_TABLE_USD[videoModel] ?? 0;
    const usd = roundUsd(totalSec * unitPrice);
    items.push({
      step: 'video',
      label: 'Tạo chuyển động Video AI',
      model: videoModel,
      units: totalSec,
      unitLabel: `${totalSec}s`,
      tokens: estimateTaskTokens({ step: 'video', model: videoModel, units: totalSec }),
      usd,
      vnd: usdToVnd(usd, rate)
    });
  }

  if (ttsModel) {
    const unitPrice = PRICE_TABLE_USD[ttsModel] ?? 0;
    const usd = roundUsd(unitPrice);
    items.push({
      step: 'tts',
      label: 'Sinh giọng đọc (TTS)',
      model: ttsModel,
      units: 1,
      unitLabel: '1 video',
      tokens: estimateTaskTokens({ step: 'tts', model: ttsModel, units: 1 }),
      usd,
      vnd: usdToVnd(usd, rate)
    });
  }

  const totalUsd = roundUsd(items.reduce((sum, it) => sum + it.usd, 0));
  const totalVnd = usdToVnd(totalUsd, rate);
  const totalTokens = items.reduce((sum, it) => sum + Number(it.tokens || 0), 0);
  return { items, totalUsd, totalVnd, totalTokens, usdToVnd: rate };
}

// Số giây Fal thực sự tính tiền cho 1 clip: Kling làm tròn 5s/10s (cùng quy tắc fal-client.mjs),
// Wan 2.2 I2V không nhận tham số thời lượng nên luôn trả 1 clip mặc định ~5s.
export function falBilledSeconds(durationSec, modelKey = 'fal-kling-turbo') {
  if (modelKey === 'fal-wan-i2v') return 5;
  return Number(durationSec) >= 8 ? 10 : 5;
}

// Ước tính chi phí 1 video cho Dashboard: N cảnh AI, mỗi cảnh 1 keyframe + clip Fal (Fal tính tròn 5s/clip).
export function estimateVideoCost({
  llmModel = '',
  imageModel = 'ffmpeg-real-composite',
  videoModel = 'ffmpeg-bokeh-cinema',
  ttsModel = 'google-vi-natural',
  aiSceneCount = 1,
  sceneSec = 5,
  maxUsd = 0.5,
  usdToVndRate = DEFAULT_USD_TO_VND
} = {}) {
  const n = Math.min(8, Math.max(0, Math.round(Number(aiSceneCount) || 0)));
  const sec = Math.max(1, Number(sceneSec) || 5);
  const est = estimateAiCost({
    llmModel,
    imageModel,
    videoModel,
    ttsModel,
    aiScenes: Array.from({ length: n }, () => ({ durationSec: sec })),
    keyframes: n,
    usdToVndRate
  });
  const limit = Number.isFinite(Number(maxUsd)) ? Number(maxUsd) : 0.5;
  return {
    ...est,
    aiSceneCount: n,
    sceneSec: sec,
    maxUsd: limit,
    maxVnd: usdToVnd(limit, est.usdToVnd),
    withinBudget: est.totalUsd <= limit
  };
}

// Chuẩn hóa 2 trường kiểm soát chi phí gửi từ Dashboard; giá trị trống/sai thì giữ cấu hình cũ.
export function normalizeCostSettings(input = {}, current = {}) {
  const count = Number(input.selectiveAiCount);
  const rawBudget = input.maxCostUsdPerVideo;
  const budget = rawBudget === '' || rawBudget === null || rawBudget === undefined ? NaN : Number(rawBudget);
  return {
    selectiveAiCount: Number.isInteger(count) && count >= 1 && count <= 8 ? count : (current.selectiveAiCount ?? 1),
    maxCostUsdPerVideo:
      Number.isFinite(budget) && budget >= 0 && budget <= 20
        ? Math.round(budget * 100) / 100
        : (current.maxCostUsdPerVideo ?? 0.5)
  };
}

export function assertWithinBudget(estimate, maxUsd = 0.5) {
  const total = Number(estimate?.totalUsd || 0);
  const limit = Number(maxUsd ?? 0.5);
  if (total > limit) {
    throw new Error(`Vượt ngân sách: ước tính $${total} > $${limit} / video`);
  }
}

export function recordCost(campaignDir, item) {
  const outDir = path.join(campaignDir, 'out');
  fs.mkdirSync(outDir, { recursive: true });
  const ledgerPath = path.join(outDir, 'cost-ledger.jsonl');
  const entry = {
    ts: new Date().toISOString(),
    ...item
  };
  fs.appendFileSync(ledgerPath, JSON.stringify(entry) + '\n', 'utf8');
  return ledgerPath;
}
