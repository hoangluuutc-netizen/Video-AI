import { test, expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const dataRoot = process.env.E2E_DATA_ROOT || path.resolve(process.cwd(), '.e2e-tmp', 'data');
const thanhPhamRoot = path.join(dataRoot, 'dung-video', 'thanh-pham');
const lichDir = path.join(thanhPhamRoot, '_lich-dang');
const tuDongDir = path.join(thanhPhamRoot, '_tu-dong');
const TINY_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/XioAAAAASUVORK5CYII=',
  'base64'
);

let sampleMp4: Buffer;

function createTinyMp4Buffer(): Buffer {
  const tmpFile = path.join(os.tmpdir(), `e2e-lich-dang-${process.pid}.mp4`);
  try {
    execFileSync(
      'ffmpeg',
      [
        '-hide_banner', '-loglevel', 'error', '-y',
        '-f', 'lavfi', '-i', 'color=c=0x1e293b:s=180x320:d=0.5',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
        tmpFile
      ],
      { stdio: 'ignore', windowsHide: true }
    );
    return fs.readFileSync(tmpFile);
  } finally {
    fs.rmSync(tmpFile, { force: true });
  }
}

interface MockPackOptions {
  slug: string;
  ten?: string;
  captionTiktok?: string;
  captionFacebook?: string;
  kiemTra?: string;
  co4x5?: boolean;
  coAnhBia?: boolean;
}

function writeMockPack(opts: MockPackOptions) {
  const packDir = path.join(thanhPhamRoot, opts.slug, 'goi-dang');
  fs.mkdirSync(packDir, { recursive: true });
  fs.writeFileSync(path.join(packDir, 'video-9x16.mp4'), sampleMp4);
  if (opts.co4x5) {
    fs.writeFileSync(path.join(packDir, 'video-4x5.mp4'), sampleMp4);
  }
  if (opts.coAnhBia !== false) {
    fs.writeFileSync(path.join(packDir, 'anh-bia.png'), TINY_PNG);
  }
  fs.writeFileSync(
    path.join(packDir, 'caption-tiktok.txt'),
    opts.captionTiktok ?? `Chữ đăng TikTok cho ${opts.slug}\nDòng thứ hai.`
  );
  fs.writeFileSync(
    path.join(packDir, 'caption-facebook.txt'),
    opts.captionFacebook ?? `Chữ đăng Facebook cho ${opts.slug}\nDòng thứ hai.`
  );
  fs.writeFileSync(
    path.join(packDir, 'kiem-tra.md'),
    opts.kiemTra ?? [
      '# Phiếu kiểm',
      '## Tự kiểm',
      '- Chữ đăng bài: do Claude viết',
      '## Số và giá',
      '- Không phát hiện cụm số/giá.',
      '## Từ ngữ quảng cáo',
      '- Không phát hiện từ ngữ cần lưu ý.'
    ].join('\n')
  );
  if (opts.ten) {
    fs.mkdirSync(tuDongDir, { recursive: true });
    const ledgerPath = path.join(tuDongDir, 'so-viec.json');
    let existing: { version: number; viec: Array<Record<string, unknown>> } = { version: 1, viec: [] };
    if (fs.existsSync(ledgerPath)) {
      try {
        existing = JSON.parse(fs.readFileSync(ledgerPath, 'utf8'));
      } catch {
        existing = { version: 1, viec: [] };
      }
    }
    existing.viec = (existing.viec || []).filter((item) => item.slug !== opts.slug);
    existing.viec.push({
      id: `id-${opts.slug}`,
      nguon: opts.ten,
      slug: opts.slug,
      trang_thai: 'xong',
      tao_luc: '2026-12-16T08:00:00+07:00'
    });
    fs.writeFileSync(ledgerPath, JSON.stringify(existing, null, 2), 'utf8');
  }
  return packDir;
}

function cleanThanhPham(slugs: string[]) {
  for (const slug of slugs) {
    fs.rmSync(path.join(thanhPhamRoot, slug), { recursive: true, force: true });
  }
  fs.rmSync(lichDir, { recursive: true, force: true });
  fs.rmSync(path.join(tuDongDir, 'so-viec.json'), { force: true });
}

async function setupBrowserGuards(page: Page) {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('pageerror', (err) => {
    pageErrors.push(err.message);
  });

  await page.addInitScript(() => {
    const opened: Array<{ url: string; target?: string; features?: string }> = [];
    const copied: string[] = [];
    (window as unknown as Record<string, unknown>).__openedUrls = opened;
    (window as unknown as Record<string, unknown>).__copiedTexts = copied;
    window.open = ((url?: string | URL, target?: string, features?: string) => {
      opened.push({ url: String(url || ''), target, features });
      return null;
    }) as typeof window.open;
    try {
      Object.defineProperty(navigator, 'clipboard', {
        configurable: true,
        value: {
          writeText: async (text: string) => {
            copied.push(String(text));
          }
        }
      });
    } catch {
      // ignore
    }
  });

  return {
    assertNoErrors({ allowExpected409 = false } = {}) {
      const unexpected = allowExpected409
        ? consoleErrors.filter((msg) => !/status of 409 \(Conflict\)/i.test(msg))
        : consoleErrors;
      expect(unexpected, `Console errors: ${unexpected.join('\n')}`).toEqual([]);
      expect(pageErrors, `Page errors: ${pageErrors.join('\n')}`).toEqual([]);
    }
  };
}

async function openLichDangPanel(page: Page) {
  await page.goto('/');
  await expect(page.getByTestId('lich-dang-card')).toBeVisible();
  const card = page.getByTestId('lich-dang-card');
  if ((await card.getAttribute('open')) === null) {
    await page.getByTestId('lich-dang-summary').click();
  }
}

test.beforeAll(() => {
  sampleMp4 = createTinyMp4Buffer();
});

test('1 — Trạng thái trống khi chưa có gói đăng', async ({ page }) => {
  cleanThanhPham([]);
  const guards = await setupBrowserGuards(page);
  await openLichDangPanel(page);

  await expect(page.getByTestId('lich-dang-summary')).toHaveText('🗓️ Lịch đăng — chưa có video');
  await expect(page.getByTestId('lich-dang-card')).toContainText(
    'Chưa có video nào có gói đăng. Thả video vào thư mục tự động trước.'
  );
  guards.assertNoErrors();
});

test('2 — Luồng trọn: xem, duyệt kèm giờ dự kiến, Đăng 3 bước, đã hẹn, đã đăng', async ({ page }) => {
  const slug = 'e2e-luong-tron';
  cleanThanhPham([slug]);
  const guards = await setupBrowserGuards(page);

  try {
    writeMockPack({
      slug,
      ten: 'Ví da bò thủ công mẫu 1',
      captionTiktok: 'Ví da bò may tay tỉ mỉ\nBền đẹp theo năm tháng.'
    });

    await openLichDangPanel(page);
    await expect(page.getByTestId('lich-dang-summary')).toContainText('2 chờ duyệt');

    const clipCard = page.getByTestId(`lich-dang-clip-${slug}`);
    await expect(clipCard).toBeVisible();
    const ttRow = page.getByTestId(`lich-dang-kenh-${slug}-tiktok`);
    await expect(ttRow).toContainText('Chưa duyệt');

    // Mở phiếu duyệt
    await ttRow.getByRole('button', { name: 'Xem và duyệt' }).click();
    const dialog = page.getByTestId('lich-dang-phieu');
    await expect(dialog).toBeVisible();
    await expect(dialog.locator('.lich-dang-banner--loi')).toBeHidden(); // chưa có lỗi thì không hiện khung đỏ trống
    await expect(dialog).toContainText('Ví da bò may tay tỉ mỉ');

    // Tích đủ các ô xác nhận
    const checkboxes = dialog.locator('input[type="checkbox"]');
    const count = await checkboxes.count();
    expect(count).toBeGreaterThanOrEqual(2);
    for (let i = 0; i < count; i++) {
      await expect(checkboxes.nth(i)).not.toBeChecked();
      await checkboxes.nth(i).check();
    }

    // Nhập giờ dự kiến (ngày tương lai gần)
    await dialog.locator('#ld-phieu-ngay').fill('2026-12-20');
    await dialog.locator('#ld-phieu-gio').fill('19:00');

    const approveBtn = dialog.getByRole('button', { name: 'Duyệt cho TikTok' });
    await expect(approveBtn).toBeEnabled();
    await approveBtn.click();
    await expect(dialog).not.toBeVisible();

    // Sau duyệt kèm giờ dự kiến: vẫn là "Đã duyệt · chưa đăng", KHÔNG tự nhảy sang "Đã hẹn giờ"
    await expect(ttRow).toContainText('Đã duyệt · chưa đăng');
    await expect(ttRow).toContainText('Dự kiến 19:00 20/12 — chưa đặt trên TikTok');

    // Bấm "Đăng lên TikTok" → kiểm tra window.open giả + clipboard + khung 3 bước
    await ttRow.getByRole('button', { name: 'Đăng lên TikTok' }).click();

    const buoc = page.getByTestId('lich-dang-buoc');
    await expect(buoc).toBeVisible();
    await expect(buoc).toContainText('Kéo tệp video-9x16.mp4');
    await expect(buoc).toContainText('anh-bia.png');
    await expect(buoc).toContainText('Dán chữ đăng bài bằng Ctrl+V');
    await expect(buoc).toContainText('19:00 20/12');

    const openedUrls = await page.evaluate(() => (window as unknown as { __openedUrls: Array<{ url: string }> }).__openedUrls);
    expect(openedUrls.map((x) => x.url)).toEqual(['https://www.tiktok.com/tiktokstudio/upload']);

    const copiedTexts = await page.evaluate(() => (window as unknown as { __copiedTexts: string[] }).__copiedTexts);
    expect(copiedTexts.some((t) => t.includes('Ví da bò may tay tỉ mỉ'))).toBe(true);

    // Đánh dấu "Đã hẹn giờ trên TikTok"
    await buoc.getByRole('button', { name: 'Đã hẹn giờ trên TikTok' }).click();
    await expect(buoc).not.toBeVisible();

    await expect(ttRow).toContainText('Đã hẹn giờ');
    await expect(page.getByTestId('lich-dang-lich')).toContainText('Ví da bò thủ công mẫu 1');
    await expect(page.getByTestId('lich-dang-lich')).toContainText('19:00');

    // Đánh dấu "Đã đăng rồi"
    await ttRow.getByRole('button', { name: 'Đã đăng rồi' }).click();
    await expect(ttRow).toContainText('Đã đăng');

    // Chuyển bộ lọc sang "Đã đăng" và xác nhận clip xuất hiện
    await page.getByTestId('lich-dang-loc-da-dang').click();
    await expect(page.getByTestId(`lich-dang-clip-${slug}`)).toBeVisible();

    guards.assertNoErrors();
  } finally {
    cleanThanhPham([slug]);
  }
});

test('3 — Nút duyệt mờ khi thiếu tích và đóng bằng Esc dừng video, trả focus', async ({ page }) => {
  const slug = 'e2e-thieu-tich';
  cleanThanhPham([slug]);
  const guards = await setupBrowserGuards(page);

  try {
    writeMockPack({
      slug,
      kiemTra: [
        '# Phiếu kiểm',
        '## Tự kiểm',
        '- Chữ đăng bài: máy tự cắt từ lời nói (bản nháp)',
        '## Số và giá',
        '- 00:00:01,000 — 199k (phụ đề)',
        '## Từ ngữ quảng cáo',
        '- Không phát hiện.'
      ].join('\n')
    });

    await openLichDangPanel(page);
    const ttRow = page.getByTestId(`lich-dang-kenh-${slug}-tiktok`);
    const openBtn = ttRow.getByRole('button', { name: 'Xem và duyệt' });
    await openBtn.click();

    const dialog = page.getByTestId('lich-dang-phieu');
    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText(`Chữ do máy cắt từ lời nói. Muốn hay hơn: nhắn Claude “viết caption cho video ${slug}”.`);
    await expect(dialog.getByRole('button', { name: /tích hết|chọn tất cả/i })).toHaveCount(0);

    const approveBtn = dialog.getByRole('button', { name: 'Duyệt cho TikTok' });
    await expect(approveBtn).toBeDisabled();
    await expect(dialog).toContainText('Còn thiếu 3 mục');

    const checkboxes = dialog.locator('input[type="checkbox"]');
    await expect(checkboxes).toHaveCount(3);
    await checkboxes.nth(0).check();
    await checkboxes.nth(1).check();
    await expect(approveBtn).toBeDisabled();
    await expect(dialog).toContainText('Còn thiếu 1 mục');

    await checkboxes.nth(2).check();
    await expect(approveBtn).toBeEnabled();

    // Đóng bằng Esc → video bị gỡ src và focus quay về nút mở
    await page.keyboard.press('Escape');
    await expect(dialog).not.toBeVisible();
    const videoSrcAfterClose = await dialog.locator('video').evaluate((v) => v.getAttribute('src'));
    expect(videoSrcAfterClose).toBeNull();
    await expect(openBtn).toBeFocused();

    guards.assertNoErrors();
  } finally {
    cleanThanhPham([slug]);
  }
});

test('4 — CHẶN theo kênh cần lý do >= 15 ký tự; Facebook 4:5 hỏi tỉ lệ và có Mở lịch Facebook', async ({ page }) => {
  const slug = 'e2e-tu-chan';
  cleanThanhPham([slug]);
  const guards = await setupBrowserGuards(page);

  try {
    writeMockPack({
      slug,
      co4x5: true,
      kiemTra: [
        '# Phiếu kiểm',
        '## Tự kiểm',
        '- Chữ đăng bài: do Claude viết',
        '## Số và giá',
        '- Không phát hiện cụm số/giá.',
        '## Từ ngữ quảng cáo',
        '- CHẶN: “duy nhất” — TikTok'
      ].join('\n')
    });

    await openLichDangPanel(page);
    const ttRow = page.getByTestId(`lich-dang-kenh-${slug}-tiktok`);
    await ttRow.getByRole('button', { name: 'Xem và duyệt' }).click();

    const dialog = page.getByTestId('lich-dang-phieu');
    await expect(dialog).toBeVisible();
    await expect(dialog.getByTestId('lich-dang-phieu-chan')).toContainText('Cụm quảng cáo bị chặn: “duy nhất”');
    await expect(dialog).toContainText('Không có giấy tờ thì sửa video hoặc chữ, đừng duyệt.');

    const checkboxes = dialog.locator('input[type="checkbox"]');
    for (let i = 0; i < (await checkboxes.count()); i++) await checkboxes.nth(i).check();

    const approveBtn = dialog.getByRole('button', { name: 'Duyệt cho TikTok' });
    await expect(approveBtn).toBeDisabled();

    // Lý do quá ngắn (< 15 ký tự)
    await dialog.locator('#ld-phieu-ly-do-chan').fill('Quá ngắn');
    await expect(approveBtn).toBeDisabled();

    // Đủ >= 15 ký tự
    await dialog.locator('#ld-phieu-ly-do-chan').fill('Có giấy xác nhận độc quyền số 123/2026 do hãng cấp.');
    await expect(approveBtn).toBeEnabled();
    await approveBtn.click();
    await expect(dialog).not.toBeVisible();
    await expect(ttRow).toContainText('Đã duyệt · chưa đăng');

    // Facebook không bị CHẶN vì cụm CHẶN chỉ ở TikTok
    const fbRow = page.getByTestId(`lich-dang-kenh-${slug}-facebook`);
    await fbRow.getByRole('button', { name: 'Xem và duyệt' }).click();
    await expect(dialog).toBeVisible();
    await expect(dialog.getByTestId('lich-dang-phieu-chan')).toHaveCount(0);
    await expect(dialog.getByRole('button', { name: 'Xem bản 4:5' })).toBeVisible();

    const fbBoxes = dialog.locator('input[type="checkbox"]');
    for (let i = 0; i < (await fbBoxes.count()); i++) await fbBoxes.nth(i).check();
    await dialog.getByRole('button', { name: 'Duyệt cho Facebook' }).click();
    await expect(dialog).not.toBeVisible();

    // Facebook có 4:5 -> bấm Đăng lên Facebook hỏi chọn 9:16 hay 4:5
    await fbRow.getByRole('button', { name: 'Đăng lên Facebook' }).click();
    const ratioBox = page.getByTestId(`lich-dang-chon-ti-le-${slug}`);
    await expect(ratioBox).toBeVisible();
    await expect(ratioBox.locator('input[value="9x16"]')).toBeChecked();
    await ratioBox.locator('input[value="4x5"]').check();
    await ratioBox.getByRole('button', { name: 'Mở trang & thư mục' }).click();

    const buoc = page.getByTestId('lich-dang-buoc');
    await expect(buoc).toBeVisible();
    await expect(buoc).toContainText('video-4x5.mp4');
    await expect(buoc.getByRole('link', { name: 'Mở lịch Facebook' })).toHaveAttribute(
      'href',
      'https://business.facebook.com/latest/content_calendar'
    );

    const openedUrls = await page.evaluate(() => (window as unknown as { __openedUrls: Array<{ url: string }> }).__openedUrls);
    expect(openedUrls.map((x) => x.url)).toEqual(['https://business.facebook.com/latest/reels_composer']);

    guards.assertNoErrors();
  } finally {
    cleanThanhPham([slug]);
  }
});

test('5 — Đổi caption sau duyệt quay về chưa duyệt kèm lý do; bản đã hẹn thành bản cũ và duyệt lại giữ giờ', async ({ page }) => {
  const slugA = 'e2e-doi-sau-duyet';
  const slugB = 'e2e-hen-ban-cu';
  cleanThanhPham([slugA, slugB]);
  const guards = await setupBrowserGuards(page);

  try {
    const packA = writeMockPack({ slug: slugA, captionTiktok: 'Caption ban đầu A' });
    const packB = writeMockPack({ slug: slugB, captionTiktok: 'Caption ban đầu B' });

    await openLichDangPanel(page);

    // Duyệt slugA (chưa hẹn)
    const rowA = page.getByTestId(`lich-dang-kenh-${slugA}-tiktok`);
    await rowA.getByRole('button', { name: 'Xem và duyệt' }).click();
    const dialog = page.getByTestId('lich-dang-phieu');
    for (let i = 0; i < (await dialog.locator('input[type="checkbox"]').count()); i++) {
      await dialog.locator('input[type="checkbox"]').nth(i).check();
    }
    await dialog.getByRole('button', { name: 'Duyệt cho TikTok' }).click();
    await expect(rowA).toContainText('Đã duyệt · chưa đăng');

    // Duyệt + hẹn giờ slugB
    const rowB = page.getByTestId(`lich-dang-kenh-${slugB}-tiktok`);
    await rowB.getByRole('button', { name: 'Xem và duyệt' }).click();
    for (let i = 0; i < (await dialog.locator('input[type="checkbox"]').count()); i++) {
      await dialog.locator('input[type="checkbox"]').nth(i).check();
    }
    await dialog.locator('#ld-phieu-ngay').fill('2026-12-22');
    await dialog.locator('#ld-phieu-gio').fill('20:30');
    await dialog.getByRole('button', { name: 'Duyệt cho TikTok' }).click();
    await rowB.getByRole('button', { name: 'Đăng lên TikTok' }).click();
    await page.getByTestId('lich-dang-buoc').getByRole('button', { name: 'Đã hẹn giờ trên TikTok' }).click();
    await expect(rowB).toContainText('Đã hẹn giờ');

    // Sửa caption trên đĩa cho cả hai
    fs.writeFileSync(path.join(packA, 'caption-tiktok.txt'), 'Caption đã sửa mới A');
    fs.writeFileSync(path.join(packB, 'caption-tiktok.txt'), 'Caption đã sửa mới B');

    await openLichDangPanel(page);

    // slugA quay về "Chưa duyệt" kèm lý do
    const rowAAfter = page.getByTestId(`lich-dang-kenh-${slugA}-tiktok`);
    await expect(rowAAfter).toContainText('Chưa duyệt');
    await expect(rowAAfter).toContainText('Video hoặc chữ đã đổi sau khi duyệt.');

    // slugB hiện "Bản đã hẹn là bản cũ", nhắc xóa lịch cũ và nút "Duyệt lại bản mới"
    const rowBAfter = page.getByTestId(`lich-dang-kenh-${slugB}-tiktok`);
    await expect(rowBAfter).toContainText('Bản đã hẹn là bản cũ');
    await expect(rowBAfter).toContainText('Nhớ xóa lịch cũ trên TikTok trước khi hẹn bản mới.');

    await rowBAfter.getByRole('button', { name: 'Duyệt lại bản mới' }).click();
    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText('Caption đã sửa mới B');
    await expect(dialog).toContainText('Nhớ xóa lịch cũ trên TikTok trước khi hẹn bản mới.');

    for (let i = 0; i < (await dialog.locator('input[type="checkbox"]').count()); i++) {
      await dialog.locator('input[type="checkbox"]').nth(i).check();
    }
    await dialog.getByRole('button', { name: 'Duyệt cho TikTok' }).click();
    await expect(dialog).not.toBeVisible();

    // Duyệt lại xong chuyển thành "Đã duyệt · chưa đăng" và giữ giờ dự kiến cũ
    await expect(rowBAfter).toContainText('Đã duyệt · chưa đăng');
    await expect(rowBAfter).toContainText('Dự kiến 20:30 22/12 — chưa đặt trên TikTok');

    guards.assertNoErrors();
  } finally {
    cleanThanhPham([slugA, slugB]);
  }
});

test('6 — Tên có ký tự HTML an toàn và 390px không tràn ngang', async ({ page }) => {
  const slug = 'e2e-ten-html-390';
  const htmlName = '<img src=x onerror="window.__xss=1"> "Áo sơ mi" \'đẹp\'';
  cleanThanhPham([slug]);
  const guards = await setupBrowserGuards(page);

  try {
    writeMockPack({ slug, ten: htmlName });

    await page.setViewportSize({ width: 390, height: 844 });
    await openLichDangPanel(page);

    const clipCard = page.getByTestId(`lich-dang-clip-${slug}`);
    await expect(clipCard).toBeVisible();
    await expect(clipCard).toContainText(htmlName);
    const xssTriggered = await page.evaluate(() => (window as unknown as { __xss?: unknown }).__xss);
    expect(xssTriggered).toBeUndefined();

    // Kiểm tra không tràn ngang ngoài trang
    const pageDims = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth
    }));
    expect(pageDims.scrollWidth).toBeLessThanOrEqual(pageDims.clientWidth);

    // Kiểm tra chiều cao nút >= 44px trên 390px
    const openBtn = clipCard.getByTestId(`lich-dang-kenh-${slug}-tiktok`).getByRole('button', { name: 'Xem và duyệt' });
    await expect(openBtn).toBeVisible();
    const btnBox = await openBtn.boundingBox();
    expect(btnBox).not.toBeNull();
    expect(btnBox!.height).toBeGreaterThanOrEqual(44);

    // Mở phiếu duyệt trên 390px: không tràn ngang, video <= 50% chiều cao màn hình
    await openBtn.click();
    const dialog = page.getByTestId('lich-dang-phieu');
    await expect(dialog).toBeVisible();

    const dialogMetrics = await page.evaluate(() => {
      const dlg = document.querySelector('[data-testid="lich-dang-phieu"]') as HTMLElement | null;
      const vid = dlg?.querySelector('video') as HTMLElement | null;
      return {
        docScrollWidth: document.documentElement.scrollWidth,
        docClientWidth: document.documentElement.clientWidth,
        dlgScrollWidth: dlg ? dlg.scrollWidth : 0,
        dlgClientWidth: dlg ? dlg.clientWidth : 0,
        vidHeight: vid ? vid.getBoundingClientRect().height : 0,
        innerHeight: window.innerHeight
      };
    });
    expect(dialogMetrics.docScrollWidth).toBeLessThanOrEqual(dialogMetrics.docClientWidth);
    expect(dialogMetrics.dlgScrollWidth).toBeLessThanOrEqual(dialogMetrics.dlgClientWidth + 1);
    expect(dialogMetrics.vidHeight).toBeLessThanOrEqual(dialogMetrics.innerHeight * 0.5 + 1);

    guards.assertNoErrors();
  } finally {
    cleanThanhPham([slug]);
  }
});

test('7 — 409 đổi nội dung lúc mở phiếu bỏ hết tích; giữ chữ trong 3 bước khi tải lại; mat_goi và sổ hỏng', async ({ page }) => {
  const slug = 'e2e-edge-409';
  cleanThanhPham([slug]);
  const guards = await setupBrowserGuards(page);

  try {
    const packDir = writeMockPack({ slug, captionTiktok: 'Nội dung bản 1' });
    await openLichDangPanel(page);

    // 1) Mở phiếu, tích hết, nhưng sửa caption trên đĩa trước khi bấm duyệt -> 409 reload & bỏ hết tích
    const ttRow = page.getByTestId(`lich-dang-kenh-${slug}-tiktok`);
    await ttRow.getByRole('button', { name: 'Xem và duyệt' }).click();
    const dialog = page.getByTestId('lich-dang-phieu');
    const boxesBefore = dialog.locator('input[type="checkbox"]');
    for (let i = 0; i < (await boxesBefore.count()); i++) await boxesBefore.nth(i).check();

    fs.writeFileSync(path.join(packDir, 'caption-tiktok.txt'), 'Nội dung bản 2 vừa đổi');
    await dialog.getByRole('button', { name: 'Duyệt cho TikTok' }).click();

    await expect(dialog).toBeVisible();
    await expect(dialog).toContainText('Video hoặc chữ vừa đổi, hãy xem lại.');
    await expect(dialog).toContainText('Nội dung bản 2 vừa đổi');
    const boxesAfter = dialog.locator('input[type="checkbox"]');
    for (let i = 0; i < (await boxesAfter.count()); i++) {
      await expect(boxesAfter.nth(i)).not.toBeChecked();
    }

    // Tích lại và duyệt thành công
    for (let i = 0; i < (await boxesAfter.count()); i++) await boxesAfter.nth(i).check();
    await dialog.getByRole('button', { name: 'Duyệt cho TikTok' }).click();
    await expect(dialog).not.toBeVisible();

    // 2) Mở khung 3 bước, gõ link rồi kích hoạt visibilitychange -> không mất chữ đang gõ
    await ttRow.getByRole('button', { name: 'Đăng lên TikTok' }).click();
    const buoc = page.getByTestId('lich-dang-buoc');
    await expect(buoc).toBeVisible();
    await buoc.locator('#ld-buoc-link').fill('https://www.tiktok.com/@shop/video/123456');
    await page.evaluate(() => {
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await page.waitForTimeout(300);
    await expect(buoc.locator('#ld-buoc-link')).toHaveValue('https://www.tiktok.com/@shop/video/123456');

    // Hẹn giờ rồi xóa gói trên đĩa -> kiểm tra mat_goi trên lịch
    await buoc.locator('#ld-buoc-ngay').fill('2026-12-24');
    await buoc.locator('#ld-buoc-gio').fill('18:00');
    await buoc.getByRole('button', { name: 'Đã hẹn giờ trên TikTok' }).click();
    await expect(buoc).not.toBeVisible();
    // Trang đóng khung 3 bước rồi mới tải lại /api/lich-dang. Chờ dòng kênh hiện trạng thái mới
    // (tức lượt tải lại đã xong) rồi mới xóa gói, kẻo máy chủ đang đọc dở gói thì trả 500.
    await expect(ttRow).toContainText('Đã hẹn giờ');

    fs.rmSync(path.join(thanhPhamRoot, slug), { recursive: true, force: true });
    await openLichDangPanel(page);
    const lich = page.getByTestId('lich-dang-lich');
    await expect(lich).toContainText('Không còn gói trên máy');
    await expect(lich.getByRole('button', { name: 'Đã đăng rồi' })).toBeVisible();

    // 3) Sổ hỏng -> hiện cảnh báo lỗi rõ ràng
    fs.mkdirSync(lichDir, { recursive: true });
    fs.writeFileSync(path.join(lichDir, 'lich.json'), '{hong-json', 'utf8');
    await openLichDangPanel(page);
    await expect(page.getByTestId('lich-dang-loi-so')).toContainText('Sổ lịch đăng hỏng');

    guards.assertNoErrors({ allowExpected409: true });
  } finally {
    cleanThanhPham([slug]);
  }
});
