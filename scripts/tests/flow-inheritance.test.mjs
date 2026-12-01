import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {
  evaluateSceneTriadSync,
  validateDialoguePacing,
  checkConsistencyPreFlight,
  splitRawScriptToScenes
} from '../lib/triad-sync.mjs';
import {
  buildReferencePlan,
  buildScenePrompt,
  inferLiveLut,
  isProductFocusOnlyScene,
  LIVE_LUT_PRESETS
} from '../lib/prompt-builder.mjs';
import { buildFalImageRequest } from '../lib/fal-client.mjs';
import { applyVisionQcReport, evaluateKeyframeWithVision, shouldRetryKeyframe } from '../lib/vision-qc.mjs';
import { buildXfadeConcatArgs } from '../export-cutlist.mjs';
import { runFullVisionProfile } from '../vision-profiler.mjs';

test('Triad Sync: thoại 13 từ trong 5s + hành động tay & mắt đạt >= 90%', () => {
  const rep = evaluateSceneTriadSync({
    dialogue: 'Đừng vội mua nếu bạn chưa xem thử chiếc bình giữ nhiệt này nhé!',
    visualAction: 'MC tự tin nhìn thẳng camera, mỉm cười và cầm chắc bình giữ nhiệt trên tay.',
    durationSec: 5,
    productName: 'Bình giữ nhiệt'
  });
  assert.ok(rep.score >= 90, `Kỳ vọng >= 90%, nhận được ${rep.score}%`);
  assert.equal(rep.status, 'perfect');
});

test('Triad Sync: thoại > 17 từ trong 5s bị cảnh báo và gợi ý tăng thời lượng', () => {
  const longText = 'Hôm nay mình sẽ chia sẻ chi tiết rất kỹ về chiếc bình giữ nhiệt inox ba trăm linh tư này với năm ưu điểm cực kỳ vượt trội cho dân văn phòng đi làm cả ngày luôn nhé';
  const pacing = validateDialoguePacing(longText, 5);
  assert.equal(pacing.status, 'long');
  assert.ok(pacing.suggestedDurationSec > 5);
});

test('Pre-flight Zero Face Leakage: chặn cứng khi bật usePropAsOutfit mà thiếu ảnh MC', () => {
  const report = checkConsistencyPreFlight({
    campaign: {
      flowLock: { usePropAsOutfit: true },
      scenes: [{ id: 's1', durationSec: 5, subtitle: 'Xin chào mọi người', visualAction: 'MC cầm sản phẩm' }]
    },
    product: { name: 'SP Test', referenceImages: { front: 'assets/products/sample-product/binh-thuy-tinh-giu-nhiet.png' } },
    character: { name: 'MC Test', referenceImages: {} }
  });
  assert.equal(report.ok, false);
  assert.ok(report.errors.some((e) => e.includes('Zero Face Leakage')));
});

test('splitRawScriptToScenes: bảo toàn câu gốc và không lặp 2 góc camera liên tiếp', () => {
  const raw = [
    'Đừng mua bình giữ nhiệt nếu chưa kiểm tra đáy bình.',
    'Lớp inox chuẩn y tế giúp giữ đá lạnh suốt hai mươi bốn giờ liền.',
    'Nhìn cận cảnh nắp khóa silicon chống tràn tuyệt đối khi bỏ balo.',
    'Bấm giỏ hàng đặt ngay hôm nay để nhận ưu đãi giảm sâu.'
  ].join('\n');
  const scenes = splitRawScriptToScenes(raw, { durationSec: 5, mode: 'hybrid-ai', productName: 'Bình', characterName: 'Minh Anh' });
  assert.ok(scenes.length >= 3);
  assert.ok(scenes.map((s) => s.subtitle).join(' ').includes('đáy bình'));
  for (let i = 1; i < scenes.length; i++) {
    assert.notEqual(scenes[i].cameraPreset, scenes[i - 1].cameraPreset, 'Không được lặp góc máy liền kề');
  }
});

test('buildScenePrompt: tích hợp 6 lớp flowLock và KHÔNG cắt cụt lời thoại tiếng Việt', () => {
  const dialogue = 'Chỉ còn hai trăm bốn mươi chín nghìn hôm nay, bấm giỏ hàng đặt ngay kẻo lỡ!';
  const built = buildScenePrompt(
    { id: 'scene-2-exp', type: 'ai-experience', durationSec: 5, subtitle: dialogue, visualAction: 'MC cầm sản phẩm xoay nhẹ' },
    { name: 'Bình Mitomo', immutableFeatures: ['Logo Mitomo bạc'], forbiddenChanges: ['Đổi màu'] },
    { name: 'Minh Anh', immutableTraits: ['Tóc ngắn đen'] },
    1,
    'tvc-studio-luxury',
    {
      characterGender: 'Nữ',
      mcHeightCm: 165,
      productDimensionsCm: { length: '7', width: '7', height: '24' },
      productPlacementMode: 'mc_hold',
      usePropAsOutfit: true,
      characterOutfitProfile: 'White linen blazer',
      productGeometryProfile: 'Cylindrical double-wall glass bottle with silver cap',
      characterVoiceProfile: 'Nữ Hà Nội 25 tuổi ấm áp'
    }
  );
  assert.ok(built.veo3Prompt.includes(dialogue), 'veo3Prompt phải giữ nguyên 100% lời thoại');
  assert.ok(built.compactMotionPrompt.includes(dialogue), 'compactMotionPrompt không được cắt cụt lời thoại (lỗi 440 ký tự cũ)');
  assert.ok(built.veo3Prompt.includes('7x7x24cm'), 'Phải có khóa kích thước vật lý cm');
  assert.ok(built.veo3Prompt.includes('ZERO FACE LEAKAGE'), 'Phải có chỉ thị chống rò rỉ mặt đạo cụ');
  assert.ok(built.veo3Prompt.includes('MASTER SCENE-1 CONTINUITY ANCHOR'), 'Cảnh 2 phải neo theo Cảnh 1');
});

test('LIVE_LUT_PRESETS trả về bộ lọc FFmpeg hợp lệ cho 3 LUT điện ảnh', () => {
  assert.equal(Object.keys(LIVE_LUT_PRESETS).length, 4);
  assert.ok(inferLiveLut('real_estate_warm').ffmpegFilter.includes('colorbalance'));
  assert.ok(inferLiveLut('tech_crisp').ffmpegFilter.includes('unsharp'));
  assert.ok(inferLiveLut('kodak_2383').ffmpegFilter.includes('colorbalance'));
  assert.equal(inferLiveLut('none').ffmpegFilter, '');
});

test('Vision Profiler chạy an toàn chế độ fallback $0 khi không có API key', async () => {
  const profile = await runFullVisionProfile({
    campaign: { flowLock: { mcHeightCm: 168, productDimensionsCm: { height: '22' } } },
    product: { name: 'Bình giữ nhiệt', immutableFeatures: ['Inox 304'] },
    character: { name: 'Minh Anh', immutableTraits: ['Nữ 25 tuổi'] }
  });
  assert.ok(profile.productGeometryProfile.includes('Bình giữ nhiệt'));
  assert.equal(profile.characterGenderProfile.gender, 'Nữ');
  assert.ok(profile.spatialPlacementProfile.includes('168cm'));
  assert.ok(profile.environmentBible.length > 10, 'Phải trả về environmentBible');
  assert.ok(profile.propsBible.length > 10, 'Phải trả về propsBible');
});

test('Dynamic REF MAP & Macro Filter: cảnh có MC đánh số đúng #1=MC #2=SP, cảnh Macro loại bỏ mặt MC', () => {
  const root = process.cwd();
  const prodRel = 'assets/products/sample-product/binh-thuy-tinh-giu-nhiet.png';
  const charRel = 'assets/characters/sample-kol/character-sheet-4angles.png';
  const product = { name: 'Bình giữ nhiệt', referenceImages: { front: prodRel } };
  const character = { name: 'Minh Anh', referenceImages: { portrait: charRel } };

  const normalPlan = buildReferencePlan(
    { id: 'scene-1-hook', type: 'ai-lifestyle', cameraPreset: 'hook-eye-level' },
    product,
    character,
    { root, sceneIdx: 0, mode: 'keyframe' }
  );
  assert.equal(normalPlan.productOnly, false);
  assert.equal(normalPlan.items[0].role, 'character');
  assert.equal(normalPlan.items[1].role, 'product');
  assert.ok(normalPlan.refMapPrompt.includes('Image #1=MC Identity'));
  assert.ok(normalPlan.refMapPrompt.includes('Image #2=Exact Rigid Product'));

  const macroScene = { id: 'scene-3-proof', type: 'real-product-closeup', cameraPreset: 'macro-product' };
  assert.equal(isProductFocusOnlyScene(macroScene, 2), true);
  const macroPlan = buildReferencePlan(macroScene, product, character, { root, sceneIdx: 2, mode: 'keyframe' });
  assert.equal(macroPlan.productOnly, true);
  assert.equal(macroPlan.items.some((it) => it.role === 'character'), false, 'Cảnh Macro không được đưa mặt MC vào ảnh tham chiếu');
  assert.equal(macroPlan.items[0].role, 'product', 'Cảnh Macro phải đưa Sản phẩm lên Image #1');
});

test('World Bible, Continuity Bridge & Still Optics: không còn hành động động trong prompt ảnh tĩnh', () => {
  const built = buildScenePrompt(
    {
      id: 'scene-2-exp',
      type: 'ai-experience',
      durationSec: 5,
      subtitle: 'Giữ đá suốt cả ngày dài.',
      visualAction: 'MC mở nắp bình rót nước.',
      continuityBridge: {
        fromPrev: 'Tiếp nối từ Cảnh 1 đặt bình trên bàn gỗ',
        productPosition: 'Bình nằm tay phải ngang ngực',
        propsPresent: 'Cốc thủy tinh và chậu cây nhỏ góc trái',
        endState: 'Nắp bình mở nhẹ hướng về camera'
      }
    },
    { name: 'Bình giữ nhiệt', immutableFeatures: ['Nắp bạc'], forbiddenChanges: ['Đổi màu'] },
    { name: 'Minh Anh', immutableTraits: ['Tóc ngang vai'] },
    1,
    'tvc-studio-luxury',
    {
      environmentBible: 'Modern sunlit wood studio, 5200K key light left',
      propsBible: 'Small ceramic mug and green plant on left corner'
    },
    { refMapPrompt: '[DYNAMIC REF MAP — STRICT SLOT BINDING]: Image #1=MC | Image #2=Product.' }
  );
  assert.ok(built.keyframePrompt.includes('WORLD BIBLE — LOCKED SET & PROPS'));
  assert.ok(built.keyframePrompt.includes('SCENE CONTINUITY BRIDGE'));
  assert.ok(built.keyframePrompt.includes('DYNAMIC REF MAP'));
  assert.equal(built.keyframePrompt.includes('eye blink'), false, 'Ảnh tĩnh không được chứa chỉ thị nháy mắt');
  assert.ok(built.veo3Prompt.includes('eye blink'), 'Video prompt vẫn giữ nháy mắt tự nhiên');
});

test('Fal.ai FLUX Kontext tự chuyển sang kontext/multi khi có >= 2 ảnh tham chiếu', () => {
  const p1 = path.join(process.cwd(), 'assets/products/sample-product/binh-thuy-tinh-giu-nhiet.png');
  const p2 = path.join(process.cwd(), 'assets/characters/sample-kol/character-sheet-4angles.png');
  assert.ok(fs.existsSync(p1) && fs.existsSync(p2));

  const single = buildFalImageRequest({
    modelKey: 'fal-flux-kontext',
    prompt: 'test',
    referenceImagePaths: [p1],
    serializePath: (p) => `mock://${path.basename(p)}`
  });
  assert.equal(single.endpoint, 'fal-ai/flux-pro/kontext');
  assert.equal(single.refCount, 1);
  assert.ok(single.payload.image_url);

  const multi = buildFalImageRequest({
    modelKey: 'fal-flux-kontext',
    prompt: 'test',
    referenceImagePaths: [p1, p2],
    serializePath: (p) => `mock://${path.basename(p)}`
  });
  assert.equal(multi.endpoint, 'fal-ai/flux-pro/kontext/multi');
  assert.equal(multi.refCount, 2);
  assert.equal(multi.payload.image_urls.length, 2);
});

test('Auto-QC Vision Gate: không key thì CHƯA CHẤM và chỉ retry khi đã chấm thật dưới ngưỡng', async () => {
  const sampleImg = path.join(process.cwd(), 'assets/products/sample-product/binh-thuy-tinh-giu-nhiet.png');
  const resOk = await evaluateKeyframeWithVision({ generatedImgAbs: sampleImg, apiKey: '' });
  assert.equal(resOk.source, 'chua-cham');
  assert.equal(resOk.evaluated, false);
  assert.equal(resOk.passed, false);
  assert.equal(resOk.minScore, null);
  assert.equal(resOk.avgScore, null);
  assert.equal(resOk.scores, null);
  assert.match(resOk.note, /CHƯA CHẤM \(cần GEMINI_API_KEY\)/);

  const scene = { qcStatus: 'approved' };
  applyVisionQcReport(scene, resOk, true);
  assert.equal(scene.qcStatus, 'pending', 'không được giữ approved khi lần QC mới chưa chấm được');
  assert.equal(scene.qcReport, resOk);

  const resMissing = await evaluateKeyframeWithVision({ generatedImgAbs: path.join(process.cwd(), 'does-not-exist.png'), apiKey: '' });
  assert.equal(resMissing.passed, false);
  assert.deepEqual(resMissing.issues, ['Không tìm thấy file ảnh keyframe vừa tạo.']);
  assert.equal(shouldRetryKeyframe(resMissing, 85), false);
  assert.equal(shouldRetryKeyframe({ evaluated: false, passed: false, minScore: 40, fixDirective: 'Restore exact product logo' }, 85), false);
  assert.equal(shouldRetryKeyframe({ evaluated: true, passed: false, minScore: 72, fixDirective: 'Restore exact product logo' }, 85), true);
  assert.equal(shouldRetryKeyframe({ evaluated: true, passed: true, minScore: 92, fixDirective: '' }, 85), false);
});

test('Vision QC: key giả + phản hồi điểm cao được chấm thật và tự duyệt', async () => {
  const sampleImg = path.join(process.cwd(), 'assets/products/sample-product/binh-thuy-tinh-giu-nhiet.png');
  let called = 0;
  const report = await evaluateKeyframeWithVision({
    generatedImgAbs: sampleImg,
    productImgAbs: sampleImg,
    isProductOnly: true,
    apiKey: 'fake-test-key',
    generateJsonFn: async () => {
      called++;
      return {
        productFidelity: 96,
        faceAndOutfitMatch: 95,
        backgroundAndPropsMatch: 94,
        handAnatomy: 97,
        issues: [],
        fixDirective: ''
      };
    }
  });
  assert.equal(called, 1);
  assert.equal(report.evaluated, true);
  assert.equal(report.passed, true);
  const scene = { qcStatus: 'pending' };
  applyVisionQcReport(scene, report, true);
  assert.equal(scene.qcStatus, 'approved');
});

test('Vision QC: thiếu ảnh tham chiếu hoặc API lỗi thì CHƯA CHẤM, không có điểm', async () => {
  const sampleImg = path.join(process.cwd(), 'assets/products/sample-product/binh-thuy-tinh-giu-nhiet.png');
  const missingRef = await evaluateKeyframeWithVision({ generatedImgAbs: sampleImg, apiKey: 'fake-test-key', isProductOnly: true });
  assert.equal(missingRef.source, 'chua-cham');
  assert.equal(missingRef.evaluated, false);
  assert.equal(missingRef.passed, false);
  assert.equal(missingRef.scores, null);
  assert.match(missingRef.note, /thiếu ảnh tham chiếu sản phẩm/);

  const apiFailure = await evaluateKeyframeWithVision({
    generatedImgAbs: sampleImg,
    productImgAbs: sampleImg,
    isProductOnly: true,
    apiKey: 'fake-test-key',
    generateJsonFn: async () => { throw new Error('test failure'); }
  });
  assert.equal(apiFailure.source, 'chua-cham');
  assert.equal(apiFailure.evaluated, false);
  assert.equal(apiFailure.passed, false);
  assert.equal(apiFailure.minScore, null);
  assert.equal(apiFailure.scores, null);
  assert.match(apiFailure.note, /CHƯA CHẤM: lỗi khi gọi Vision QC/);
});

test('Pre-flight cảnh báo lệch thời lượng khi chọn Veo (8s) nhưng cảnh đặt 5s', () => {
  const rep = checkConsistencyPreFlight({
    campaign: {
      scenes: [{ id: 's1', type: 'ai-lifestyle', durationSec: 5, subtitle: 'Xin chào mọi người hôm nay có gì mới', visualAction: 'MC cầm sản phẩm mỉm cười' }]
    },
    product: { name: 'SP', referenceImages: { front: 'assets/products/sample-product/binh-thuy-tinh-giu-nhiet.png' } },
    character: { name: 'MC', referenceImages: { front: 'assets/characters/sample-kol/character-sheet-4angles.png' } },
    aiConfig: { videoModel: 'veo-3.1-generate-001' }
  });
  assert.ok(rep.warnings.some((w) => w.includes('chuẩn 8s')), 'Phải cảnh báo lệch thời lượng Veo 8s');
});

test('export-cutlist buildXfadeConcatArgs dựng filter xfade + acrossfade chuẩn cho cross_dissolve và trả null cho hard_cut', () => {
  assert.equal(buildXfadeConcatArgs(['a.mp4', 'b.mp4'], [4, 4], { transition: 'hard_cut', outFile: 'out.mp4' }), null);
  const plan = buildXfadeConcatArgs(['a.mp4', 'b.mp4', 'c.mp4'], [4, 5, 4], {
    transition: 'cross_dissolve',
    fadeSec: 0.35,
    outFile: 'out.mp4'
  });
  assert.ok(plan);
  assert.equal(plan.xfadeName, 'fade');
  const fcIdx = plan.args.indexOf('-filter_complex');
  assert.ok(fcIdx > -1);
  const fc = plan.args[fcIdx + 1];
  assert.ok(fc.includes('xfade=transition=fade:duration=0.35:offset=3.65'));
  assert.ok(fc.includes('acrossfade=d=0.35'));
  assert.equal(plan.totalDurationSec, 12.3);
});

// Unit test KHÔNG bao giờ được gọi API tính tiền: apiKey '' (truyền rõ) = chạy $0 cục bộ, không tự lấy key trong .env.
// Trước đây code làm `apiKey || loadGeminiKeySafe()` → máy có GEMINI_API_KEY thì mỗi lần chạy test đều gọi Gemini Vision thật.
test('Vision QC: apiKey rỗng truyền rõ → không gọi mạng (không tự lấy key trong .env)', async () => {
  const realFetch = globalThis.fetch;
  let called = 0;
  globalThis.fetch = async () => {
    called++;
    throw new Error('Unit test không được gọi mạng / API tính tiền');
  };
  try {
    const sampleImg = path.join(process.cwd(), 'assets/products/sample-product/binh-thuy-tinh-giu-nhiet.png');
    const res = await evaluateKeyframeWithVision({ generatedImgAbs: sampleImg, apiKey: '' });
    assert.equal(called, 0, 'đã gọi fetch dù apiKey rỗng');
    assert.equal(res.source, 'chua-cham');
    assert.equal(res.evaluated, false);
  } finally {
    globalThis.fetch = realFetch;
  }
});
