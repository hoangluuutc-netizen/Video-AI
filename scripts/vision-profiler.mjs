// Gemini Vision Profiler (Kế thừa từ STUDIO MRLUU PRO — FLOW)
// Trích xuất hồ sơ Hình học Sản phẩm, Giới tính/Trang phục MC (Zero Face Leakage),
// và Bố trí Không gian tỷ lệ thực tế (cm) so với chiều cao MC.
// Hoạt động song song: dùng Gemini Vision khi có GEMINI_API_KEY, tự động fallback $0 từ metadata gốc khi không có key.

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { generateJson, DEFAULT_MODEL } from './lib/gemini-client.mjs';

const ROOT = process.cwd();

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

function loadGeminiKeySafe() {
  if (process.env.GEMINI_API_KEY) return process.env.GEMINI_API_KEY.trim();
  const envPath = path.join(ROOT, '.env');
  if (fs.existsSync(envPath)) {
    const m = fs.readFileSync(envPath, 'utf8').match(/^GEMINI_API_KEY\s*=\s*["']?([^\r\n"']+)/m);
    if (m?.[1]) return m[1].trim();
  }
  const cfgPath = path.join(ROOT, 'assets', 'brand-kit', 'ai-config.json');
  if (fs.existsSync(cfgPath)) {
    try {
      const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
      if (cfg.geminiApiKey) return String(cfg.geminiApiKey).trim();
    } catch { /* ignore */ }
  }
  return '';
}

export async function profileProductGeometry({ productImgAbs, product = {}, apiKey = '' } = {}) {
  const key = apiKey || loadGeminiKeySafe();
  const imgPart = toInlineImage(productImgAbs);

  // Fallback $0 ngoại tuyến từ product.json
  const fallbackGeom = [
    product.name || 'commercial product',
    ...(product.immutableFeatures || []).slice(0, 3)
  ].filter(Boolean).join(', ');

  if (!key || !imgPart) {
    return {
      source: 'local-fallback',
      productGeometryProfile: `Exact physical geometry of ${fallbackGeom}; rigid undistorted body, crisp brand mark and original surface finish.`,
      suggestedBackground: 'Clean sunlit modern studio tabletop with soft warm depth of field'
    };
  }

  const prompt = `Observe this e-commerce product photo carefully. Return pure JSON with:
- "geometryProfile": 1 concise English sentence describing exact physical shape, proportions, materials, colors, clasps/lids, and brand logo location for 1:1 rigid 3D locking.
- "suggestedBackground": 1 concise English phrase for the best commercial shooting background.`;

  try {
    const res = await generateJson(key, {
      model: DEFAULT_MODEL,
      systemInstruction: 'You are an industrial design and TVC art director. Return strict valid JSON only.',
      input: [imgPart, { type: 'text', text: prompt }],
      schema: {
        type: 'object',
        properties: {
          geometryProfile: { type: 'string' },
          suggestedBackground: { type: 'string' }
        },
        required: ['geometryProfile']
      }
    });
    return {
      source: 'gemini-vision',
      productGeometryProfile: String(res.geometryProfile || fallbackGeom).trim(),
      suggestedBackground: String(res.suggestedBackground || '').trim()
    };
  } catch (err) {
    return {
      source: 'local-fallback',
      warning: err.message,
      productGeometryProfile: `Exact physical geometry of ${fallbackGeom}; rigid undistorted body, crisp brand mark.`,
      suggestedBackground: 'Clean modern studio lighting'
    };
  }
}

export async function profileCharacterAndOutfit({
  charImgAbs = '',
  propImgAbs = '',
  usePropAsOutfit = false,
  character = {},
  apiKey = ''
} = {}) {
  const key = apiKey || loadGeminiKeySafe();
  const charPart = toInlineImage(charImgAbs);
  const propPart = toInlineImage(propImgAbs);

  const traits = (character.immutableTraits || []).join('; ');
  const combined = `${character.name || ''} ${traits}`;
  const isExplicitFemale = /(nữ|female|woman|girl|cô gái|chị gái)/i.test(combined);
  const isExplicitMale = /(\bnam\b|\bmale\b|\bman\b|\bboy\b|chàng trai|đàn ông|quý ông)/i.test(combined);
  const inferredGender = isExplicitFemale ? 'Nữ' : isExplicitMale ? 'Nam' : 'Nữ';

  if (!key || (!charPart && !propPart)) {
    return {
      source: 'local-fallback',
      characterGenderProfile: {
        gender: inferredGender,
        ageGroup: '22-32 tuổi',
        hairStyle: traits || 'Tóc tự nhiên theo ảnh gốc',
        details: traits || character.name || 'MC thật theo ảnh tham chiếu'
      },
      characterOutfitProfile: usePropAsOutfit
        ? 'Exact outfit garments shown in the Prop reference image (strictly ignoring any model face in prop image)'
        : (traits || 'Exact original outfit from the Character portrait reference image')
    };
  }

  let genderProfile = {
    gender: inferredGender,
    ageGroup: '22-32 tuổi',
    hairStyle: '',
    details: traits
  };
  let outfitProfile = '';

  if (charPart) {
    try {
      const g = await generateJson(key, {
        model: DEFAULT_MODEL,
        systemInstruction: 'Casting director analyzing MC identity. Return strict JSON only.',
        input: [
          charPart,
          {
            type: 'text',
            text: 'Identify exact biological gender ("Nam" or "Nữ"), estimated Vietnamese ageGroup, hairstyle in Vietnamese, and concise 1-sentence English outfit description ("outfitEn").'
          }
        ],
        schema: {
          type: 'object',
          properties: {
            gender: { type: 'string', enum: ['Nam', 'Nữ'] },
            ageGroup: { type: 'string' },
            hairStyle: { type: 'string' },
            details: { type: 'string' },
            outfitEn: { type: 'string' }
          },
          required: ['gender']
        }
      });
      genderProfile = {
        gender: g.gender === 'Nam' ? 'Nam' : 'Nữ',
        ageGroup: g.ageGroup || '22-32 tuổi',
        hairStyle: g.hairStyle || '',
        details: g.details || traits
      };
      if (g.outfitEn) outfitProfile = g.outfitEn.trim();
    } catch { /* fallback giữ nguyên */ }
  }

  // Nếu bật usePropAsOutfit và có ảnh đạo cụ -> trích xuất ĐỘC LẬP trang phục, BỎ QUA HOÀN TOÀN KHUÔN MẶT người mẫu đạo cụ
  if (usePropAsOutfit && propPart) {
    try {
      const o = await generateJson(key, {
        model: DEFAULT_MODEL,
        systemInstruction: 'Costume designer. Extract ONLY garments/outfit design. STRICTLY IGNORE any human face, hair, skin tone, or identity in the image.',
        input: [
          propPart,
          {
            type: 'text',
            text: 'Describe ONLY the clothing/outfit items (style, cuts, colors, fabric, sleeves, collar) in 1 concise English sentence as JSON {"outfitEn": "..."}. Zero face or person description.'
          }
        ],
        schema: {
          type: 'object',
          properties: { outfitEn: { type: 'string' } },
          required: ['outfitEn']
        }
      });
      if (o.outfitEn) outfitProfile = o.outfitEn.trim();
    } catch { /* ignore */ }
  }

  return {
    source: 'gemini-vision',
    characterGenderProfile: genderProfile,
    characterOutfitProfile: outfitProfile || 'Exact original outfit from the reference image'
  };
}

export async function profileSpatialPlacement({
  productImgAbs = '',
  bgImgAbs = '',
  productDimensionsCm = {},
  mcHeightCm = 168,
  placementMode = 'smart_auto',
  product = {},
  apiKey = ''
} = {}) {
  const key = apiKey || loadGeminiKeySafe();
  const dims = productDimensionsCm || {};
  const hasDims = Boolean(dims.length || dims.width || dims.height);
  const dimStr = hasDims
    ? `${dims.length || '?'}cm (L) x ${dims.width || '?'}cm (W) x ${dims.height || '?'}cm (H)`
    : 'natural real-world commercial scale';

  const modeHint =
    placementMode === 'in_place_replace'
      ? 'Replace existing item in background cleanly with zero duplicate objects'
      : placementMode === 'mc_hold'
      ? `Held naturally in the ${mcHeightCm}cm MC's hands with solid anatomical 5-finger grip`
      : `Positioned naturally on table/surface or held in hand at exact 1:1 scale relative to ${mcHeightCm}cm MC`;

  const fallbackRule = `${modeHint}. Physical dimensions: ${dimStr}. Match ambient light direction and soft realistic contact shadows.`;

  const prodPart = toInlineImage(productImgAbs);
  const bgPart = toInlineImage(bgImgAbs);
  if (!key || !prodPart || !bgPart) {
    return { source: 'local-fallback', spatialPlacementProfile: fallbackRule };
  }

  try {
    const res = await generateJson(key, {
      model: DEFAULT_MODEL,
      systemInstruction: '3D commercial lighting & spatial staging director. Return strict JSON only.',
      input: [
        prodPart,
        bgPart,
        {
          type: 'text',
          text: `Image 1 is product "${product.name || 'product'}" (dimensions: ${dimStr}). Image 2 is background. MC height: ${mcHeightCm}cm. Placement mode: ${placementMode}. Return JSON {"spatialRule": "1 concise English sentence (<=30 words) specifying realistic placement, scale relative to MC, lighting and contact shadows."}`
        }
      ],
      schema: {
        type: 'object',
        properties: { spatialRule: { type: 'string' } },
        required: ['spatialRule']
      }
    });
    return {
      source: 'gemini-vision',
      spatialPlacementProfile: String(res.spatialRule || fallbackRule).trim()
    };
  } catch (err) {
    return { source: 'local-fallback', warning: err.message, spatialPlacementProfile: fallbackRule };
  }
}

export async function runFullVisionProfile({ campaign = {}, product = {}, character = {}, root = ROOT } = {}) {
  const findFirst = (obj) => {
    for (const rel of Object.values(obj || {})) {
      if (!rel) continue;
      const abs = path.isAbsolute(rel) ? rel : path.join(root, rel);
      if (fs.existsSync(abs)) return abs;
    }
    return '';
  };

  const flowLock = campaign.flowLock || {};
  const prodAbs = findFirst(product.referenceImages);
  const charAbs = findFirst(character.referenceImages);
  const propAbs = flowLock.propImageSrc ? path.join(root, flowLock.propImageSrc) : '';
  const bgAbs = flowLock.backgroundImageSrc ? path.join(root, flowLock.backgroundImageSrc) : '';

  const [prodRes, charRes, spatialRes, worldRes] = await Promise.all([
    profileProductGeometry({ productImgAbs: prodAbs, product }),
    profileCharacterAndOutfit({
      charImgAbs: charAbs,
      propImgAbs: propAbs,
      usePropAsOutfit: Boolean(flowLock.usePropAsOutfit),
      character
    }),
    profileSpatialPlacement({
      productImgAbs: prodAbs,
      bgImgAbs: bgAbs,
      productDimensionsCm: flowLock.productDimensionsCm,
      mcHeightCm: Number(flowLock.mcHeightCm || 168),
      placementMode: flowLock.productPlacementMode || 'smart_auto',
      product
    }),
    profileWorldEnvironmentAndProps({
      bgImgAbs: bgAbs,
      propImgAbs: flowLock.usePropAsOutfit ? '' : propAbs,
      suggestedBackground: '',
      product
    })
  ]);

  return {
    source: prodRes.source === 'gemini-vision' || charRes.source === 'gemini-vision' || worldRes.source === 'gemini-vision' ? 'gemini-vision' : 'local-fallback',
    productGeometryProfile: prodRes.productGeometryProfile,
    suggestedBackground: prodRes.suggestedBackground,
    characterGenderProfile: charRes.characterGenderProfile,
    characterOutfitProfile: charRes.characterOutfitProfile,
    spatialPlacementProfile: spatialRes.spatialPlacementProfile,
    environmentBible: worldRes.environmentBible || prodRes.suggestedBackground || 'Clean sunlit modern studio with fixed soft key light and consistent color temperature',
    propsBible: worldRes.propsBible
  };
}

export async function profileWorldEnvironmentAndProps({
  bgImgAbs = '',
  propImgAbs = '',
  suggestedBackground = '',
  product = {},
  apiKey = ''
} = {}) {
  const key = apiKey || loadGeminiKeySafe();
  const bgPart = toInlineImage(bgImgAbs);
  const propPart = toInlineImage(propImgAbs);

  const fallbackEnv =
    suggestedBackground ||
    `Consistent commercial indoor studio set tailored for ${product.name || 'the product'}, fixed neutral 5200K key light from front-left, unchanged wall & tabletop architecture across all scenes`;
  const fallbackProps = propPart
    ? 'Keep the exact uploaded reference props stationary at fixed positions across all scenes without adding or removing objects'
    : 'Minimal clean tabletop with zero stray props added or removed between cuts';

  if (!key || (!bgPart && !propPart)) {
    return {
      source: 'local-fallback',
      environmentBible: fallbackEnv,
      propsBible: fallbackProps
    };
  }

  const parts = [];
  if (bgPart) parts.push(bgPart);
  if (propPart) parts.push(propPart);
  parts.push({
    type: 'text',
    text: 'Analyze these set/background and prop image(s). Return strict JSON with: {"environmentBible": "1 concise English sentence locking exact room architecture, wall color, key light direction, color temperature", "propsBible": "1 concise English sentence listing the exact stationary props and their placement so nothing changes across cuts."}'
  });

  try {
    const res = await generateJson(key, {
      model: DEFAULT_MODEL,
      systemInstruction: 'Production designer locking set continuity and prop inventory. Return strict JSON only.',
      input: parts,
      schema: {
        type: 'object',
        properties: {
          environmentBible: { type: 'string' },
          propsBible: { type: 'string' }
        },
        required: ['environmentBible', 'propsBible']
      }
    });
    return {
      source: 'gemini-vision',
      environmentBible: String(res.environmentBible || fallbackEnv).trim(),
      propsBible: String(res.propsBible || fallbackProps).trim()
    };
  } catch (err) {
    return {
      source: 'local-fallback',
      warning: err.message,
      environmentBible: fallbackEnv,
      propsBible: fallbackProps
    };
  }
}

const isCli = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isCli) {
  const campArg = process.argv[2] || 'campaigns/sample-campaign/campaign.json';
  const campAbs = path.isAbsolute(campArg) ? campArg : path.join(ROOT, campArg);
  const campaign = JSON.parse(fs.readFileSync(campAbs, 'utf8'));
  const product = JSON.parse(fs.readFileSync(path.join(ROOT, 'assets', 'products', campaign.productId, 'product.json'), 'utf8'));
  const character = JSON.parse(fs.readFileSync(path.join(ROOT, 'assets', 'characters', campaign.characterId, 'character.json'), 'utf8'));
  runFullVisionProfile({ campaign, product, character })
    .then((profile) => {
      campaign.flowLock = {
        ...(campaign.flowLock || {}),
        productGeometryProfile: profile.productGeometryProfile,
        characterGenderProfile: profile.characterGenderProfile,
        characterOutfitProfile: profile.characterOutfitProfile,
        spatialPlacementProfile: profile.spatialPlacementProfile,
        environmentBible: profile.environmentBible,
        propsBible: profile.propsBible
      };
      fs.writeFileSync(campAbs, JSON.stringify(campaign, null, 2) + '\n', 'utf8');
      console.log(`OK [Vision Profiler:${profile.source}] Đã cập nhật flowLock cho ${path.relative(ROOT, campAbs)}`);
    })
    .catch((e) => {
      console.error('LỖI vision-profiler:', e.message);
      process.exit(1);
    });
}
