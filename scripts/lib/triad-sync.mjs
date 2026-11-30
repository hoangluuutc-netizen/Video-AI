// Động cơ Đồng Bộ Tam Giác (Triad Sync: Lời thoại ↔ Diễn xuất ↔ Thời lượng),
// Chặn lỗi trước khi chạy (Pre-flight & Zero Face Leakage) và Phân tách kịch bản thô tự động.
// Kế thừa & cải tiến từ STUDIO MRLUU PRO (FLOW).

export const DEFAULT_CAMERA_SEQUENCE = [
  'hook-eye-level',
  'ugc-handheld',
  'macro-product',
  'split-comparison',
  'cta-hero'
];

export function countVietnameseWords(text) {
  return String(text || '').trim().split(/\s+/).filter(Boolean).length;
}

/**
 * Khoảng từ khuyến nghị phù hợp thời lượng phân cảnh (2.2 - 2.9 từ/giây).
 */
export function getRecommendedWordRange(durationSec = 5) {
  const dur = Math.max(1, Number(durationSec) || 5);
  const min = Math.max(4, Math.round(dur * 2.2));
  const max = Math.max(min + 3, Math.round(dur * 2.9));
  const target = Math.round(dur * 2.5);
  return { min, max, target };
}

/**
 * Kiểm tra tốc độ lời thoại theo thời lượng cảnh.
 */
export function validateDialoguePacing(dialogue, durationSec = 5) {
  const wordCount = countVietnameseWords(dialogue);
  const dur = Math.max(1, Number(durationSec) || 5);
  const { min, max } = getRecommendedWordRange(dur);
  const wordsPerSecond = Number((wordCount / dur).toFixed(1));

  if (wordCount === 0) {
    return {
      wordCount: 0,
      wordsPerSecond: 0,
      minRecommended: min,
      maxRecommended: max,
      status: 'short',
      message: 'Chưa có lời thoại (hoặc cảnh không thoại).'
    };
  }
  if (wordCount < min) {
    return {
      wordCount,
      wordsPerSecond,
      minRecommended: min,
      maxRecommended: max,
      status: 'short',
      message: `Thoại ngắn (${wordCount} từ / ${dur}s, ~${wordsPerSecond} từ/s). Nên có ${min}–${max} từ hoặc thêm cử chỉ diễn xuất.`
    };
  }
  if (wordCount > max) {
    return {
      wordCount,
      wordsPerSecond,
      minRecommended: min,
      maxRecommended: max,
      status: 'long',
      suggestedDurationSec: Math.min(12, Math.max(dur + 2, Math.ceil(wordCount / 2.5))),
      message: `Thoại dài (${wordCount} từ / ${dur}s, ~${wordsPerSecond} từ/s)! Dễ đọc gấp hoặc méo khẩu hình — nên rút về ${min}–${max} từ hoặc tăng thời lượng lên ${Math.min(12, Math.ceil(wordCount / 2.5))}s.`
    };
  }
  return {
    wordCount,
    wordsPerSecond,
    minRecommended: min,
    maxRecommended: max,
    status: 'optimal',
    message: `Nhịp thoại chuẩn (${wordCount} từ / ${dur}s, ~${wordsPerSecond} từ/s). Khớp khẩu hình và nhịp thở tự nhiên.`
  };
}

/**
 * Đánh giá Tam giác Đồng bộ (Lời thoại + Diễn xuất + Thời lượng) thang 0–100%.
 */
export function evaluateSceneTriadSync({ dialogue = '', visualAction = '', durationSec = 5, productName = '' } = {}) {
  const dur = Math.max(1, Number(durationSec) || 5);
  const pacing = validateDialoguePacing(dialogue, dur);
  const { min, max, target } = getRecommendedWordRange(dur);

  let pacingScore = 100;
  if (pacing.wordCount === 0) {
    pacingScore = 55;
  } else if (pacing.wordCount < min) {
    pacingScore = Math.max(60, 100 - (min - pacing.wordCount) * 8);
  } else if (pacing.wordCount > max) {
    pacingScore = Math.max(35, 100 - (pacing.wordCount - max) * 9);
  }

  const actionLower = String(visualAction || '').toLowerCase();
  const hasPhysical = /(cầm|chạm|lướt|xoay|giơ|nâng|mở|rót|nhấn|đặt|đeo|thử|test|cận cảnh)/.test(actionLower);
  const hasExpression = /(mắt|cười|tự tin|thần thái|gật đầu|biểu cảm|trực diện|nói|nhìn)/.test(actionLower);

  let actionScore = 72;
  let actionFeedback = 'Nên thêm động tác tay cầm/thao tác sản phẩm hoặc biểu cảm ánh mắt để cảnh sống động hơn.';
  if (!actionLower.trim()) {
    actionScore = 40;
    actionFeedback = `Chưa có mô tả diễn xuất — nhân vật dễ đứng im trong ${dur}s.`;
  } else if (hasPhysical && hasExpression) {
    actionScore = 100;
    actionFeedback = `Diễn xuất trọn vẹn: có cả thao tác vật lý với ${productName || 'sản phẩm'} lẫn biểu cảm gương mặt khớp ${dur}s.`;
  } else if (hasPhysical || hasExpression) {
    actionScore = 86;
    actionFeedback = 'Hành động diễn xuất rõ ràng, tạo điểm tựa tốt cho lời thoại.';
  }

  const score = Math.round(pacingScore * 0.6 + actionScore * 0.4);
  const status = score >= 88 ? 'perfect' : score >= 70 ? 'good' : 'warning';
  const title =
    status === 'perfect'
      ? 'Tam giác đồng nhất hoàn mỹ'
      : status === 'good'
      ? 'Đồng bộ tốt — Sẵn sàng dựng'
      : 'Cần cân chỉnh nhịp thoại / diễn xuất';

  const synergyAdvice =
    status === 'perfect'
      ? `Lời thoại (${pacing.wordCount} từ), diễn xuất và thời lượng ${dur}s ăn khớp nhịp tự nhiên.`
      : pacing.status === 'long'
      ? `Rút lời thoại về ${min}–${max} từ hoặc tăng thời lượng cảnh lên ${pacing.suggestedDurationSec || dur + 2}s để chống méo giọng.`
      : `Cân chỉnh số từ quanh mốc ${target} từ và mô tả rõ cử chỉ tay cầm ${productName || 'sản phẩm'}.`;

  return {
    score,
    status,
    title,
    summary: `${title} (${score}%)`,
    durationSec: dur,
    wordCount: pacing.wordCount,
    wordsPerSecond: pacing.wordsPerSecond,
    recommendedRange: { min, max, target },
    pacingStatus: pacing.status,
    pacingFeedback: pacing.message,
    actionFeedback,
    synergyAdvice,
    suggestedDurationSec: pacing.suggestedDurationSec || dur
  };
}

/**
 * Kiểm tra Pre-flight chống rò rỉ mặt (Zero Face Leakage) và tràn lời thoại trước khi gọi AI / dựng video.
 */
export function checkConsistencyPreFlight({ campaign = {}, product = null, character = null, aiConfig = {} } = {}) {
  const errors = [];
  const warnings = [];
  const flowLock = campaign.flowLock || {};
  const hasCharImg = Boolean(Object.values(character?.referenceImages || {}).find(Boolean));
  const hasProdImg = Boolean(Object.values(product?.referenceImages || {}).find(Boolean));
  const isVeoModel = /^veo/i.test(String(aiConfig?.videoModel || ''));

  // Luật Zero Face Leakage từ FLOW
  if (flowLock.usePropAsOutfit && !hasCharImg) {
    errors.push('CHẶN RÒ RỈ MẶT (Zero Face Leakage): Đang bật "Lấy trang phục từ Đạo cụ" nhưng chưa có ảnh chân dung MC gốc. Hãy tải ảnh nhân vật trước khi vẽ ảnh/dựng video.');
  }
  if (!hasProdImg) {
    warnings.push('Chưa có ảnh sản phẩm gốc — hệ thống không thể khóa 100% hình dáng/logo sản phẩm.');
  }
  if (!hasCharImg) {
    warnings.push('Chưa có ảnh nhân vật gốc — nên tải ảnh MC để khóa nhất quán khuôn mặt.');
  }

  const sceneReports = (campaign.scenes || []).map((sc, idx) => {
    const rep = evaluateSceneTriadSync({
      dialogue: sc.subtitle || '',
      visualAction: sc.visualAction || '',
      durationSec: sc.durationSec || 5,
      productName: product?.name || ''
    });
    if (rep.wordCount > 17 && Number(sc.durationSec || 5) <= 5) {
      warnings.push(
        `Cảnh ${idx + 1} (${sc.id}): Có ${rep.wordCount} từ trong ${sc.durationSec}s (> 17 từ / 5s dễ méo giọng). Khuyến nghị nâng lên ${rep.suggestedDurationSec}s.`
      );
    }
    if (isVeoModel && (sc.type === 'ai-lifestyle' || sc.type === 'ai-experience') && Number(sc.durationSec || 5) < 7) {
      warnings.push(
        `Cảnh ${idx + 1} (${sc.id}): Đang chọn model Veo (${aiConfig.videoModel}, chuẩn 8s) nhưng thời lượng cảnh đang là ${sc.durationSec}s — dễ bị cắt ngang lời thoại hoặc thừa giây trống. Khuyên nâng cảnh lên 8s (18–23 từ).`
      );
    }
    return { sceneId: sc.id, index: idx, ...rep };
  });

  const avgScore = sceneReports.length
    ? Math.round(sceneReports.reduce((a, r) => a + r.score, 0) / sceneReports.length)
    : 0;

  return {
    ok: errors.length === 0,
    errors,
    warnings,
    avgTriadScore: avgScore,
    sceneReports
  };
}

/**
 * Phân tách đoạn kịch bản thô của người dùng thành các phân cảnh chuẩn nhịp nói (3–8 cảnh),
 * bảo toàn nguyên văn câu chữ và tự xoay vòng góc máy không lặp 2 cảnh liền nhau.
 */
export function splitRawScriptToScenes(rawText, options = {}) {
  const clean = String(rawText || '').replace(/\r\n/g, '\n').trim();
  if (!clean) return [];

  const durationSec = Math.max(3, Math.min(10, Number(options.durationSec || 5)));
  const { max: maxWords, target: targetWords } = getRecommendedWordRange(durationSec);
  const mode = options.mode === 'hybrid-ai' ? 'hybrid-ai' : 'real-footage';
  const productName = options.productName || 'sản phẩm';
  const characterName = options.characterName || 'nhân vật';
  const footageId = options.footageId || '';

  // Tách theo dòng hoặc dấu chấm câu giữ nguyên lời gốc
  const rawUnits = clean
    .split(/\n+/)
    .flatMap((line) => line.split(/(?<=[.!?…])\s+/))
    .map((s) => s.trim())
    .filter(Boolean);

  const grouped = [];
  let bucket = '';
  for (const unit of rawUnits) {
    const combined = bucket ? `${bucket} ${unit}` : unit;
    if (bucket && countVietnameseWords(combined) > maxWords) {
      grouped.push(bucket);
      bucket = unit;
    } else {
      bucket = combined;
    }
  }
  if (bucket) grouped.push(bucket);

  // Nếu vẫn chỉ có 1 đoạn quá dài (không có dấu chấm câu), tự ngắt theo targetWords
  const finalChunks = [];
  for (const g of grouped) {
    const words = g.split(/\s+/).filter(Boolean);
    if (words.length <= maxWords + 2) {
      finalChunks.push(g);
    } else {
      for (let i = 0; i < words.length; i += targetWords) {
        finalChunks.push(words.slice(i, i + targetWords).join(' '));
      }
    }
  }

  const capped = finalChunks.slice(0, 10);
  const roles = [
    { idSuffix: 'hook', action: `${characterName} nhìn trực diện camera, cầm ${productName} rõ nét, mở đầu cuốn hút.` },
    { idSuffix: 'experience', action: `${characterName} thao tác trải nghiệm trực tiếp ${productName} tự nhiên, ánh mắt tương tác camera.` },
    { idSuffix: 'proof', action: `Cận cảnh sắc nét bề mặt, chất liệu và logo nguyên bản của ${productName} dưới ánh sáng studio.` },
    { idSuffix: 'cta', action: `${characterName} nâng nhẹ ${productName} kèm nụ cười tự tin, chốt ưu đãi rõ ràng.` }
  ];

  let prevCam = '';
  return capped.map((text, idx) => {
    const isLast = idx === capped.length - 1 && capped.length > 1;
    const role = idx === 0 ? roles[0] : isLast ? roles[3] : roles[idx % 2 === 1 ? 1 : 2];
    const wc = countVietnameseWords(text);
    const autoDur = Math.max(durationSec, Math.min(10, Math.ceil(wc / 2.6)));

    // Chọn góc máy không trùng cảnh liền trước
    let cam = DEFAULT_CAMERA_SEQUENCE[idx % DEFAULT_CAMERA_SEQUENCE.length];
    if (isLast) cam = 'cta-hero';
    if (cam === prevCam) {
      cam = DEFAULT_CAMERA_SEQUENCE[(idx + 1) % DEFAULT_CAMERA_SEQUENCE.length];
    }
    prevCam = cam;

    let type = 'real-footage';
    if (mode === 'hybrid-ai') {
      type = isLast ? 'offer-cta' : idx === 2 ? 'real-product-closeup' : idx === 0 ? 'ai-lifestyle' : 'ai-experience';
    } else {
      type = isLast ? 'offer-cta' : idx === 2 ? 'real-product-closeup' : 'real-footage';
    }

    const positionByRole =
      role.idSuffix === 'proof'
        ? `Cận cảnh ${productName} đặt cố định trên mặt bàn/bề mặt bối cảnh gốc`
        : role.idSuffix === 'cta'
        ? `${characterName} nâng nhẹ ${productName} ngang ngực hướng về camera`
        : `${characterName} cầm ${productName} tự nhiên ở tầm ngực trong cùng bối cảnh Cảnh 1`;

    const base = {
      id: `scene-${idx + 1}-${role.idSuffix}`,
      type,
      durationSec: autoDur,
      cameraPreset: cam,
      subtitle: text,
      visualAction: role.action,
      setting: 'Standard clean studio/lifestyle setting',
      continuityBridge: {
        fromPrev: idx === 0 ? 'Khởi đầu mạch truyện trong không gian khóa gốc' : `Tiếp nối mượt ánh sáng, đạo cụ và vị trí ${productName} từ Cảnh ${idx}`,
        productPosition: positionByRole,
        propsPresent: 'Giữ nguyên toàn bộ đạo cụ và bố trí bàn/nền của Cảnh 1',
        endState: isLast ? `Kết khung hình cân đối tôn rõ ${productName} và nụ cười ${characterName}` : `Kết thúc động tác êm làm điểm neo chuyển sang Cảnh ${idx + 2}`
      }
    };
    if (type === 'real-footage') {
      base.footageId = footageId;
      base.trimStartSec = idx * 4;
      base.trimEndSec = idx * 4 + autoDur;
    } else if (type === 'ai-lifestyle' || type === 'ai-experience') {
      base.motionLevel = 'low';
      base.qcStatus = 'pending';
    }
    return base;
  });
}
