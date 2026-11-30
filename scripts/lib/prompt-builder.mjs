import fs from 'node:fs';
import path from 'node:path';
import { CATEGORY_PRESETS, STYLE_PRESETS } from './video-remake.mjs';

export { CATEGORY_PRESETS, STYLE_PRESETS };

export const DEFAULT_NEGATIVE =
  'warped logo, distorted brand text, altered product colors, melted packaging, extra fingers, missing fingers, unnatural grip, face morphing, plastic skin, blurry product edges, random text overlays';

export function readJson(filePath) {
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

export const CAMERA_PRESETS = {
  'hook-eye-level': 'Eye-level medium close-up shot, 50mm prime lens, f/1.8 shallow depth of field, subtle slow dolly-in to capture attention in the first 3 seconds',
  'ugc-handheld': 'Natural handheld UGC lifestyle shot, 35mm lens, gentle organic camera movement, warm sunlit indoor ambiance',
  'macro-product': 'Ultra-sharp macro close-up shot, 85mm f/2.8 lens, smooth slow pan across product surface texture and engraved logo, studio rim lighting',
  'split-comparison': 'Clean commercial studio framing, balanced two-shot composition showing character and product clearly, crisp commercial lighting',
  'cta-hero': 'Hero product showcase shot, dynamic slow push-in, warm golden studio backlight with clean negative space for price badge'
};

export const SFX_PRESETS = {
  'hook-eye-level': 'Crisp subtle studio whoosh transition, natural room tone, clear warm spoken voice',
  'ugc-handheld': 'Subtle tactile sound of hands holding the product, gentle natural click, warm acoustic background hum',
  'macro-product': 'Delicate metallic shimmer, crisp studio foley detail, clean room ambiance',
  'cta-hero': 'Upbeat modern commercial chime, confident spoken call-to-action, warm background music swell'
};

export const MUSE_STYLE_PRESETS = {
  'tvc-studio-luxury': {
    id: 'tvc-studio-luxury',
    label: '💎 TVC Studio Sang Trọng (Bokeh Vàng Ấm)',
    stylePrompt:
      'High-end commercial TVC lighting, warm golden rim light, ARRI Alexa / Sony Venice cinema color science, 85mm f/1.4 creamy bokeh, ultra-sharp product texture',
    ffmpegEq: 'brightness=-0.26:saturation=0.92:contrast=1.08'
  },
  'warm-lifestyle': {
    id: 'warm-lifestyle',
    label: '☀️ Lifestyle Đời Thường Tự Nhiên (Nắng Sớm)',
    stylePrompt:
      'Natural morning window sunlight, soft organic shadows, authentic UGC lifestyle color grade, Fujifilm Eterna warm film tone, realistic skin texture',
    ffmpegEq: 'brightness=-0.22:saturation=1.02:contrast=1.04'
  },
  'clean-shopee-mall': {
    id: 'clean-shopee-mall',
    label: '🛍️ Shopee Mall Sắc Nét (Sáng Rõ Chi Tiết)',
    stylePrompt:
      'Ultra-clean e-commerce studio softbox lighting, neutral 5600K daylight balance, crisp product edge definition, zero color cast on product label',
    ffmpegEq: 'brightness=-0.18:saturation=0.96:contrast=1.10'
  },
  'tiktok-viral-contrast': {
    id: 'tiktok-viral-contrast',
    label: '🔥 TikTok High-Retention (Tương Phản Ấn Tượng)',
    stylePrompt:
      'Punchy high-contrast social commercial look, dramatic studio key light with subtle teal-amber depth separation, razor-sharp subject focus',
    ffmpegEq: 'brightness=-0.28:saturation=1.10:contrast=1.14'
  }
};

// Live Color Grading LUTs kế thừa từ FLOW (chạy bằng FFmpeg eq/colorbalance thay vì JS pixel loop — nhanh & mượt 30fps)
export const LIVE_LUT_PRESETS = {
  none: {
    id: 'none',
    label: 'Mặc định (Giữ màu gốc sản phẩm 100%)',
    ffmpegFilter: ''
  },
  real_estate_warm: {
    id: 'real_estate_warm',
    label: '✨ Warm Luxury (Tông ấm sang trọng)',
    ffmpegFilter: 'colorbalance=rs=0.04:gs=0.015:bs=-0.03:rh=0.05:bh=-0.04,eq=contrast=1.04:saturation=1.04'
  },
  tech_crisp: {
    id: 'tech_crisp',
    label: '🧊 Tech Crisp (Sắc nét tương phản công nghệ)',
    ffmpegFilter: 'colorbalance=bs=0.04:bh=0.03:rs=-0.02,eq=contrast=1.10:saturation=1.02,unsharp=3:3:0.5:3:3:0.0'
  },
  kodak_2383: {
    id: 'kodak_2383',
    label: '🎞️ Kodak 2383 (Điện ảnh Teal & Orange)',
    ffmpegFilter: 'colorbalance=rs=-0.05:gs=0.02:bs=0.06:rh=0.07:gh=0.02:bh=-0.05,eq=contrast=1.08:saturation=1.06'
  }
};

export function inferLiveLut(lutId = 'none') {
  return LIVE_LUT_PRESETS[lutId] || LIVE_LUT_PRESETS.none;
}

export function inferCameraPreset(scene, idx = 0) {
  if (scene.cameraPreset && CAMERA_PRESETS[scene.cameraPreset]) {
    return CAMERA_PRESETS[scene.cameraPreset];
  }
  if (scene.type === 'real-product-closeup' || idx === 2) return CAMERA_PRESETS['macro-product'];
  if (scene.type === 'offer-cta' || idx === 3) return CAMERA_PRESETS['cta-hero'];
  if (idx === 1) return CAMERA_PRESETS['ugc-handheld'];
  return CAMERA_PRESETS['hook-eye-level'];
}

export function inferSfxPreset(scene, idx = 0) {
  if (scene.sfxPrompt) return scene.sfxPrompt;
  if (scene.type === 'real-product-closeup' || idx === 2) return SFX_PRESETS['macro-product'];
  if (scene.type === 'offer-cta' || idx === 3) return SFX_PRESETS['cta-hero'];
  if (idx === 1) return SFX_PRESETS['ugc-handheld'];
  return SFX_PRESETS['hook-eye-level'];
}

export function inferMuseStyle(scene, campaignStyleId = 'tvc-studio-luxury') {
  const key = scene.museStyle || campaignStyleId || 'tvc-studio-luxury';
  return MUSE_STYLE_PRESETS[key] || MUSE_STYLE_PRESETS['tvc-studio-luxury'];
}

/**
 * Đơn giản hóa cử chỉ tay khi sinh video (Hand Choreography Simplifier từ FLOW)
 * để giảm rủi ro biến dạng 5 ngón tay hoặc méo hình sản phẩm.
 */
function simplifyVideoAction(rawAction) {
  const cleaned = String(rawAction || 'Natural presenter speaking directly to camera')
    .replace(/["[\]{}]/g, '')
    .trim();
  if (cleaned.length <= 95) return cleaned;
  return cleaned.slice(0, 92).trim() + '...';
}

/**
 * Xác định cảnh chỉ tập trung đặc tả sản phẩm (Macro / Cận sản phẩm / POV không cần mặt MC).
 */
export function isProductFocusOnlyScene(scene = {}, idx = 0) {
  if (scene.excludeCharacterFace === true) return true;
  if (scene.type === 'real-product-closeup') return true;
  if (scene.cameraPreset === 'macro-product') return true;
  return false;
}

/**
 * Lập sơ đồ ánh xạ ảnh tham chiếu động (Dynamic REF MAP) khớp 100% thứ tự thực tế gửi lên API.
 * - Cảnh có MC: #1 MC Portrait -> #2 Sản phẩm chính -> #3 Cảnh 1 Anchor (từ cảnh 2+) -> #4 Đạo cụ/Trang phục -> Góc phụ SP -> Bối cảnh.
 * - Cảnh cận SP / Macro: LOẠI BỎ ảnh mặt MC, đẩy Sản phẩm lên #1 -> Cảnh 1 Anchor (ánh sáng/mặt bàn) -> Bối cảnh/Đạo cụ.
 * - Chế độ video: #1 First-Frame -> #2 End-Frame (nếu có) -> Last-Frame cảnh trước (nếu nối chuỗi) -> SP -> MC (nếu không macro).
 */
export function buildReferencePlan(
  scene = {},
  product = {},
  character = {},
  {
    campaign = null,
    campaignDir = '',
    sceneIdx = 0,
    mode = 'keyframe',
    keyframeAbs = '',
    endKeyframeAbs = '',
    prevLastFrameAbs = '',
    root = process.cwd(),
    maxRefs = 10
  } = {}
) {
  const items = [];
  const seen = new Set();
  const productOnly = isProductFocusOnlyScene(scene, sceneIdx);

  const pushUnique = (relOrAbs, role, label, baseDir = root) => {
    if (!relOrAbs) return;
    const abs = path.isAbsolute(relOrAbs) ? relOrAbs : path.join(baseDir, relOrAbs);
    const norm = path.resolve(abs);
    if (seen.has(norm) || !fs.existsSync(norm)) return;
    seen.add(norm);
    items.push({ index: items.length + 1, role, label, absPath: norm });
  };

  const charRels = Object.values(character?.referenceImages || {}).filter(Boolean);
  const prodRels = Object.values(product?.referenceImages || {}).filter(Boolean);
  const flowLock = campaign?.flowLock || {};
  const scene1Rel = sceneIdx > 0 ? campaign?.scenes?.[0]?.keyframeSrc || '' : '';

  if (mode === 'video') {
    pushUnique(keyframeAbs, 'first-frame', 'Exact Start Keyframe (Lock first-frame pixels & composition)', campaignDir || root);
    pushUnique(endKeyframeAbs, 'end-frame', 'Exact End Keyframe (Target motion destination)', campaignDir || root);
    if (prevLastFrameAbs) {
      pushUnique(prevLastFrameAbs, 'prev-last-frame', 'Previous Scene Last Frame (Continuity lighting & set anchor)', campaignDir || root);
    }
    if (prodRels[0]) {
      pushUnique(prodRels[0], 'product', `Exact Rigid Product "${product.name || 'Product'}" (1:1 shape, logo, colors)`, root);
    }
    if (!productOnly && charRels[0]) {
      pushUnique(charRels[0], 'character', `MC Identity "${character.name || 'Presenter'}" (Exact face & hair)`, root);
    }
    if (scene1Rel && campaignDir) {
      pushUnique(scene1Rel, 'scene1-anchor', 'Scene 1 Set Anchor (Locked room, lighting & props)', campaignDir);
    }
  } else {
    if (productOnly) {
      prodRels.forEach((rel, i) => {
        pushUnique(rel, 'product', `Exact Rigid Product "${product.name || 'Product'}" View #${i + 1} (1:1 shape, logo, surface)`, root);
      });
      if (scene1Rel && campaignDir) {
        pushUnique(scene1Rel, 'scene1-anchor', 'Scene 1 Environment Anchor (Match lighting, surface & props ONLY — no face)', campaignDir);
      }
      if (flowLock.backgroundImageSrc) {
        pushUnique(flowLock.backgroundImageSrc, 'background', 'Locked Background Room & Lighting Reference', root);
      }
      if (flowLock.propImageSrc && !flowLock.usePropAsOutfit) {
        pushUnique(flowLock.propImageSrc, 'prop', 'Locked Table/Set Props Reference', root);
      }
    } else {
      if (charRels[0]) {
        pushUnique(charRels[0], 'character', `MC Identity "${character.name || 'Presenter'}" (Primary face, hair & proportions)`, root);
      }
      if (prodRels[0]) {
        pushUnique(prodRels[0], 'product', `Exact Rigid Product "${product.name || 'Product'}" (1:1 shape, logo & colors)`, root);
      }
      if (scene1Rel && campaignDir) {
        pushUnique(scene1Rel, 'scene1-anchor', 'Scene 1 Master Continuity Anchor (Match exact room, lighting, outfit & props)', campaignDir);
      }
      if (flowLock.propImageSrc) {
        const propLabel = flowLock.usePropAsOutfit
          ? 'Outfit Garment Reference ONLY (Copy clothes only — STRICTLY IGNORE any face in this image)'
          : 'Locked Set Props & Accessories Reference';
        pushUnique(flowLock.propImageSrc, 'prop', propLabel, root);
      }
      if (flowLock.backgroundImageSrc) {
        pushUnique(flowLock.backgroundImageSrc, 'background', 'Locked Background Environment & Architecture Reference', root);
      }
      prodRels.slice(1).forEach((rel, i) => {
        pushUnique(rel, 'product-angle', `Product Multi-Angle View #${i + 2}`, root);
      });
      charRels.slice(1, 2).forEach((rel) => {
        pushUnique(rel, 'character-angle', 'MC Secondary Reference View', root);
      });
    }
  }

  const bounded = items.slice(0, maxRefs).map((it, idx) => ({ ...it, index: idx + 1 }));
  const refMapPrompt = bounded.length
    ? `[DYNAMIC REF MAP — STRICT SLOT BINDING]: ${bounded.map((it) => `Image #${it.index}=${it.label}`).join(' | ')}.`
    : '';

  return {
    items: bounded,
    absPaths: bounded.map((it) => it.absPath),
    refMapPrompt,
    productOnly
  };
}

/**
 * Xây dựng bộ Consistency Lock + World Bible thừa kế & nâng cấp từ FLOW
 * (Vision Profiling + Spatial Scale + Outfit Lock + Environment/Props Bible + Continuity Bridge + Scene-1 Anchor).
 */
export function buildFlowLockDirectives(flowLock = {}, product = {}, character = {}, idx = 0, scene = {}) {
  const productOnly = isProductFocusOnlyScene(scene, idx);
  const gender = flowLock.characterGenderProfile?.gender || flowLock.characterGender || '';
  const mcHeight = Number(flowLock.mcHeightCm || 168);
  const dims = flowLock.productDimensionsCm || {};
  const hasDims = Boolean(dims.length || dims.width || dims.height);

  const genderLock = productOnly
    ? '[PRODUCT-ONLY MACRO FOCUS]: Frame 100% on the exact rigid product and locked tabletop/lighting. Do NOT insert presenter face into this close-up shot.'
    : gender
    ? `[STRICT GENDER & IDENTITY LOCK]: Subject is strictly ${gender.toUpperCase()} matching MC Identity image in REF MAP. NEVER swap gender or face.`
    : '';

  const outfitDesc = String(flowLock.characterOutfitProfile || '').trim();
  let outfitLock = '';
  if (!productOnly) {
    if (flowLock.usePropAsOutfit) {
      outfitLock = `[PROP-BASED OUTFIT REPLACEMENT - ZERO FACE LEAKAGE]: Keep ONLY face, hair, and identity from MC Identity image. Replace clothing with exact outfit from Prop Reference (${outfitDesc || 'prop garment'}). STRICTLY IGNORE any human face in the Prop image.`;
    } else if (outfitDesc) {
      outfitLock = `[STRICT OUTFIT LOCK]: Keep identical clothing across all scenes (${outfitDesc}). Zero outfit drift.`;
    }
  }

  const geomDesc = String(flowLock.productGeometryProfile || '').trim();
  const geometryLock = geomDesc
    ? `[STRICT PRODUCT GEOMETRY LOCK]: ${geomDesc}. Rigid undistorted structure, 1:1 logo & finish.`
    : '';

  const placementMode = flowLock.productPlacementMode || 'smart_auto';
  const modeLabel =
    placementMode === 'in_place_replace'
      ? 'In-Place Replace (remove old object cleanly)'
      : placementMode === 'mc_hold'
      ? 'MC Holding / Direct Interaction'
      : 'Smart Auto Spatial Placement';
  const dimsText = hasDims
    ? ` Real dimensions: ${dims.length || '?'}x${dims.width || '?'}x${dims.height || '?'}cm vs ${mcHeight}cm MC.`
    : ` Relative scale anchored to ${mcHeight}cm MC.`;
  const spatialDesc = String(flowLock.spatialPlacementProfile || '').trim();
  const spatialLock =
    hasDims || spatialDesc || flowLock.productPlacementMode
      ? `[SMART SPATIAL PLACEMENT & 1:1 SCALE]: Mode=${modeLabel}.${dimsText}${spatialDesc ? ` ${spatialDesc}` : ''}`
      : '';

  // World Bible: khóa bất biến Bối cảnh & Đạo cụ cố định xuyên suốt toàn bộ các phân cảnh
  const envBible = String(flowLock.environmentBible || '').trim();
  const propsBible = String(flowLock.propsBible || '').trim();
  const worldParts = [];
  if (envBible) worldParts.push(`Fixed Set & Lighting: ${envBible}`);
  if (propsBible) worldParts.push(`Fixed Props Inventory: ${propsBible}`);
  const worldBibleLock = worldParts.length
    ? `[WORLD BIBLE — LOCKED SET & PROPS]: ${worldParts.join('. ')}. Keep identical room architecture, key-light direction, color temperature, and props across every cut — do NOT add, remove, or relocate props.`
    : '';

  // Continuity Bridge: cầu nối logic nhân quả giữa Cảnh N-1 -> N -> N+1
  const bridge = scene?.continuityBridge || {};
  const bridgeParts = [];
  if (bridge.fromPrev) bridgeParts.push(`From prev scene: ${bridge.fromPrev}`);
  if (bridge.productPosition) bridgeParts.push(`Product position: ${bridge.productPosition}`);
  if (bridge.propsPresent) bridgeParts.push(`Props present: ${bridge.propsPresent}`);
  if (bridge.endState) bridgeParts.push(`End pose/state: ${bridge.endState}`);
  const continuityBridgeLock = bridgeParts.length
    ? `[SCENE CONTINUITY BRIDGE]: ${bridgeParts.join(' | ')}.`
    : '';

  const voiceProfile = String(flowLock.characterVoiceProfile || '').trim();
  const voiceLock = voiceProfile
    ? `[STRICT VOICE TIMBRE LOCK]: ${voiceProfile}. Single consistent speaker voice, close studio mic, no echo.`
    : '';

  const scene1Anchor =
    idx > 0
      ? `[MASTER SCENE-1 CONTINUITY ANCHOR]: Scene #${idx + 1} MUST match Scene 1 lighting, room background, props placement${productOnly ? '' : ', outfit'}, and color temperature.`
      : '';

  // Ảnh tĩnh: LOẠI BỎ hành động động (nháy mắt / nhịp thở) và giữ môi tự nhiên để First-Frame sạch khi tạo video lip-sync
  const deAiImage =
    flowLock.deAiRealismEnabled !== false
      ? `[ULTRA-REALISM STILL OPTICS]: RAW 35mm cinema still texture, natural skin pores and fabric grain, crisp optical focus, zero plastic AI skin${productOnly ? '.' : ', relaxed closed lips or gentle natural smile (clean first-frame anchor).'}`
      : '';
  const deAiVideo =
    flowLock.deAiRealismEnabled !== false
      ? '[SUBTLE DE-AI PRESERVATION]: Natural 35mm texture, biological eye blink and subtle chest breathing, zero facial or product geometry distortion.'
      : '';

  const handLock =
    '[ANATOMICAL 5-FINGER GRIP & RIGID BODY]: 5 anatomically correct fingers, solid physical grip, slow smooth motion, zero product warp.';

  return {
    productOnly,
    genderLock,
    outfitLock,
    geometryLock,
    spatialLock,
    worldBibleLock,
    continuityBridgeLock,
    voiceLock,
    scene1Anchor,
    deAiImage,
    deAiVideo,
    handLock
  };
}

export function buildScenePrompt(
  scene,
  product,
  character,
  idx = 0,
  campaignStyleId = 'tvc-studio-luxury',
  flowLock = {},
  options = {}
) {
  const productLock = (product.immutableFeatures || []).join('; ');
  const forbidden = (product.forbiddenChanges || []).join('; ');
  const charLock = (character.immutableTraits || []).join('; ');
  const cameraSpec = inferCameraPreset(scene, idx);
  const sfxSpec = inferSfxPreset(scene, idx);
  const museStyle = inferMuseStyle(scene, campaignStyleId);
  const industryLabel = CATEGORY_PRESETS[scene.category || product.category] || '';
  const toneStyle = STYLE_PRESETS[scene.style || product.style] || null;
  const industryCue = industryLabel ? ` Category context: ${industryLabel}.` : '';
  const toneCue = toneStyle ? ` Visual style: ${toneStyle.prompt}.` : '';
  const dialogueVi = (scene.subtitle || '').trim();
  const locks = buildFlowLockDirectives(flowLock, product, character, idx, scene);
  const refMapLine = String(options.refMapPrompt || '').trim();
  const videoRefMapLine = String(options.videoRefMapPrompt || refMapLine).trim();
  const qcFixLine = options.qcFixDirective ? `[AUTO-QC MANDATORY FIX]: ${String(options.qcFixDirective).trim()}` : '';

  // 1. Prompt chuẩn Muse AI / Google Whisk 3-Slot (Subject + Scene + Style)
  const whisk3SlotPrompt = [
    `[MUSE AI / GOOGLE WHISK 3-SLOT REMIX — 9:16 VERTICAL]`,
    refMapLine,
    locks.productOnly
      ? `• [SLOT 1 - SUBJECT (Sản phẩm khóa cứng 100% — Không mặt MC)]: ${product.name} (${productLock}). ${locks.genderLock} ${locks.geometryLock}`.trim()
      : `• [SLOT 1 - SUBJECT (Chủ thể khóa cứng 100%)]: ${character.name} (${charLock}) holding/presenting ${product.name} (${productLock}). ${locks.genderLock} ${locks.outfitLock} ${locks.geometryLock}`.trim(),
    `• [SLOT 2 - SCENE (Bối cảnh, Đạo cụ & Hành động)]: ${scene.setting || 'Modern clean studio/lifestyle backdrop'}.${industryCue} ${locks.spatialLock} ${locks.worldBibleLock} ${locks.continuityBridgeLock} Action: ${scene.visualAction}`.trim(),
    `• [SLOT 3 - STYLE (Ánh sáng & Màu phim)]: ${museStyle.stylePrompt}.${toneCue} ${locks.deAiImage} Camera: ${cameraSpec}.`.trim(),
    locks.scene1Anchor,
    `• [STRICT NEGATIVE]: ${DEFAULT_NEGATIVE}. ${forbidden}.`
  ].filter(Boolean).join('\n');

  const keyframePrompt = [
    qcFixLine,
    refMapLine,
    `Commercial e-commerce still photography, 4K photorealistic, ${museStyle.stylePrompt}.`,
    locks.deAiImage,
    locks.productOnly
      ? locks.genderLock
      : `Subject (MC Identity): ${character.name} — ${charLock}. ${locks.genderLock} ${locks.outfitLock}`.trim(),
    `Product (Rigid 1:1 Ingredient): ${product.name} (${productLock}). ${locks.geometryLock}`.trim(),
    locks.spatialLock,
    locks.worldBibleLock,
    locks.continuityBridgeLock,
    locks.scene1Anchor,
    `Camera & Framing: ${cameraSpec}.`,
    `Key Still Pose & Composition: ${scene.visualAction}`,
    locks.handLock,
    `Setting: ${scene.setting || 'Bright modern lifestyle studio setting'}.`,
    `Strict constraints: Preserve 100% exact product geometry, logo, label typography, and color finish from the product reference image. ${forbidden}.`,
    `Negative: ${DEFAULT_NEGATIVE}`
  ].filter(Boolean).join('\n');

  // 2. Prompt chuẩn Veo 3.1 (Đưa Action + Dialogue + Camera lên vị trí ưu tiên — KHÔNG BAO GIỜ bị cắt cụt!)
  const veo3Prompt = [
    `[VEO 3.1 + WORLD LOCK FRAMES-TO-VIDEO — 9:16 VERTICAL 1080p]`,
    videoRefMapLine ? `• ${videoRefMapLine}` : '',
    `• Camera & Lens: ${cameraSpec}.`,
    `• Scene Action (${scene.durationSec || 4}s): ${simplifyVideoAction(scene.visualAction)}`,
    dialogueVi
      ? `• Native Audio & Lip-Sync Dialogue (Vietnamese): Character speaks naturally in Vietnamese with accurate lip-sync: "${dialogueVi}"`
      : `• Native Audio: No spoken dialogue.`,
    locks.voiceLock ? `• ${locks.voiceLock}` : '',
    locks.productOnly
      ? `• ${locks.genderLock}`
      : `• Character Lock: ${character.name} (${charLock}). ${locks.genderLock} ${locks.outfitLock}`.trim(),
    `• Product Ingredient Lock: ${product.name} (${productLock}). ${locks.geometryLock}`.trim(),
    locks.spatialLock ? `• ${locks.spatialLock}` : '',
    locks.worldBibleLock ? `• ${locks.worldBibleLock}` : '',
    locks.continuityBridgeLock ? `• ${locks.continuityBridgeLock}` : '',
    locks.scene1Anchor ? `• ${locks.scene1Anchor}` : '',
    `• Frame Continuity (Start -> End Frame): Smooth controlled motion from Start Keyframe to End Keyframe over ${scene.durationSec || 4}s. ${locks.handLock} ${locks.deAiVideo}`,
    `• Style & Color Grade: ${museStyle.stylePrompt}.`,
    `• Sound Effects (SFX) & Ambience: ${sfxSpec}.`,
    `• Strict Negative Constraints: ${DEFAULT_NEGATIVE}. ${forbidden}.`
  ].filter(Boolean).join('\n');

  // 2b. Compact Motion-Only Prompt (Ưu tiên Action + Dialogue + Hand Lock lên ĐẦU — dành cho model giới hạn ký tự, giữ nguyên 100% lời thoại!)
  const compactMotionPrompt = [
    `First-Frame Lock (${scene.durationSec || 4}s 9:16): ${simplifyVideoAction(scene.visualAction)}.`,
    dialogueVi ? `Vietnamese lip-sync dialogue: "${dialogueVi}".` : '',
    `Camera: ${cameraSpec.split(',')[0]}.`,
    locks.productOnly
      ? `Keep exact rigid undistorted ${product.name}, logo & locked surface lighting (zero warp).`
      : `Keep exact face of ${character.name}, locked outfit, room/props & rigid undistorted ${product.name} (5-finger grip, zero logo warp).`,
    locks.voiceLock ? locks.voiceLock.slice(0, 120) : ''
  ].filter(Boolean).join(' ');

  // 3. Prompt chuẩn Gemini Omni 1.2 Flash (Reference-to-Video + Start/End Frame + 3s Motion Reference Video)
  const omniFlashR2VPrompt = [
    videoRefMapLine,
    `In a single continuous commercial shot (${scene.durationSec || 4}s, 9:16 portrait, 1080p, ${museStyle.stylePrompt}):`,
    locks.productOnly
      ? `Macro focus strictly on the exact product (${product.name}, ${productLock}) following the camera framing and pacing of the reference video.`
      : `The person (${character.name}, ${charLock}) holds and demonstrates the exact product (${product.name}, ${productLock}), following the camera framing and pacing of the 3-second reference video.`,
    locks.outfitLock,
    locks.spatialLock,
    locks.worldBibleLock,
    locks.continuityBridgeLock,
    `Action: ${simplifyVideoAction(scene.visualAction)}.`,
    `Camera: ${cameraSpec}.`,
    dialogueVi ? `Audio & Dialogue: Speaks clearly in Vietnamese with accurate lip-sync: "${dialogueVi}".` : `Audio: Subtle studio ambience, no dialogue.`,
    `Sound design: ${sfxSpec}. ${locks.handLock} ${locks.deAiVideo}`,
    `Strict 1:1 identity, locked room/props and product geometry preservation; no warped text, no extra fingers.`
  ].filter(Boolean).join(' ');

  return {
    whisk3SlotPrompt,
    keyframePrompt,
    videoPrompt: veo3Prompt,
    veo3Prompt,
    compactMotionPrompt,
    omniFlashR2VPrompt,
    cameraSpec,
    sfxSpec,
    museStyle,
    productOnly: locks.productOnly
  };
}
