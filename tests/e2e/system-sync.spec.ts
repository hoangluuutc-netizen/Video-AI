import { test, expect } from '@playwright/test';

async function waitForDashboardReady(page) {
  await page.goto('/');
  await expect(page.getByTestId('stepper-tab-1')).toBeVisible();
  await page.getByTestId('stepper-tab-2').click();
  await expect(page.getByTestId('product-select')).toBeVisible();
  await expect
    .poll(async () => page.getByTestId('product-select').locator('option').count(), { timeout: 10000 })
    .toBeGreaterThan(1);
}

async function openStep4AdvancedVeo3(page) {
  await page.getByTestId('stepper-tab-4').click();
  const advDetails = page.locator('#step-4-review > details.compact-fold');
  if ((await advDetails.getAttribute('open')) === null) {
    await advDetails.locator('> summary').click();
  }
}

test.describe('Hệ thống Đội làm Video AI — Đồng bộ State, Tiền tệ & UX (6 Bước)', () => {
  test('Test 1 — Đồng bộ State khi đổi Sản phẩm & Nhân vật (Bước 2 -> Bước 4 & Banner Hook/Kịch bản)', async ({ page }) => {
    await waitForDashboardReady(page);

    const productSel = page.getByTestId('product-select');
    const charSel = page.getByTestId('character-select');

    // 1. Đổi sang Vòi sen phòng tắm + Linh Đan ở Bước 2
    await productSel.selectOption('voi-sen-phong-tam');
    await charSel.selectOption('linh-dan');

    const banner = page.getByTestId('sync-stale-banner');
    await expect(banner).toBeVisible();

    const rawIdea = await page.getByTestId('raw-idea-input').inputValue();
    expect(rawIdea).toContain('Vòi sen phòng tắm');
    expect(rawIdea).toContain('Linh Đan');
    expect(rawIdea).not.toContain('Bình Giữ Nhiệt');
    expect(rawIdea).not.toContain('Minh Anh');

    const analysisText = await page.getByTestId('sample-analysis-card').innerText();
    expect(analysisText).toContain('Vòi sen phòng tắm');
    expect(analysisText).toContain('Linh Đan');
    expect(analysisText).not.toContain('Bình Giữ Nhiệt');
    expect(analysisText).not.toContain('249.000đ');

    const prodImgSrc = await page.getByTestId('preview-product-box').locator('img').getAttribute('src');
    expect(prodImgSrc).toContain('voi-sen-phong-tam');
    expect(prodImgSrc).not.toContain('binh-thuy-tinh-giu-nhiet.png');
    await expect(page.getByTestId('status-product')).toContainText('voi-sen-phong-tam');

    const charImgSrc = await page.getByTestId('preview-character-box').locator('img').getAttribute('src');
    expect(charImgSrc).toContain('linh-dan');

    // Bấm Áp dụng lại -> banner biến mất
    await page.getByTestId('reapply-sync-btn').click();
    await expect(banner).toBeHidden();

    // Sang Bước 4 kiểm tra Bảng phân cảnh, Prompt Veo 3.1 & 3 Bìa
    await openStep4AdvancedVeo3(page);

    const sceneActionValues = await page
      .locator('[data-testid="scenes-tbody"] tr td:nth-child(7) textarea')
      .evaluateAll((els) => els.map((el) => (el as HTMLTextAreaElement).value));
    expect(sceneActionValues.length).toBeGreaterThanOrEqual(4);
    const joinedActions = sceneActionValues.join('\n');
    expect(joinedActions).toContain('Vòi sen phòng tắm');
    expect(joinedActions).toContain('Linh Đan');
    expect(joinedActions).not.toContain('Bình Giữ Nhiệt');
    expect(joinedActions).not.toContain('249.000đ');

    const veo3HeaderText = await page.getByTestId('veo3-studio-cards').innerText();
    const veo3PromptValues = await page
      .locator('[data-testid="veo3-studio-cards"] textarea')
      .evaluateAll((els) => els.map((el) => (el as HTMLTextAreaElement).value));
    const veo3Text = `${veo3HeaderText}\n${veo3PromptValues.join('\n')}`;
    expect(veo3Text).toContain('Vòi sen phòng tắm');
    expect(veo3Text).toContain('Linh Đan');
    expect(veo3Text).not.toContain('Bình Giữ Nhiệt');
    expect(veo3Text).not.toContain('249.000đ');

    const coversText = await page.getByTestId('covers-container').innerText();
    expect(coversText).toContain('849.000đ');
    expect(coversText).not.toContain('GIỮ NHIỆT 24 GIỜ');

    // 2. Quay lại Bước 2 đổi ngược sang Bình Giữ Nhiệt + Minh Anh
    await page.getByTestId('stepper-tab-2').click();
    await productSel.selectOption('sample-product');
    await charSel.selectOption('sample-kol');
    await expect(banner).toBeVisible();

    const rawIdeaBack = await page.getByTestId('raw-idea-input').inputValue();
    expect(rawIdeaBack).toContain('Bình Giữ Nhiệt');
    expect(rawIdeaBack).toContain('Minh Anh');
    expect(rawIdeaBack).not.toContain('Vòi sen phòng tắm');

    await openStep4AdvancedVeo3(page);
    const coversBack = await page.getByTestId('covers-container').innerText();
    expect(coversBack).toContain('249.000đ');
    expect(coversBack).not.toContain('849.000đ');
  });

  test('Test 2 — Chuẩn hóa định dạng giá tiền VND (849.000đ / 249.000đ)', async ({ page }) => {
    await waitForDashboardReady(page);

    const productSel = page.getByTestId('product-select');
    const optionTexts = await productSel.locator('option').allInnerTexts();
    const joinedOpts = optionTexts.join(' | ');
    expect(joinedOpts).toContain('849.000đ');
    expect(joinedOpts).toContain('249.000đ');
    expect(joinedOpts).not.toMatch(/(?<!\.)\b849000\b/);
    expect(joinedOpts).not.toMatch(/(?<!\.)\b249000\b/);

    await productSel.selectOption('voi-sen-phong-tam');
    await page.getByTestId('reapply-sync-btn').click();

    const scriptValues = await page
      .locator('[data-testid="script-blocks-container"] textarea')
      .evaluateAll((els) => els.map((el) => (el as HTMLTextAreaElement).value));
    expect(scriptValues.join('\n')).toContain('849.000đ');
    expect(scriptValues.join('\n')).not.toMatch(/(?<!\.)\b849000\b/);

    await openStep4AdvancedVeo3(page);
    const coversText = await page.getByTestId('covers-container').innerText();
    expect(coversText).toContain('849.000đ');
    expect(coversText).not.toMatch(/(?<!\.)\b849000\b/);
  });

  test('Test 3 — Đồng bộ chi phí Local ($0) & trạng thái AI', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('stepper-tab-1').click();
    await page.getByTestId('preset-free-btn').click();

    await expect(page.getByTestId('cfg-ai-scene-count')).toBeDisabled();
    await expect(page.getByTestId('cost-verdict')).toContainText('Chế độ Local $0 — không gọi Cloud AI (0 token API)');

    await page.getByTestId('stepper-tab-6').click();
    const adv6 = page.locator('#step-6-export > details.compact-fold');
    if ((await adv6.getAttribute('open')) === null) {
      await adv6.locator('> summary').click();
    }
    const batchText = page.getByTestId('batch-summary-text');
    await expect(batchText).toContainText('$0.00/video');
    await expect(batchText).toContainText('Tổng lô: $0.00');
  });

  test('Test 4 — Kiểm tra UX/UI (Thu gọn 15 Hook ở Bước 2 & Trạng thái rỗng Audio ở Bước 4)', async ({ page }) => {
    await waitForDashboardReady(page);

    const adv2 = page.locator('#step-2-assets > details.compact-fold');
    if ((await adv2.getAttribute('open')) === null) {
      await adv2.locator('> summary').click();
    }

    const hookContainer = page.getByTestId('hook-list-container');
    await expect(hookContainer).toBeHidden();

    await page.getByTestId('toggle-hooks-list').click();
    await expect(hookContainer).toBeVisible();
    await expect(hookContainer.locator('.hook-item')).toHaveCount(15);

    await page.getByTestId('stepper-tab-4').click();
    await expect(page.getByTestId('voiceover-play-btn')).toBeDisabled();
    await expect(page.getByTestId('voiceover-empty-label')).toHaveText(
      'Chưa có file giọng đọc — bấm Bước 2 để sinh giọng đọc'
    );
  });
});
