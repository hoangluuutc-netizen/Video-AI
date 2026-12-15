import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { crc32, deflateSync } from 'node:zlib';
import { test, expect } from './fixture';
import { normalizeViForTts } from '../../scripts/lib/vi-text-normalize.mjs';
import { putCachedVoice, voiceCacheKey } from '../../scripts/lib/voice-cache.mjs';
import { TIKTOK_REELS_9x16, getVerticalTextOverlayRects } from '../../scripts/lib/safe-zone.mjs';

const dataRoot = path.resolve(process.env.E2E_DATA_ROOT || path.join(process.cwd(), '.e2e-tmp', 'data'));

function makeTransparentPng() {
  const chunk = (type: string, data: Buffer) => {
    const typeBuffer = Buffer.from(type, 'ascii');
    const length = Buffer.alloc(4);
    length.writeUInt32BE(data.length);
    const checksum = Buffer.alloc(4);
    checksum.writeUInt32BE(crc32(Buffer.concat([typeBuffer, data])));
    return Buffer.concat([length, typeBuffer, data, checksum]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(1, 0);
  header.writeUInt32BE(1, 4);
  header[8] = 8;
  header[9] = 6;
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', header),
    chunk('IDAT', deflateSync(Buffer.from([0, 30, 60, 90, 0]))),
    chunk('IEND', Buffer.alloc(0))
  ]).toString('base64');
}

test('J — PNG trong suốt vào ô tách nền và chặn slot không hợp lệ', async ({ request }) => {
  const productPath = path.join(dataRoot, 'assets', 'products', 'sample-product', 'product.json');
  const before = JSON.parse(fs.readFileSync(productPath, 'utf8'));
  const frontBefore = before.referenceImages?.front;
  const pngData = makeTransparentPng();
  const uploaded = await request.post('/api/upload-asset', {
    data: {
      kind: 'product',
      targetId: 'sample-product',
      slot: 'front',
      fileName: 'e2e-transparent.png',
      dataBase64: pngData
    }
  });
  expect(uploaded.status()).toBe(200);
  expect((await uploaded.json()).output).toContain('PNG trong suốt');
  const after = JSON.parse(fs.readFileSync(productPath, 'utf8'));
  expect(after.referenceImages.front).toBe(frontBefore);
  expect(after.referenceImages.transparent).toBe('assets/products/sample-product/e2e-transparent.png');

  const invalidSlot = await request.post('/api/upload-asset', {
    data: {
      kind: 'product',
      targetId: 'sample-product',
      slot: '__proto__',
      fileName: 'must-not-write.png',
      dataBase64: pngData
    }
  });
  expect(invalidSlot.status()).toBe(400);
});

async function openDashboard(page) {
  await page.goto('/');
  await expect(page.getByTestId('stepper-tab-1')).toBeVisible();
  await expect(page.locator('#server-status')).toContainText('Đã kết nối');
  await page.getByTestId('stepper-tab-2').click();
  await expect(page.getByTestId('product-select')).toBeVisible();
  await expect
    .poll(() => page.getByTestId('product-select').locator('option').count(), { timeout: 15000 })
    .toBeGreaterThan(1);
}

function campaignPath(id: string) {
  return path.join(dataRoot, 'campaigns', id, 'campaign.json');
}

test('K — Gắn clip quay thật với sản phẩm trên bản sao', async ({ request }) => {
  const catalogPath = path.join(dataRoot, 'assets', 'footage', 'catalog.json');
  const original = JSON.parse(fs.readFileSync(catalogPath, 'utf8'));
  const firstClip = original.clips[0];
  const productDirs = fs.readdirSync(path.join(dataRoot, 'assets', 'products'), { withFileTypes: true })
    .filter((entry) => entry.isDirectory());
  const productId = productDirs[0]?.name;
  expect(firstClip?.id).toBeTruthy();
  expect(productId).toBeTruthy();
  const initialProductId = firstClip.productId || '';
  try {
    const attached = await request.post('/api/footage/tag', { data: { clipId: firstClip.id, productId } });
    expect(attached.status()).toBe(200);
    let updated = JSON.parse(fs.readFileSync(catalogPath, 'utf8'));
    expect(updated.clips[0].productId).toBe(productId);
    expect({ ...updated.clips[0], productId: original.clips[0].productId }).toEqual(original.clips[0]);

    const detached = await request.post('/api/footage/tag', { data: { clipId: firstClip.id, productId: '' } });
    expect(detached.status()).toBe(200);
    expect(JSON.parse(fs.readFileSync(catalogPath, 'utf8')).clips[0].productId).toBe('');

    expect((await request.post('/api/footage/tag', { data: { clipId: firstClip.id, productId: '../x' } })).status()).toBe(400);
    expect((await request.post('/api/footage/tag', { data: { clipId: 'clip-khong-ton-tai', productId } })).status()).toBe(404);
  } finally {
    await request.post('/api/footage/tag', { data: { clipId: firstClip.id, productId: initialProductId } });
  }
});

test('A — Tải trang: đã kết nối, không có lỗi JavaScript', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(`pageerror: ${error.message}`));
  page.on('console', (message) => {
    if (message.type() === 'error' && !message.text().includes('favicon')) {
      errors.push(`console.error: ${message.text()}`);
    }
  });

  await openDashboard(page);
  expect(errors).toEqual([]);
});

test('B — Giữ đúng sản phẩm và nhân vật sau hai thao tác máy chủ', async ({ page }) => {
  await openDashboard(page);
  const products = page.getByTestId('product-select');
  const characters = page.getByTestId('character-select');
  const productOptions = await products.locator('option').evaluateAll((items) => items.map((item) => (item as HTMLOptionElement).value));
  const characterOptions = await characters.locator('option').evaluateAll((items) => items.map((item) => (item as HTMLOptionElement).value));
  expect(productOptions.length).toBeGreaterThan(1);
  expect(characterOptions.length).toBeGreaterThan(1);

  const productId = productOptions[1];
  const characterId = characterOptions[1];
  const id = 'e2e-giu-dung-sp-kol';
  const calls = new Set<string>();
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.pathname.startsWith('/api/')) calls.add(url.pathname);
  });

  await products.selectOption(productId);
  await characters.selectOption(characterId);
  await page.getByTestId('campaign-id-input').fill(id);
  await page.getByTestId('save-campaign-step2-btn').click();
  await expect.poll(() => fs.existsSync(campaignPath(id))).toBe(true);

  await page.getByTestId('stepper-tab-3').click();
  await page.getByTestId('btn-pipe-1').click();
  await expect(page.getByTestId('pipe-status-1')).toHaveText('Done', { timeout: 60000 });

  await page.getByTestId('stepper-tab-2').click();
  await expect(products).toHaveValue(productId);
  await expect(characters).toHaveValue(characterId);
  expect(calls.has('/api/save-campaign')).toBe(true);
  expect(calls.has('/api/run-action')).toBe(true);

  const campaign = JSON.parse(fs.readFileSync(campaignPath(id), 'utf8'));
  expect(campaign.productId).toBe(productId);
  expect(campaign.characterId).toBe(characterId);
});

test('C — Sửa một khối kịch bản cập nhật đúng phân cảnh', async ({ page }) => {
  await openDashboard(page);
  await page.getByTestId('execution-mode-select').selectOption('real-footage');
  const updatedText = 'E2E xác nhận khối bằng chứng thứ tư được đồng bộ chính xác sang phân cảnh tương ứng.';
  const scriptBlock = page.getByTestId('script-blocks-container').locator('textarea').nth(3);
  await scriptBlock.fill(updatedText);
  await scriptBlock.blur();

  await page.getByTestId('stepper-tab-4').click();
  const sceneSubtitle = page.locator('#scenes-tbody tr').nth(2).locator('td').nth(5).locator('textarea').first();
  await expect(sceneSubtitle).toHaveValue(updatedText);
});

test('D — @cham Tạo giọng và dựng MP4 không cắt lời trên bản sao', async ({ page }) => {
  test.setTimeout(180000);
  await openDashboard(page);

  const id = 'e2e-thu-giong-va-dung';
  const longLine = 'Đây là câu thoại kiểm thử dài để cố ý vượt thời lượng cảnh ban đầu, xác nhận hệ thống kéo dài cảnh thay vì cắt mất phần cuối của lời nói khi tạo video quảng cáo trên bản sao dữ liệu.';
  await page.getByTestId('campaign-id-input').fill(id);
  await page.getByTestId('execution-mode-select').selectOption('real-footage');
  await page.getByTestId('stepper-tab-4').click();

  const firstRow = page.locator('#scenes-tbody tr').first();
  const subtitle = firstRow.locator('td').nth(5).locator('textarea').first();
  await subtitle.fill(longLine);
  await subtitle.blur();
  const shortDuration = page.locator('#scenes-tbody tr').first().locator('td').nth(3).locator('select');
  await shortDuration.evaluate((element) => {
    const select = element as HTMLSelectElement;
    select.add(new Option('1s (kiểm thử)', '1'));
    select.value = '1';
    select.dispatchEvent(new Event('change', { bubbles: true }));
  });

  await page.getByTestId('stepper-tab-2').click();
  await page.getByTestId('save-campaign-step2-btn').click();
  await expect.poll(() => fs.existsSync(campaignPath(id))).toBe(true);
  expect(JSON.parse(fs.readFileSync(campaignPath(id), 'utf8')).scenes[0].durationSec).toBe(1);

  // Dùng âm thanh PCM tổng hợp 8s chỉ trong voice-cache của bản sao để ép thử nhánh kéo dài cảnh,
  // không gọi Google TTS hay bất kỳ dịch vụ mạng nào.
  const savedForVoice = JSON.parse(fs.readFileSync(campaignPath(id), 'utf8'));
  const cacheDir = path.join(dataRoot, 'assets', 'voice-cache');
  const fixtureWav = path.join(dataRoot, '.e2e-tmp-tts-fixture.wav');
  execFileSync('ffmpeg', [
    '-hide_banner', '-loglevel', 'error', '-y',
    '-f', 'lavfi', '-i', 'sine=frequency=440:duration=7.5',
    '-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=48000:d=0.5',
    '-filter_complex', '[0:a][1:a]concat=n=2:v=0:a=1[a]', '-map', '[a]',
    '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s16le', fixtureWav
  ], { stdio: 'ignore' });
  const fixtureWavBytes = fs.readFileSync(fixtureWav);
  for (const scene of savedForVoice.scenes) {
    const cleanText = String(scene.subtitle || '')
      .replace(/^\[[^\]]+\]\s*/g, '')
      .replace(/[—–]/g, ', ')
      .trim();
    const { spoken } = normalizeViForTts(cleanText);
    const cacheKey = voiceCacheKey({
      engine: 'google-vi-natural',
      model: 'google-vi-natural',
      voiceId: 'Kore',
      text: spoken,
      refAudioHash: ''
    });
    putCachedVoice(cacheKey, fixtureWavBytes, {
      cacheDir,
      characterId: 'e2e-fixture',
      meta: { kind: 'raw-pcm-v2' }
    });
  }
  fs.rmSync(fixtureWav, { force: true });

  await page.getByTestId('stepper-tab-3').click();
  await page.getByTestId('btn-pipe-3').click();
  await expect(page.getByTestId('pipe-status-3')).toHaveText('Done', { timeout: 120000 });

  const savedCampaignPath = campaignPath(id);
  const campaign = JSON.parse(fs.readFileSync(savedCampaignPath, 'utf8'));
  const manifestPath = path.join(dataRoot, 'campaigns', id, 'media', 'audio', 'voice-manifest.json');
  expect(fs.existsSync(manifestPath)).toBe(true);
  const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
  const scenesById = new Map(campaign.scenes.map((scene: { id: string; durationSec: number }) => [scene.id, scene]));
  expect(campaign.scenes[0].durationSec).toBeGreaterThan(1);
  expect(manifest.length).toBe(campaign.scenes.length);
  for (const entry of manifest) {
    const scene = scenesById.get(entry.sceneId);
    expect(scene, `không tìm thấy cảnh ${entry.sceneId}`).toBeTruthy();
    expect(Number.isFinite(entry.speechEnd)).toBe(true);
    expect(entry.speechEnd).toBeLessThan(scene.durationSec);
  }

  await page.getByTestId('btn-pipe-4').click();
  await expect(page.getByTestId('pipe-status-4')).toHaveText('Done', { timeout: 120000 });
  const mp4Path = path.join(dataRoot, 'campaigns', id, 'out', 'ffmpeg-9x16.mp4');
  expect(fs.existsSync(mp4Path)).toBe(true);

  const streams = JSON.parse(execFileSync('ffprobe', [
    '-v', 'error', '-show_entries', 'stream=codec_type,width,height', '-of', 'json', mp4Path
  ], { encoding: 'utf8' })).streams;
  const videoStream = streams.find((stream: { codec_type: string }) => stream.codec_type === 'video');
  expect(videoStream).toMatchObject({ width: TIKTOK_REELS_9x16.width, height: TIKTOK_REELS_9x16.height });
  expect(streams.some((stream: { codec_type: string }) => stream.codec_type === 'audio')).toBe(true);

  // Trích một khung có phụ đề của video dựng trên bản sao và kiểm tra không còn dải hộp phụ đề dưới vạch an toàn.
  const overlayRects = getVerticalTextOverlayRects();
  expect(overlayRects.subtitle).toMatchObject({ x: 60, y: 1250, width: 870, height: 190 });
  expect(overlayRects.subtitle.y + overlayRects.subtitle.height).toBe(1440);
  const cropTop = overlayRects.subtitle.y;
  const cropHeight = TIKTOK_REELS_9x16.height - cropTop;
  const rgb = execFileSync('ffmpeg', [
    '-hide_banner', '-loglevel', 'error', '-ss', '0.5', '-i', mp4Path,
    '-vf', `crop=${TIKTOK_REELS_9x16.width}:${cropHeight}:0:${cropTop},format=rgb24`,
    '-frames:v', '1', '-f', 'rawvideo', 'pipe:1'
  ], { maxBuffer: TIKTOK_REELS_9x16.width * cropHeight * 3 + 1024 });
  const darkPixelsInRow = (absoluteY: number) => {
    const localY = absoluteY - cropTop;
    let count = 0;
    for (let x = TIKTOK_REELS_9x16.left; x < TIKTOK_REELS_9x16.width - TIKTOK_REELS_9x16.right; x++) {
      const offset = (localY * TIKTOK_REELS_9x16.width + x) * 3;
      if (rgb[offset] <= 72 && rgb[offset + 1] <= 72 && rgb[offset + 2] <= 72) count++;
    }
    return count;
  };
  // Đo trong dải trống giữa thanh nhấn và chữ phụ đề; hàng +99 đi xuyên chữ trắng nên làm phép đếm tối hụt giả.
  expect(darkPixelsInRow(overlayRects.subtitle.y + 15)).toBeGreaterThan(700); // khung phụ đề đã burn-in ở vị trí mới
  let darkRowsBelowSafeBottom = 0;
  let longestDarkRun = 0;
  for (let y = TIKTOK_REELS_9x16.height - TIKTOK_REELS_9x16.bottom + 1; y < TIKTOK_REELS_9x16.height; y++) {
    if (darkPixelsInRow(y) > 700) {
      darkRowsBelowSafeBottom++;
      longestDarkRun = Math.max(longestDarkRun, darkRowsBelowSafeBottom);
    } else darkRowsBelowSafeBottom = 0;
  }
  expect(longestDarkRun).toBeLessThan(10);

  const duration = Number(execFileSync('ffprobe', [
    '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', mp4Path
  ], { encoding: 'utf8' }).trim());
  const expectedDuration = campaign.scenes.reduce((total: number, scene: { durationSec: number }) => total + Number(scene.durationSec), 0);
  expect(Math.abs(duration - expectedDuration)).toBeLessThanOrEqual(0.5);
});

test('E — Ghi Reel tạo đúng một dòng có mã hợp lệ', async ({ page }) => {
  await openDashboard(page);
  const id = 'e2e-so-van-hanh';
  await page.getByTestId('campaign-id-input').fill(id);
  await page.getByTestId('save-campaign-step2-btn').click();
  await page.getByTestId('stepper-tab-6').click();

  const checks = page.locator('.qc-cb');
  await expect(checks).toHaveCount(5);
  for (let index = 0; index < 5; index++) await checks.nth(index).check({ force: true });
  await page.getByTestId('record-reel-btn').click();

  const row = page.locator('#sheet-tbody tr').filter({ hasText: id });
  await expect(row).toHaveCount(1);
  const sheetPath = path.join(dataRoot, 'campaigns', 'reel-sheet.json');
  await expect.poll(() => fs.existsSync(sheetPath)).toBe(true);
  const sheet = JSON.parse(fs.readFileSync(sheetPath, 'utf8'));
  const ids = sheet.reels.map((reel: { id?: string }) => reel.id);
  expect(ids.every((value: unknown) => typeof value === 'string' && value.length > 0 && value !== 'undefined')).toBe(true);
  expect(new Set(ids).size).toBe(ids.length);
  await expect(page.getByTestId('sheet-tbody')).not.toContainText('undefined');
});

test('F — Nhập CSV thêm SKU mới nhưng giữ nguyên sản phẩm đang chọn', async ({ page }) => {
  await openDashboard(page);
  const products = page.getByTestId('product-select');
  const selectedBefore = await products.inputValue();
  await page.getByTestId('stepper-tab-6').click();
  const batchDetails = page.locator('#step-6-export details.compact-fold').first();
  if ((await batchDetails.getAttribute('open')) === null) await batchDetails.locator('> summary').click();

  const csvInput = page.locator('#batch-csv-input');
  const csv = await page.evaluate(async () => {
    const response = await fetch('/api/batch/status');
    const data = await response.json();
    return data.csvText as string;
  });
  expect(csv).toContain('binh-giu-nhiet-750');
  const newId = 'e2e-sku-20261201';
  const newSku = 'E2E-SKU-20261201';
  const csvWithNewId = csv
    .replace('binh-giu-nhiet-750', newId)
    .replace('BGN-304-750-BLK', newSku);
  await csvInput.fill(csvWithNewId);
  await page.locator('#slide-08-batch button').filter({ hasText: 'Nhập SKU từ CSV' }).click();

  await expect(products.locator(`option[value="${newId}"]`)).toHaveCount(1, { timeout: 30000 });
  await expect(products).toHaveValue(selectedBefore);
  const productJson = path.join(dataRoot, 'assets', 'products', newId, 'product.json');
  expect(fs.existsSync(productJson)).toBe(true);
});

test('G — KOL Studio chặn Lip-Sync khi chưa gắn sản phẩm', async ({ page }) => {
  await page.goto('/kol-studio.html');
  await expect(page.locator('#kol-id')).not.toHaveValue('', { timeout: 15000 });
  await page.locator('button[data-tab="tab-video"]').click();
  await page.locator('#kol-product-select').selectOption('');

  const responsePromise = page.waitForResponse((response) => response.url().includes('/api/kol/lipsync-ai'));
  await page.getByRole('button', { name: /Tạo Clip Lip-Sync AI/ }).click();
  const response = await responsePromise;
  expect(response.status()).toBeGreaterThanOrEqual(400);
  await expect(page.locator('#kol-status')).toContainText(/sản phẩm/i);
  expect(fs.existsSync(path.join(dataRoot, 'campaigns', 'kol-linh-dan-lipsync'))).toBe(false);
});

test('H — Endpoint cấu hình bí mật và thư mục private đều trả 404', async ({ page }) => {
  await openDashboard(page);
  const config = await page.request.get('/assets/brand-kit/ai-config.json');
  const privateReadme = await page.request.get('/assets/private/README.md');
  expect(config.status()).toBe(404);
  expect(privateReadme.status()).toBe(404);
});

test('I — Điện thoại 390px không cuộn ngang', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/');
  await expect(page.getByTestId('stepper-tab-1')).toBeVisible();
  await expect(page.locator('#server-status')).toContainText('Đã kết nối');
  const dimensions = await page.evaluate(() => ({
    width: document.documentElement.scrollWidth,
    viewport: document.documentElement.clientWidth
  }));
  expect(dimensions.width).toBeLessThanOrEqual(dimensions.viewport);
});

test('L — Thẻ video tự động trên bản sao', async ({ page, request }) => {
  const taskDir = path.join(dataRoot, 'dung-video', 'thanh-pham', '_tu-dong');
  const slug = 'e2e-video-tu-dong';
  const packDir = path.join(dataRoot, 'dung-video', 'thanh-pham', slug, 'goi-dang');
  const variantsDir = path.join(dataRoot, 'dung-video', 'thanh-pham', slug, 'bien-the');
  const workDir = path.join(dataRoot, 'dung-video', 'thanh-pham', slug, 'work');
  const ledger = path.join(taskDir, 'so-viec.json');
  fs.mkdirSync(packDir, { recursive: true });
  fs.mkdirSync(workDir, { recursive: true });
  fs.mkdirSync(variantsDir, { recursive: true });
  fs.mkdirSync(taskDir, { recursive: true });
  const original = fs.existsSync(ledger) ? fs.readFileSync(ledger) : null;
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/XioAAAAASUVORK5CYII=', 'base64');
  try {
    fs.writeFileSync(path.join(packDir, 'anh-bia.png'), png);
    fs.writeFileSync(path.join(packDir, 'anh-bia-4x5.png'), png);
    fs.writeFileSync(path.join(packDir, 'poster-web.jpg'), png);
    fs.writeFileSync(path.join(packDir, 'video-9x16.mp4'), 'video');
    fs.writeFileSync(path.join(packDir, 'video-4x5.mp4'), 'video');
    fs.writeFileSync(path.join(packDir, 'video-web.mp4'), 'video');
    fs.writeFileSync(path.join(packDir, 'caption-tiktok.txt'), 'Hook xác thực');
    fs.writeFileSync(path.join(packDir, 'caption-facebook.txt'), 'Tóm tắt xác thực');
    fs.writeFileSync(path.join(packDir, 'kiem-tra.md'), '# Phiếu kiểm');
    fs.writeFileSync(path.join(variantsDir, 'kiem-tra.md'), '# Phiếu biến thể');
    fs.writeFileSync(path.join(variantsDir, 'quang-cao.csv'), '\uFEFFten_quang_cao,tep,ti_le,ma\nA,a.mp4,9x16,NOEL\nB,b.mp4,4x5,NOEL\nC,c.mp4,9x16,CHAT-LIEU\n');
    fs.writeFileSync(ledger, JSON.stringify({ version: 1, viec: [{ id: 'e2e1', nguon: 'clip.mp4', san_pham: null,
      phong_cach: 'thuong-mai', slug, trang_thai: 'xong', canh_bao: [], thong_diep: '', tao_luc: '2026-12-10T10:00:00+07:00',
      giay: 12, goi_dang: `thanh-pham/${slug}/goi-dang` }] }));
    const response = await request.get('/api/tu-dong/viec');
    expect(response.status()).toBe(200);
    expect((await response.json()).viec[0].co_goi).toBe(true);
    expect((await response.json()).viec[0].chu_claude).toBe(false);
    expect((await response.json()).viec[0].ti_le).toEqual(['9x16', '4x5', 'web']);
    expect((await response.json()).viec[0].so_bien_the).toBe(2);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/');
    await page.locator('#tu-dong-panel summary').click();
    await expect(page.getByTestId('tu-dong-viec-e2e1')).toBeVisible();
    await expect(page.getByTestId('tu-dong-viec-e2e1')).toContainText('viết caption cho video e2e-video-tu-dong');
    await expect(page.getByTestId('tu-dong-viec-e2e1')).toContainText('Tỉ lệ: 9:16 · 4:5 · Web');
    await expect(page.getByTestId('tu-dong-viec-e2e1').getByRole('link', { name: 'Ảnh bìa 4:5' })).toBeVisible();
    await expect(page.getByTestId('tu-dong-viec-e2e1')).toContainText('2 biến thể quảng cáo');
    await expect(page.getByTestId('tu-dong-viec-e2e1').getByRole('link', { name: 'CSV quảng cáo' })).toBeVisible();
    await page.getByTestId('tu-dong-viec-e2e1').evaluate((row) => row.setAttribute('data-e2e-keep-node', 'yes'));
    await page.locator('#tu-dong-panel summary').click();
    await page.locator('#tu-dong-panel summary').click();
    await expect(page.getByTestId('tu-dong-viec-e2e1')).toHaveAttribute('data-e2e-keep-node', 'yes');
    expect((await request.get(`/api/tu-dong/tep?slug=${slug}&ten=anh-bia.png`)).status()).toBe(200);
    expect((await request.get(`/api/tu-dong/tep?slug=${slug}&ten=anh-bia-4x5.png`)).status()).toBe(200);
    expect((await request.get(`/api/tu-dong/tep?slug=${slug}&ten=poster-web.jpg`)).status()).toBe(200);
    expect(await (await request.get(`/api/tu-dong/tep?slug=${slug}&ten=bien-the-kiem-tra.md`)).text()).toContain('Phiếu biến thể');
    expect((await request.get(`/api/tu-dong/tep?slug=${slug}&ten=bien-the-quang-cao.csv`)).status()).toBe(200);
    expect((await request.get(`/api/tu-dong/tep?slug=${slug}&ten=bien-the%2Fquang-cao.csv`)).status()).toBe(400);
    expect((await request.get('/api/tu-dong/tep?slug=../x&ten=kiem-tra.md')).status()).toBe(400);
    expect((await request.get(`/api/tu-dong/tep?slug=${slug}&ten=video-9x16.mp4`)).status()).toBe(400);
    expect((await request.get('/api/tu-dong/tep?slug=slug-khong-co&ten=kiem-tra.md')).status()).toBe(404);
    fs.writeFileSync(path.join(workDir, 'chu_dang.toml'), 'version = 1\n');
    expect((await (await request.get('/api/tu-dong/viec')).json()).viec[0].chu_claude).toBe(true);
    await page.reload();
    await page.locator('#tu-dong-panel summary').click();
    await expect(page.getByTestId('tu-dong-viec-e2e1')).toContainText('Chữ do Claude viết');
    fs.writeFileSync(ledger, JSON.stringify({ version: 1, viec: [{ id: 'e2e2', nguon: 'loi.mp4', san_pham: null,
      phong_cach: 'thuong-mai', slug: 'e2e-failed', trang_thai: 'loi', canh_bao: [], thong_diep: 'Lỗi thử',
      tao_luc: '2026-12-10T10:01:00+07:00', giay: 1, goi_dang: null }] }));
    await page.reload();
    await page.locator('#tu-dong-panel summary').click();
    await expect(page.getByTestId('tu-dong-summary')).toContainText('1 lỗi');
    const dimensions = await page.evaluate(() => ({ width: document.documentElement.scrollWidth, viewport: document.documentElement.clientWidth,
      offenders: [...document.querySelectorAll('body *')].filter((el) => el.getBoundingClientRect().right > document.documentElement.clientWidth + 1).slice(0, 12).map((el) => [el.tagName, el.id, el.className, Math.round(el.getBoundingClientRect().right)]) }));
    expect(dimensions.width, JSON.stringify(dimensions.offenders)).toBeLessThanOrEqual(dimensions.viewport);
  } finally {
    if (original) fs.writeFileSync(ledger, original); else fs.rmSync(ledger, { force: true });
    fs.rmSync(path.join(dataRoot, 'dung-video', 'thanh-pham', slug), { recursive: true, force: true });
  }
});
