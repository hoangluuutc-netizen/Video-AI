import { test, expect } from './fixture';

async function openDashboardWithConsoleWatch(page) {
  const errors = [];
  page.on('pageerror', (err) => errors.push(`pageerror: ${err.message}`));
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const txt = msg.text();
      if (!txt.includes('favicon')) errors.push(`console.error: ${txt}`);
    }
  });
  await page.goto('/');
  await expect(page.getByTestId('stepper-tab-1')).toBeVisible();
  await page.getByTestId('stepper-tab-2').click();
  await expect
    .poll(async () => page.getByTestId('product-select').locator('option').count(), { timeout: 10000 })
    .toBeGreaterThan(1);
  await page.getByTestId('stepper-tab-1').click();
  return errors;
}

test.describe('Quy trình 6 Bước & Reactive Conflict Guards (E2E)', () => {
  test('Kịch bản A — Chế độ real-footage ($0): không gọi AI trả phí, đi đủ 6 bước sạch sẽ', async ({ page }) => {
    const errors = await openDashboardWithConsoleWatch(page);

    // Bước 1: Chọn $0 Hoàn Toàn & xác nhận đèn Sẵn sàng
    await page.getByTestId('preset-free-btn').click();
    await expect(page.getByTestId('brain-readiness-badge')).toContainText('Sẵn sàng');
    await expect(page.getByTestId('cost-total')).toContainText('$0.00');

    // Bước 2: Chọn real-footage
    await page.getByTestId('stepper-tab-2').click();
    await page.getByTestId('execution-mode-select').selectOption('real-footage');

    // Bước 3: Kiểm tra Pipeline 4 chặng & Chạy chặng 2 ($0 không gọi AI)
    await page.getByTestId('stepper-tab-3').click();
    await page.getByTestId('btn-pipe-2').click();
    await expect(page.getByTestId('pipe-status-2')).toHaveText('Done');
    await expect(page.locator('#pipe-time-2')).toContainText('$0');

    // Bước 4: Xem đối chiếu song song & bảng cảnh
    await page.getByTestId('stepper-tab-4').click();
    await expect(page.getByTestId('side-by-side-compare').locator('.compare-card')).toHaveCount(4);

    // Bước 5: Kiểm tra QA Assistant
    await page.getByTestId('stepper-tab-5').click();
    await expect(page.getByTestId('qa-assistant-list').locator('.qa-item')).toHaveCount(4);

    // Bước 6: Kiểm tra Sổ chi phí thực tế
    await page.getByTestId('stepper-tab-6').click();
    await expect(page.getByTestId('cost-vs-actual-summary')).toContainText('Ước tính cấu hình: $0.00/video');

    expect(errors).toEqual([]);
  });

  test('Kịch bản B — Chế độ Hybrid AI: Reactive Defaults tự gán cảnh AI & theo dõi đồng bộ giọng đọc', async ({ page }) => {
    const errors = await openDashboardWithConsoleWatch(page);

    // Bước 2: Đổi sang Hybrid AI
    await page.getByTestId('stepper-tab-2').click();
    await page.getByTestId('execution-mode-select').selectOption('hybrid-ai');

    // Sang Bước 4 kiểm tra Reactive Defaults đã tự đổi Cảnh 1-2 sang ai-* và giữ Cảnh 3 ở real-product-closeup
    await page.getByTestId('stepper-tab-4').click();
    const sceneTypes = await page
      .locator('[data-testid="scenes-tbody"] tr td:nth-child(3) select')
      .evaluateAll((els) => els.map((el) => (el as HTMLSelectElement).value));
    expect(sceneTypes[0]).toBe('ai-lifestyle');
    expect(sceneTypes[1]).toBe('ai-experience');
    expect(sceneTypes[2]).toBe('real-product-closeup');

    // Chỉnh thời lượng cảnh 1 -> cảnh báo đồng bộ giọng đọc phải bật lên
    await page.locator('[data-testid="scenes-tbody"] tr:first-child td:nth-child(4) select').selectOption('8');
    await expect(page.getByTestId('conflict-guard-banner')).toBeVisible();
    await expect(page.getByTestId('conflict-guard-banner')).toContainText('Sinh lại giọng đọc');

    // Bước 5: QA Assistant phản ánh trạng thái chưa đồng bộ giọng đọc
    await page.getByTestId('stepper-tab-5').click();
    await expect(page.getByTestId('qa-assistant-list')).toContainText('WARNING');

    expect(errors).toEqual([]);
  });

  test('Kiểm thử Smart Conflict Guards — Chặn cấu hình xung đột & bỏ bước', async ({ page }) => {
    const errors = await openDashboardWithConsoleWatch(page);

    // Guard 1: Chọn Hybrid AI nhưng đặt toàn bộ cảnh thành real-footage -> Banner đỏ chặn
    await page.getByTestId('stepper-tab-2').click();
    await page.getByTestId('execution-mode-select').selectOption('hybrid-ai');

    await page.getByTestId('stepper-tab-4').click();
    const typeSelects = page.locator('[data-testid="scenes-tbody"] tr td:nth-child(3) select');
    const count = await typeSelects.count();
    for (let i = 0; i < count; i++) {
      await typeSelects.nth(i).selectOption('real-footage');
    }

    const guardBanner = page.getByTestId('conflict-guard-banner');
    await expect(guardBanner).toBeVisible();
    await expect(guardBanner).toContainText('CHẶN XUNG ĐỘT');
    await expect(guardBanner).toContainText('chưa có cảnh nào dùng nguồn AI');

    // Sang Bước 3 bấm Chạy bước 2 -> bị chặn thành Error
    await page.getByTestId('stepper-tab-3').click();
    await page.getByTestId('btn-pipe-2').click();
    await expect(page.getByTestId('pipe-status-2')).toHaveText('Error');

    // Guard 2: Bấm Dựng video (Chặng 4) khi chưa có Keyframe AI -> bị chặn Error
    await page.getByTestId('btn-pipe-4').click();
    await expect(page.getByTestId('pipe-status-4')).toHaveText('Error');

    expect(errors).toEqual([]);
  });
});

import fs from 'node:fs';
import path from 'node:path';

test('Nghiệm thu Slug mới — Nhập Slug có chữ hoa, chuyển Bước 3 chạy Chặng 1 (generate-muse-pack) thành công', async ({ page }) => {
  test.setTimeout(60000);
  const testSlugRaw = 'Voisen-linhdan-849k-E2E';
  const expectedSlug = 'voisen-linhdan-849k-e2e';
  const dataRoot = process.env.E2E_DATA_ROOT || path.join(process.cwd(), '.e2e-tmp', 'data');
  const campDir = path.join(dataRoot, 'campaigns', expectedSlug);

  try {
    fs.rmSync(campDir, { recursive: true, force: true });
    const errors = await openDashboardWithConsoleWatch(page);

    await page.getByTestId('stepper-tab-2').click();
    const slugInput = page.getByTestId('campaign-id-input');
    await slugInput.fill(testSlugRaw);
    await slugInput.blur();
    await expect(slugInput).toHaveValue(expectedSlug);

    // Chuyển sang Bước 3 và chạy Chặng 1 (generate-muse-pack)
    await page.getByTestId('stepper-tab-3').click();
    await page.getByTestId('btn-pipe-1').click();
    await expect(page.getByTestId('pipe-status-1')).toHaveText('Done', { timeout: 45000 });

    expect(fs.existsSync(path.join(campDir, 'campaign.json'))).toBe(true);
    expect(fs.existsSync(path.join(campDir, 'veo3-prompts.json'))).toBe(true);
    expect(errors).toEqual([]);
  } finally {
    try {
      fs.rmSync(campDir, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    } catch {
      // Bỏ qua nếu Windows còn giữ handle tạm của server
    }
  }
});
