// Auto-QC Vision Gate — Kiểm duyệt tự động ảnh Keyframe AI theo 4 tiêu chí:
// 1. Product Fidelity (hình dáng, logo, màu sắc, tỷ lệ sản phẩm)
// 2. Face & Outfit Match (khuôn mặt MC, giới tính, trang phục — hoặc không thừa mặt MC ở cảnh Macro)
// 3. Background & Props Match (khớp bối cảnh, ánh sáng, đạo cụ của Cảnh 1 / World Bible)
// 4. Hand Anatomy (5 ngón tay tự nhiên, không xuyên vật thể)
// Kiểm tra kỹ thuật cục bộ không thay thế chấm điểm thị giác.

import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { generateJson, DEFAULT_MODEL } from './gemini-client.mjs';

const ROOT = process.cwd();
export const DEFAULT_QC_THRESHOLD = 85;

function guessMime(filePath) {
  const ext = path.extname(String(filePath || '')).toLowerCase();
  if (ext === '.png') return 'image/png';
  if (ext === '.webp') return 'image/webp';
  return 'image/jpeg';
}

function toInlineImage(absPath) {
  if (!absPath || !fs.existsSync(absPath)) return null;
  return {
    type: 'image',
    data: fs.readFileSync(absPath).toString('base64'),
    mime_type: guessMime(absPath)
  };
}

function loadGeminiKeySafe(root = ROOT) {
  if (process.env.GEMINI_API_KEY) return process.env.GEMINI_API_KEY.trim();
  const envPath = path.join(root, '.env');
  if (fs.existsSync(envPath)) {
    const m = fs.readFileSync(envPath, 'utf8').match(/^GEMINI_API_KEY\s*=\s*["']?([^\r\n"']+)/m);
    if (m?.[1]) return m[1].trim();
  }
  const cfgPath = path.join(root, 'assets', 'brand-kit', 'ai-config.json');
  if (fs.existsSync(cfgPath)) {
    try {
      const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
      if (cfg.geminiApiKey) return String(cfg.geminiApiKey).trim();
    } catch { /* ignore */ }
  }
  return '';
}

export function inspectImageLocally(imgAbs) {
  if (!imgAbs || !fs.existsSync(imgAbs)) {
    return { ok: false, width: 0, height: 0, sizeBytes: 0, issues: ['Không tìm thấy file ảnh keyframe vừa tạo.'] };
  }
  const sizeBytes = fs.statSync(imgAbs).size;
  if (sizeBytes < 1024) {
    return { ok: false, width: 0, height: 0, sizeBytes, issues: [`Ảnh quá nhỏ (${sizeBytes} bytes), có thể bị hỏng.`] };
  }
  try {
    const out = execFileSync(
      'ffprobe',
      ['-v', 'quiet', '-print_format', 'json', '-show_streams', imgAbs],
      { encoding: 'utf8' }
    );
    const info = JSON.parse(out);
    const v = (info.streams || []).find((s) => s.codec_type === 'video');
    const width = Number(v?.width || 0);
    const height = Number(v?.height || 0);
    if (width < 256 || height < 256) {
      return { ok: false, width, height, sizeBytes, issues: [`Độ phân giải ảnh quá thấp (${width}x${height}).`] };
    }
    return { ok: true, width, height, sizeBytes, issues: [] };
  } catch {
    return { ok: true, width: 0, height: 0, sizeBytes, issues: [] };
  }
}

export function shouldRetryKeyframe(qcReport, threshold = DEFAULT_QC_THRESHOLD) {
  if (!qcReport) return false;
  if (qcReport.evaluated !== true) return false;
  if (qcReport.passed) return false;
  const minScore = Number(qcReport.minScore ?? 0);
  return minScore < threshold && Boolean(String(qcReport.fixDirective || '').trim());
}

export function applyVisionQcReport(scene, qcReport, autoApprove = false) {
  scene.qcReport = qcReport;
  if (qcReport?.evaluated === false) {
    scene.qcStatus = 'pending';
  } else if (autoApprove) {
    scene.qcStatus = qcReport?.evaluated !== false && qcReport?.passed === true ? 'approved' : 'pending';
  }
  return scene;
}

function unscoredQcResult(note, threshold) {
  return {
    source: 'chua-cham',
    evaluated: false,
    checkedAt: new Date().toISOString(),
    threshold,
    passed: false,
    minScore: null,
    avgScore: null,
    scores: null,
    note
  };
}

export async function evaluateKeyframeWithVision({
  generatedImgAbs,
  productImgAbs = '',
  charImgAbs = '',
  scene1ImgAbs = '',
  scene = {},
  product = {},
  character = {},
  flowLock = {},
  isProductOnly = false,
  threshold = DEFAULT_QC_THRESHOLD,
  apiKey, // không truyền → tự lấy GEMINI_API_KEY; truyền '' → không gọi mạng và trả CHƯA CHẤM
  root = ROOT,
  generateJsonFn = generateJson
} = {}) {
  const localCheck = inspectImageLocally(generatedImgAbs);
  if (!localCheck.ok) {
    return {
      source: 'local-heuristic',
      evaluated: false,
      checkedAt: new Date().toISOString(),
      threshold,
      passed: false,
      minScore: 0,
      avgScore: 0,
      scores: { productFidelity: 0, faceAndOutfitMatch: 0, backgroundAndPropsMatch: 0, handAnatomy: 0 },
      issues: localCheck.issues,
      fixDirective: 'Regenerate a clean, high-resolution, properly framed commercial keyframe matching all reference images.'
    };
  }

  // Truyền apiKey '' sẽ không tự đọc key cấu hình; điều này giữ các test và luồng gọi $0 an toàn.
  const key = apiKey === undefined || apiKey === null ? loadGeminiKeySafe(root) : String(apiKey).trim();
  if (!key) return unscoredQcResult('CHƯA CHẤM (cần GEMINI_API_KEY): chưa cấu hình khóa GEMINI_API_KEY.', threshold);

  const genPart = toInlineImage(generatedImgAbs);
  if (!genPart) {
    return {
      source: 'local-heuristic',
      evaluated: false,
      checkedAt: new Date().toISOString(),
      threshold,
      passed: false,
      minScore: 0,
      avgScore: 0,
      scores: { productFidelity: 0, faceAndOutfitMatch: 0, backgroundAndPropsMatch: 0, handAnatomy: 0 },
      issues: ['Không đọc được file ảnh keyframe vừa tạo.'],
      fixDirective: 'Regenerate a clean, high-resolution, properly framed commercial keyframe matching all reference images.'
    };
  }

  const prodPart = toInlineImage(productImgAbs);
  if (!prodPart) return unscoredQcResult('CHƯA CHẤM: thiếu ảnh tham chiếu sản phẩm để đối chiếu.', threshold);
  const charPart = !isProductOnly ? toInlineImage(charImgAbs) : null;
  if (!isProductOnly && !charPart) return unscoredQcResult('CHƯA CHẤM: thiếu ảnh tham chiếu nhân vật để đối chiếu.', threshold);
  const s1Part = scene1ImgAbs && path.resolve(scene1ImgAbs) !== path.resolve(generatedImgAbs) ? toInlineImage(scene1ImgAbs) : null;
  if (scene1ImgAbs && path.resolve(scene1ImgAbs) !== path.resolve(generatedImgAbs) && !s1Part) {
    return unscoredQcResult('CHƯA CHẤM: thiếu ảnh tham chiếu bối cảnh đã khóa.', threshold);
  }

  const parts = [genPart, prodPart];
  const labels = ['Image #1 = CANDIDATE GENERATED KEYFRAME TO AUDIT'];
  labels.push(`Image #${parts.length} = ORIGINAL GROUND-TRUTH PRODUCT "${product.name || 'Product'}"`);
  if (charPart) {
    parts.push(charPart);
    labels.push(`Image #${parts.length} = ORIGINAL MC IDENTITY "${character.name || 'Presenter'}"`);
  }
  if (s1Part) {
    parts.push(s1Part);
    labels.push(`Image #${parts.length} = SCENE 1 LOCKED SET/LIGHTING/PROPS ANCHOR`);
  }

  const prompt = `You are a strict commercial TVC Quality Control supervisor.
Compare Image #1 (CANDIDATE) against the reference images:
${labels.join('\n')}

Context:
- Scene type: ${scene.type || 'ai-lifestyle'} (productOnlyMacro=${isProductOnly})
- Expected product immutable features: ${(product.immutableFeatures || []).join('; ') || product.name || 'exact product'}
- Locked outfit: ${flowLock.characterOutfitProfile || 'exact original outfit'}
- Locked environment & props: ${flowLock.environmentBible || ''} ${flowLock.propsBible || ''}

Score each criterion strictly from 0 to 100:
1. "productFidelity": exact shape, proportions, colors, material, logo & text fidelity vs original product (deduct heavily for warped logo, wrong color, melted packaging, wrong scale).
2. "faceAndOutfitMatch": ${
    isProductOnly
      ? 'for product-only macro shot, score 100 if no unwanted presenter face intrudes; deduct if an unwanted human face covers the frame.'
      : 'exact MC face identity, gender, hairstyle, and outfit match vs MC reference (zero face morphing, zero outfit change).'
  }
3. "backgroundAndPropsMatch": room architecture, lighting color temperature, and stationary props consistency vs Scene 1 anchor / World Bible.
4. "handAnatomy": natural 5-finger hands and realistic physical grip without clipping (score 95+ if no hands visible).

Also return:
- "issues": array of concise Vietnamese defect descriptions (empty array if all >= ${threshold}).
- "fixDirective": 1 concise English corrective instruction (<= 35 words) specifying exactly what to fix if any score < ${threshold}, or empty string if passed.`;

  parts.push({ type: 'text', text: prompt });

  try {
    const res = await generateJsonFn(key, {
      model: DEFAULT_MODEL,
      systemInstruction: 'Strict visual QC inspector for e-commerce video production. Return strict JSON only.',
      input: parts,
      schema: {
        type: 'object',
        properties: {
          productFidelity: { type: 'integer' },
          faceAndOutfitMatch: { type: 'integer' },
          backgroundAndPropsMatch: { type: 'integer' },
          handAnatomy: { type: 'integer' },
          issues: { type: 'array', items: { type: 'string' } },
          fixDirective: { type: 'string' }
        },
        required: ['productFidelity', 'faceAndOutfitMatch', 'backgroundAndPropsMatch', 'handAnatomy', 'issues', 'fixDirective']
      }
    });

    const clamp = (v) => Math.max(0, Math.min(100, Math.round(Number(v) || 0)));
    const scores = {
      productFidelity: clamp(res.productFidelity),
      faceAndOutfitMatch: clamp(res.faceAndOutfitMatch),
      backgroundAndPropsMatch: clamp(res.backgroundAndPropsMatch),
      handAnatomy: clamp(res.handAnatomy)
    };
    const vals = Object.values(scores);
    const minScore = Math.min(...vals);
    const avgScore = Math.round(vals.reduce((a, b) => a + b, 0) / vals.length);

    return {
      source: 'gemini-vision',
      checkedAt: new Date().toISOString(),
      threshold,
      passed: minScore >= threshold,
      minScore,
      avgScore,
      scores,
      evaluated: true,
      issues: Array.isArray(res.issues) ? res.issues.filter(Boolean) : [],
      fixDirective: String(res.fixDirective || '').trim()
    };
  } catch (err) {
    return unscoredQcResult(`CHƯA CHẤM: lỗi khi gọi Vision QC (${String(err?.message || err)}).`, threshold);
  }
}
