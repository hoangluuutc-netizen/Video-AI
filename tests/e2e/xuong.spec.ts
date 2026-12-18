import { test, expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const dataRoot = process.env.E2E_DATA_ROOT || path.resolve(process.cwd(), '.e2e-tmp', 'data');
const dungVideoRoot = path.join(dataRoot, 'dung-video');
const dnaRoot = path.join(dungVideoRoot, 'dna');

const TINY_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/XioAAAAASUVORK5CYII=',
  'base64'
);

let sampleMp4: Buffer;

function createTinyMp4Buffer(): Buffer {
  const tmpFile = path.join(os.tmpdir(), `e2e-xuong-${process.pid}.mp4`);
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

test.beforeAll(() => {
  sampleMp4 = createTinyMp4Buffer();
});

const MOCK_CHOICES = {
  phong_cach: [
    {
      ma: 'thuong-mai',
      ten: 'Thương mại',
      mo_ta: 'Nhịp nhanh, sáng rõ, phù hợp giới thiệu sản phẩm.',
      mac_dinh: true,
      co_mau: true
    },
    {
      ma: 'dien-anh',
      ten: 'Điện ảnh',
      mo_ta: 'Hình ảnh giàu cảm xúc, nhịp kể điện ảnh.',
      mac_dinh: false,
      co_mau: true
    },
    {
      ma: 'toi-gian',
      ten: 'Tối giản',
      mo_ta: 'Ít hiệu ứng, tập trung vào lời nói và sản phẩm.',
      mac_dinh: false,
      co_mau: false
    }
  ],
  san_pham: [
    { ma: 'vi-nu-den', ten: 'Ví nữ đen', so_canh: 11 },
    { ma: 'voi-sen-inox', ten: 'Vòi sen inox', so_canh: 6 }
  ],
  ghi_chu_san_pham: 'Dùng cho chữ đăng bài. Máy chưa tự chèn cảnh sản phẩm khi dựng tự động.'
};

interface MockJob {
  id: string;
  slug: string;
  ten: string;
  phong_cach: string | null;
  phong_cach_ten: string | null;
  san_pham: string | null;
  tinh_trang: string;
  nhom: 'dang-lam' | 'can-xem' | 'xong' | 'loi';
  chu_tinh_trang: string;
  buoc_chu: string | null;
  bat_dau: string | null;
  giay: number;
  tao_luc: string;
  canh_bao: string[];
  thong_diep: string;
  co_video: boolean;
  co_goi: boolean;
  dung_duoc: boolean;
  chay_lai_duoc: boolean;
}

function makeJob(overrides: Partial<MockJob> & Pick<MockJob, 'id' | 'slug' | 'ten'>): MockJob {
  return {
    phong_cach: 'thuong-mai',
    phong_cach_ten: 'Thương mại',
    san_pham: null,
    tinh_trang: 'xong',
    nhom: 'xong',
    chu_tinh_trang: 'Đã xong',
    buoc_chu: null,
    bat_dau: null,
    giay: 360,
    tao_luc: '2026-12-16T10:00:00+07:00',
    canh_bao: [],
    thong_diep: '',
    co_video: true,
    co_goi: true,
    dung_duoc: false,
    chay_lai_duoc: false,
    ...overrides
  };
}

function makeLichDangPayload(clips: Array<{ slug: string; ten: string }>) {
  return {
    ok: true,
    loi: null,
    gio_gan_nhat: { tiktok: '19:00', facebook: '20:00' },
    trang: {
      tiktok: 'https://www.tiktok.com/tiktokstudio/upload',
      facebook: 'https://business.facebook.com/latest/reels_composer',
      facebook_lich: 'https://business.facebook.com/latest/content_calendar'
    },
    lich: [],
    bai: clips.map((c) => ({
      slug: c.slug,
      ten: c.ten,
      tao_luc: '2026-12-16T10:00:00+07:00',
      co_anh_bia: false,
      co_4x5: false,
      nguon_chu: 'claude',
      phien_ban: 'v1',
      so_gia: [],
      kenh: {
        tiktok: {
          trang_thai: 'chua-duyet',
          gio_dang: null,
          ly_do_quay_ve: null,
          canh_bao: [],
          tu_chan: [],
          can_xac_nhan: [
            { ma: 'xem-video', chu: 'Đã xem video' },
            { ma: 'xem-chu', chu: 'Đã đọc chữ đăng bài' }
          ]
        },
        facebook: {
          trang_thai: 'chua-duyet',
          gio_dang: null,
          ly_do_quay_ve: null,
          canh_bao: [],
          tu_chan: [],
          can_xac_nhan: [
            { ma: 'xem-video', chu: 'Đã xem video' },
            { ma: 'xem-chu', chu: 'Đã đọc chữ đăng bài' }
          ]
        }
      }
    }))
  };
}

function attachConsoleGuards(page: Page) {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('pageerror', (err) => {
    pageErrors.push(err.message);
  });

  return {
    assertNoErrors({ allowPatterns = [] as RegExp[] } = {}) {
      const unexpected = consoleErrors.filter(
        (text) => !allowPatterns.some((re) => re.test(text))
      );
      expect(unexpected, `Console errors: ${unexpected.join('\n')}`).toEqual([]);
      expect(pageErrors, `Page errors: ${pageErrors.join('\n')}`).toEqual([]);
    }
  };
}

async function mockDefaultApis(
  page: Page,
  {
    choices = MOCK_CHOICES,
    jobsPayload = { may_dang_chay: false, do_xuong_chay: false, cho_chay: false, loi: null, viec: [] as MockJob[] },
    lichPayload = makeLichDangPayload([])
  } = {}
) {
  await page.route('**/api/xuong/lua-chon', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: JSON.stringify(choices) })
  );
  await page.route('**/api/xuong/viec', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: JSON.stringify(jobsPayload) })
  );
  await page.route('**/api/xuong/anh*', (route) =>
    route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG })
  );
  await page.route('**/api/xuong/mau*', (route) =>
    route.fulfill({ status: 200, contentType: 'video/mp4', body: sampleMp4 })
  );
  await page.route('**/api/xuong/video*', (route) =>
    route.fulfill({ status: 200, contentType: 'video/mp4', body: sampleMp4 })
  );
  await page.route('**/api/lich-dang', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: JSON.stringify(lichPayload) })
  );
}

test('1 — Chọn phong cách mặc định, nhớ lựa chọn, Xem mẫu đóng bằng Esc, sản phẩm và trạng thái trống', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  await mockDefaultApis(page);

  await page.goto('/xuong.html');

  // Đầu trang đúng nguyên văn
  await expect(page.locator('h1')).toHaveText('Xưởng quay thật');
  await expect(page.locator('.xuong-subtitle')).toHaveText(
    'Thả video quay thật vào đây. Máy cắt chỗ lặng, thêm chữ, chỉnh màu và tiếng, ra bản sẵn sàng đăng.'
  );

  // Chọn sẵn phong cách mặc định "thuong-mai"
  const radioThuongMai = page.locator('input[name="xuong-phong-cach"][value="thuong-mai"]');
  const radioDienAnh = page.locator('input[name="xuong-phong-cach"][value="dien-anh"]');
  await expect(radioThuongMai).toBeChecked();
  await expect(page.getByTestId('xuong-xem-mau-thuong-mai')).toBeVisible();
  await expect(page.getByTestId('xuong-xem-mau-toi-gian')).toHaveCount(0);

  // Mở hộp Xem mẫu và đóng bằng Esc -> dừng video, gỡ src, trả tiêu điểm về nút mở
  const sampleBtn = page.getByTestId('xuong-xem-mau-thuong-mai');
  await sampleBtn.click();
  const videoDlg = page.getByTestId('xuong-video-dialog');
  await expect(videoDlg).toBeVisible();
  await expect(videoDlg.locator('video')).toHaveAttribute('src', '/api/xuong/mau?phong_cach=thuong-mai');
  await page.keyboard.press('Escape');
  await expect(videoDlg).not.toBeVisible();
  await expect(videoDlg.locator('video')).not.toHaveAttribute('src', /.+/);
  await expect(sampleBtn).toBeFocused();

  // Đổi sang Điện ảnh -> nhớ sau khi tải lại trang
  await radioDienAnh.check();
  await expect(radioDienAnh).toBeChecked();
  await page.reload();
  await expect(page.locator('input[name="xuong-phong-cach"][value="dien-anh"]')).toBeChecked();

  // Bước 2 — Sản phẩm + ghi chú nguyên văn
  await expect(page.getByTestId('xuong-step-product')).toBeVisible();
  await expect(page.getByTestId('xuong-product-select')).toHaveValue('');
  await expect(page.getByTestId('xuong-product-note')).toHaveText(
    'Dùng cho chữ đăng bài. Máy chưa tự chèn cảnh sản phẩm khi dựng tự động.'
  );

  // Trạng thái trống + Lịch đăng mặc định đóng
  await expect(page.getByTestId('xuong-empty-state')).toHaveText(
    'Chưa có video nào. Thả video đầu tiên vào khung bên trên.'
  );
  await expect(page.getByTestId('lich-dang-card')).not.toHaveAttribute('open', '');

  guards.assertNoErrors();
});

test('2 — Gửi hai tệp lần lượt chốt phong cách lúc thả, sai đuôi không gửi, cảnh báo ở lại tới khi bấm ×', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  await mockDefaultApis(page);

  const requests: Array<{ ten: string; phong_cach: string; san_pham: string; contentType: string | undefined }> = [];
  let inFlight = 0;
  let maxConcurrent = 0;
  let releaseFirst: (() => void) | null = null;

  await page.route('**/api/xuong/tai-len*', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const ten = url.searchParams.get('ten') || '';
    const phongCach = url.searchParams.get('phong_cach') || '';
    const sanPham = url.searchParams.get('san_pham') || '';
    requests.push({ ten, phong_cach: phongCach, san_pham: sanPham, contentType: req.headers()['content-type'] });

    inFlight += 1;
    maxConcurrent = Math.max(maxConcurrent, inFlight);

    if (requests.length === 1) {
      await new Promise<void>((resolve) => {
        releaseFirst = resolve;
      });
    }

    inFlight -= 1;
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        ok: true,
        id: `job-${requests.length}`,
        slug: `clip-${requests.length}`,
        ten,
        canh_bao:
          requests.length === 1
            ? ['Video dài 12 phút, dựng sẽ rất lâu. Nên cắt thành clip ngắn bằng cat-video-dai.bat trước.']
            : []
      })
    });
  });

  await page.goto('/xuong.html');

  // Chọn Điện ảnh + Ví nữ đen trước khi thả
  await page.locator('input[name="xuong-phong-cach"][value="dien-anh"]').check();
  await page.getByTestId('xuong-product-select').selectOption('vi-nu-den');

  // Thả đồng thời: 1 tệp sai đuôi + 2 tệp video hợp lệ
  await page.getByTestId('xuong-file-input').setInputFiles([
    { name: 'anh.png', mimeType: 'image/png', buffer: TINY_PNG },
    { name: 'clip-mot.mp4', mimeType: 'video/mp4', buffer: Buffer.from('fake-mp4-1') },
    { name: 'clip-hai.mov', mimeType: 'video/quicktime', buffer: Buffer.from('fake-mov-2') }
  ]);

  // Tệp sai đuôi báo ngay, không gửi
  await expect(page.getByTestId('xuong-upload-list')).toContainText('“anh.png” không phải video MP4, MOV hay M4V.');

  // Trong lúc tệp 1 đang gửi, đổi phong cách sang Tối giản và bỏ chọn sản phẩm
  await expect.poll(() => requests.length).toBe(1);
  await page.locator('input[name="xuong-phong-cach"][value="toi-gian"]').check();
  await page.getByTestId('xuong-product-select').selectOption('');

  // Tệp 2 vẫn đang chờ gửi
  await expect(page.getByTestId('xuong-upload-list')).toContainText('Đang chờ gửi');

  // Cho tệp 1 xong -> tệp 2 bắt đầu với đúng phong cách đã chốt lúc thả
  releaseFirst!();
  await expect.poll(() => requests.length).toBe(2);

  expect(maxConcurrent).toBe(1);
  expect(requests).toEqual([
    { ten: 'clip-mot.mp4', phong_cach: 'dien-anh', san_pham: 'vi-nu-den', contentType: 'application/octet-stream' },
    { ten: 'clip-hai.mov', phong_cach: 'dien-anh', san_pham: 'vi-nu-den', contentType: 'application/octet-stream' }
  ]);

  // Cảnh báo hiện vàng và ở lại ngay cả khi dòng "Đã nhận" biến mất sau 4 giây, cho tới khi bấm ×
  const warningsBox = page.getByTestId('xuong-upload-warnings');
  await expect(warningsBox).toBeVisible();
  await expect(warningsBox).toContainText(
    'Video dài 12 phút, dựng sẽ rất lâu. Nên cắt thành clip ngắn bằng cat-video-dai.bat trước.'
  );
  await warningsBox.getByRole('button', { name: 'Đóng cảnh báo' }).click();
  await expect(warningsBox).toBeHidden();

  guards.assertNoErrors();
});

test('3 — Tệp hỏng đi qua máy chủ thật nhận câu từ chối thật; Hủy và Gửi lại hoạt động đúng', async ({ page }) => {
  const guards = attachConsoleGuards(page);

  // Tạo DNA tối thiểu trong bản sao sandbox để tuyến /api/xuong/tai-len thật chạy tới bước ffprobe
  const styleDir = path.join(dnaRoot, 'thuong-mai');
  fs.mkdirSync(styleDir, { recursive: true });
  fs.writeFileSync(path.join(styleDir, 'current.txt'), 'v1\n', 'utf8');

  try {
    await page.route('**/api/xuong/lua-chon', (route) =>
      route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: JSON.stringify(MOCK_CHOICES) })
    );
    await page.route('**/api/xuong/viec', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json; charset=utf-8',
        body: JSON.stringify({ may_dang_chay: false, do_xuong_chay: false, cho_chay: false, loi: null, viec: [] })
      })
    );
    await page.route('**/api/lich-dang', (route) =>
      route.fulfill({
        status: 200,
        contentType: 'application/json; charset=utf-8',
        body: JSON.stringify(makeLichDangPayload([]))
      })
    );

    await page.goto('/xuong.html');
    await expect(page.locator('input[name="xuong-phong-cach"][value="thuong-mai"]')).toBeChecked();

    // 1) Gửi tệp .mp4 hỏng thẳng qua máy chủ thử thật (không mock /api/xuong/tai-len)
    await page.getByTestId('xuong-file-input').setInputFiles({
      name: 'video-hong.mp4',
      mimeType: 'video/mp4',
      buffer: Buffer.from('khong-phai-du-lieu-video-hop-le')
    });

    const firstRow = page.getByTestId('xuong-upload-row-1');
    await expect(firstRow).toContainText('Không nhận được: Tệp này không phải video đọc được.', { timeout: 15000 });
    const retryBtn = firstRow.getByRole('button', { name: 'Gửi lại' });
    await expect(retryBtn).toBeVisible();

    // 2) Chặn mock lần gửi lại + kiểm tra Hủy không chặn tệp kế tiếp
    let attempt = 0;
    const sentNames: string[] = [];
    await page.evaluate(() => {
      const send = XMLHttpRequest.prototype.send;
      XMLHttpRequest.prototype.send = function (body) {
        (window as any).__xhrDangGui = this;
        return send.call(this, body);
      };
    });
    let holdSecond: (() => void) | null = null;
    await page.route('**/api/xuong/tai-len*', async (route) => {
      const url = new URL(route.request().url());
      const ten = url.searchParams.get('ten') || '';
      attempt += 1;
      sentNames.push(ten);
      if (ten === 'huy-giua-chung.mp4') {
        await new Promise<void>((resolve) => {
          holdSecond = resolve;
          setTimeout(resolve, 4000);
        });
        try {
          await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true, id: 'x', slug: 'x', ten, canh_bao: [] }) });
        } catch {
          // request đã bị hủy từ phía trang
        }
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json; charset=utf-8',
        body: JSON.stringify({ ok: true, id: `ok-${attempt}`, slug: `ok-${attempt}`, ten, canh_bao: [] })
      });
    });

    // Bấm Gửi lại cho tệp lỗi -> thành công "Đã nhận"
    await retryBtn.click();
    await expect(firstRow).toContainText('Đã nhận');

    // Thả 3 tệp: tệp đầu đã gửi đủ, đang kiểm tra thì không còn nút Hủy; hủy tệp đang chờ -> tệp sau cùng vẫn gửi xong
    await page.getByTestId('xuong-file-input').setInputFiles([
      { name: 'huy-giua-chung.mp4', mimeType: 'video/mp4', buffer: Buffer.from('a') },
      { name: 'huy-luc-cho.mp4', mimeType: 'video/mp4', buffer: Buffer.from('c') },
      { name: 'tep-sau-huy.mp4', mimeType: 'video/mp4', buffer: Buffer.from('b') }
    ]);

    const checkingRow = page.locator('.xuong-upload-row', { hasText: 'huy-giua-chung.mp4' });
    await expect(checkingRow).toContainText('Đang chép vào xưởng');
    await expect(checkingRow.getByRole('button', { name: 'Hủy' })).toBeVisible();
    // Playwright chặn yêu cầu nên trình duyệt không phát sự kiện "đã gửi hết": phát thay
    await page.evaluate(() => (window as any).__xhrDangGui.upload.dispatchEvent(new ProgressEvent('load')));
    await expect(checkingRow).toContainText('Đang kiểm tra video…');
    await expect(checkingRow.getByRole('button', { name: 'Hủy' })).toBeHidden();
    const cancelRow = page.locator('.xuong-upload-row', { hasText: 'huy-luc-cho.mp4' });
    await expect(cancelRow).toContainText('Đang chờ gửi');
    await cancelRow.getByRole('button', { name: 'Hủy' }).click();
    await expect(cancelRow).toHaveCount(0);
    if (holdSecond) holdSecond();

    const nextRow = page.locator('.xuong-upload-row', { hasText: 'tep-sau-huy.mp4' });
    await expect(nextRow).toContainText('Đã nhận');
    expect(sentNames).not.toContain('huy-luc-cho.mp4');

    guards.assertNoErrors({ allowPatterns: [/status of 400/i] });
  } finally {
    fs.rmSync(styleDir, { recursive: true, force: true });
  }
});

test('4 — Đủ bốn nhóm, đúng nút từng tình huống bảng B4, Xem thêm ở Xong, hộp Dừng có hỏi lại', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  const started3MinAgo = new Date(Date.now() - 192_000).toISOString();

  const jobs: MockJob[] = [
    makeJob({
      id: 'j-dang',
      slug: 'clip-dang',
      ten: 'Clip đang dựng',
      san_pham: 'vi-nu-den',
      tinh_trang: 'dang-dung',
      nhom: 'dang-lam',
      chu_tinh_trang: 'Đang dựng và kiểm tra',
      bat_dau: started3MinAgo,
      giay: 0,
      co_video: true, // dù có tệp video, đang làm KHÔNG được hiện Xem video / Mở thư mục
      co_goi: false,
      dung_duoc: true,
      chay_lai_duoc: false
    }),
    makeJob({
      id: 'j-cho',
      slug: 'clip-cho',
      ten: 'Clip chờ chạy lại',
      tinh_trang: 'cho',
      nhom: 'dang-lam',
      chu_tinh_trang: 'Đang chờ',
      bat_dau: started3MinAgo, // còn giờ của lượt trước, không được đếm tiếp khi đang chờ
      co_video: false,
      co_goi: false
    }),
    makeJob({
      id: 'j-can-xem',
      slug: 'clip-can-xem',
      ten: 'Clip cần xem',
      tinh_trang: 'can-xem',
      nhom: 'can-xem',
      chu_tinh_trang: 'Cần xem',
      canh_bao: ['Máy tự dựng, chưa sửa chữ nghe sai.'],
      thong_diep: 'Cần xem lại giá bán trong phụ đề.',
      co_video: true,
      co_goi: true,
      dung_duoc: false,
      chay_lai_duoc: true
    }),
    ...Array.from({ length: 6 }, (_, i) =>
      makeJob({
        id: `j-xong-${i + 1}`,
        slug: `clip-xong-${i + 1}`,
        ten: `Clip xong ${i + 1}`,
        san_pham: i === 0 ? 'vi-nu-den' : null,
        giay: 360,
        co_video: true,
        co_goi: true
      })
    ),
    makeJob({
      id: 'j-ngat',
      slug: 'clip-ngat',
      ten: 'Clip bị ngắt',
      tinh_trang: 'bi-ngat',
      nhom: 'loi',
      chu_tinh_trang: 'Bị ngắt giữa chừng',
      co_video: false,
      co_goi: false,
      dung_duoc: false,
      chay_lai_duoc: true
    }),
    makeJob({
      id: 'j-loi',
      slug: 'clip-loi',
      ten: 'Clip bị lỗi',
      tinh_trang: 'loi',
      nhom: 'loi',
      chu_tinh_trang: 'Bị lỗi',
      thong_diep: 'Video chưa đạt kiểm tra bắt buộc: thiếu phụ đề.',
      co_video: true,
      co_goi: false,
      dung_duoc: false,
      chay_lai_duoc: true
    })
  ];

  const stopCalls: string[] = [];
  const retryCalls: string[] = [];
  const openCalls: string[] = [];

  await mockDefaultApis(page, {
    jobsPayload: { may_dang_chay: true, do_xuong_chay: true, cho_chay: false, loi: null, viec: jobs }
  });

  await page.route('**/api/xuong/dung', async (route) => {
    const body = route.request().postDataJSON();
    stopCalls.push(body.id);
    await new Promise((r) => setTimeout(r, 150));
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true }) });
  });
  await page.route('**/api/xuong/lai', async (route) => {
    const body = route.request().postDataJSON();
    retryCalls.push(body.id);
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true }) });
  });
  await page.route('**/api/xuong/mo', async (route) => {
    const body = route.request().postDataJSON();
    openCalls.push(body.slug);
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true }) });
  });

  await page.goto('/xuong.html');

  // Đủ bốn nhóm hiển thị theo đúng thứ tự
  await expect(page.getByTestId('xuong-group-dang-lam')).toBeVisible();
  await expect(page.getByTestId('xuong-group-can-xem')).toBeVisible();
  await expect(page.getByTestId('xuong-group-xong')).toBeVisible();
  await expect(page.getByTestId('xuong-group-loi')).toBeVisible();
  await expect(page.getByTestId('xuong-running-note')).toHaveText(
    'Cứ đóng trang này, máy vẫn dựng tiếp. Đừng tắt máy tính.'
  );

  // Kiểm tra từng dòng bảng nút B4:
  // (a) Đang làm: chỉ có Dừng; hiện tên SP "Ví nữ đen" (không hiện mã "vi-nu-den"); hiện "Đã chạy 3 phút ..." (không hiện %)
  const cardDang = page.getByTestId('xuong-viec-j-dang');
  await expect(cardDang).toContainText('Ví nữ đen');
  await expect(cardDang).not.toContainText('vi-nu-den');
  await expect(cardDang).toContainText(/Đã chạy 3 phút \d+ giây/);
  await expect(cardDang).not.toContainText('%');
  await expect(cardDang.getByRole('button', { name: 'Dừng' })).toBeVisible();
  await expect(cardDang.getByRole('button', { name: 'Xem video' })).toBeHidden();
  await expect(cardDang.getByRole('button', { name: 'Mở thư mục' })).toBeHidden();
  await expect(cardDang.getByRole('button', { name: 'Duyệt và đặt lịch' })).toBeHidden();

  await expect(page.getByTestId('xuong-viec-j-cho')).toContainText('Đang chờ');
  await expect(page.getByTestId('xuong-viec-j-cho')).not.toContainText('Đã chạy');

  // (b) Cần xem (co_video + co_goi + chay_lai_duoc): đủ 4 nút
  const cardCanXem = page.getByTestId('xuong-viec-j-can-xem');
  await expect(cardCanXem.getByRole('button', { name: 'Duyệt và đặt lịch' })).toBeVisible();
  await expect(cardCanXem.getByRole('button', { name: 'Xem video' })).toBeVisible();
  await expect(cardCanXem.getByRole('button', { name: 'Mở thư mục' })).toBeVisible();
  await expect(cardCanXem.getByRole('button', { name: 'Thử lại' })).toBeVisible();
  await expect(cardCanXem.getByRole('button', { name: 'Chạy lại' })).toBeHidden();
  await expect(cardCanXem.getByRole('button', { name: 'Dừng' })).toBeHidden();

  // (c) Xong: chỉ hiện 5 mục đầu + nút "Xem thêm 1 video"; thời gian "Dựng mất 6 phút"; ảnh bìa hiện khi co_goi
  const groupXong = page.getByTestId('xuong-group-xong');
  await expect(groupXong.locator('.xuong-job')).toHaveCount(5);
  await expect(page.getByTestId('xuong-viec-j-xong-1')).toContainText('Dựng mất 6 phút');
  await expect(page.getByTestId('xuong-viec-j-xong-1').locator('img')).toBeVisible();
  await expect(cardDang.locator('img')).toBeHidden();
  await expect(page.getByTestId('xuong-more-xong-btn')).toHaveText('Xem thêm 1 video');
  await page.getByTestId('xuong-more-xong-btn').click();
  await expect(groupXong.locator('.xuong-job')).toHaveCount(6);
  await expect(page.getByTestId('xuong-more-xong-btn')).toBeHidden();

  // Mở thư mục trên Clip xong 1
  await page.getByTestId('xuong-viec-j-xong-1').getByRole('button', { name: 'Mở thư mục' }).click();
  await expect.poll(() => openCalls).toEqual(['clip-xong-1']);

  // (d) Bị ngắt: chỉ có "Chạy lại" (co_video = false)
  const cardNgat = page.getByTestId('xuong-viec-j-ngat');
  await expect(cardNgat.getByRole('button', { name: 'Chạy lại' })).toBeVisible();
  await expect(cardNgat.getByRole('button', { name: 'Thử lại' })).toBeHidden();
  await expect(cardNgat.getByRole('button', { name: 'Xem video' })).toBeHidden();
  await cardNgat.getByRole('button', { name: 'Chạy lại' }).click();
  await expect.poll(() => retryCalls).toEqual(['j-ngat']);

  // (e) Bị lỗi (co_video = true, co_goi = false): có Xem video, Mở thư mục, Thử lại; không có Duyệt / Chạy lại
  const cardLoi = page.getByTestId('xuong-viec-j-loi');
  await expect(cardLoi.getByRole('button', { name: 'Xem video' })).toBeVisible();
  await expect(cardLoi.getByRole('button', { name: 'Mở thư mục' })).toBeVisible();
  await expect(cardLoi.getByRole('button', { name: 'Thử lại' })).toBeVisible();
  await expect(cardLoi.getByRole('button', { name: 'Duyệt và đặt lịch' })).toBeHidden();
  await expect(cardLoi.getByRole('button', { name: 'Chạy lại' })).toBeHidden();

  // (f) Hộp Dừng có hỏi lại đúng câu, hủy không gọi API, xác nhận gọi /dung
  const stopBtn = cardDang.getByRole('button', { name: 'Dừng' });
  await stopBtn.click();
  const stopDlg = page.getByTestId('xuong-stop-dialog');
  await expect(stopDlg).toBeVisible();
  await expect(page.getByTestId('xuong-stop-message')).toHaveText(
    'Dừng dựng “Clip đang dựng”? Video gốc vẫn còn nguyên. Khi nào muốn dựng, bấm Chạy lại, máy làm lại từ đầu.'
  );
  await stopDlg.getByRole('button', { name: 'Không dừng' }).click();
  await expect(stopDlg).not.toBeVisible();
  expect(stopCalls).toEqual([]);
  await expect(stopBtn).toBeFocused();

  await stopBtn.click();
  await page.getByTestId('xuong-stop-confirm').click();
  await expect.poll(() => stopCalls).toEqual(['j-dang']);

  guards.assertNoErrors();
});

test('5 — Cập nhật tại chỗ giữ tiêu điểm bàn phím, thông báo việc vừa xong + nhãn Mới, mất kết nối rồi nối lại, Chạy ngay', async ({ page }) => {
  const guards = attachConsoleGuards(page);

  let mode: 'running' | 'offline' | 'idle' | 'done' = 'running';
  let pollCount = 0;
  let runNowCalled = 0;

  await page.route('**/api/xuong/lua-chon', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: JSON.stringify(MOCK_CHOICES) })
  );
  await page.route('**/api/xuong/anh*', (route) =>
    route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG })
  );
  await page.route('**/api/xuong/mau*', (route) =>
    route.fulfill({ status: 200, contentType: 'video/mp4', body: sampleMp4 })
  );
  await page.route('**/api/xuong/video*', (route) =>
    route.fulfill({ status: 200, contentType: 'video/mp4', body: sampleMp4 })
  );
  await page.route('**/api/lich-dang', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(makeLichDangPayload([{ slug: 'clip-1', ten: 'Clip một' }]))
    })
  );
  await page.route('**/api/xuong/chay', async (route) => {
    runNowCalled += 1;
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true }) });
  });

  await page.route('**/api/xuong/viec', async (route) => {
    pollCount += 1;
    if (mode === 'offline') {
      await route.abort('failed');
      return;
    }
    if (mode === 'running') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json; charset=utf-8',
        body: JSON.stringify({
          may_dang_chay: true,
          do_xuong_chay: true,
          cho_chay: false,
          loi: null,
          viec: [
            makeJob({
              id: 'j-1',
              slug: 'clip-1',
              ten: 'Clip một',
              tinh_trang: 'dang-dung',
              nhom: 'dang-lam',
              chu_tinh_trang: 'Đang dựng và kiểm tra',
              bat_dau: new Date(Date.now() - 40_000).toISOString(),
              co_video: false,
              co_goi: false,
              dung_duoc: true
            }),
            makeJob({
              id: 'j-2',
              slug: 'clip-2',
              ten: 'Clip giữ tiêu điểm',
              co_video: true,
              co_goi: true
            })
          ]
        })
      });
      return;
    }
    if (mode === 'idle') {
      await route.fulfill({
        status: 200,
        contentType: 'application/json; charset=utf-8',
        body: JSON.stringify({
          may_dang_chay: false,
          do_xuong_chay: false,
          cho_chay: true,
          loi: null,
          viec: [
            makeJob({
              id: 'j-1',
              slug: 'clip-1',
              ten: 'Clip một',
              tinh_trang: 'cho',
              nhom: 'dang-lam',
              chu_tinh_trang: 'Đang chờ',
              co_video: false,
              co_goi: false,
              dung_duoc: false
            }),
            makeJob({
              id: 'j-2',
              slug: 'clip-2',
              ten: 'Clip giữ tiêu điểm',
              co_video: true,
              co_goi: true
            })
          ]
        })
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        may_dang_chay: false,
        do_xuong_chay: false,
        cho_chay: false,
        loi: null,
        viec: [
          makeJob({
            id: 'j-1',
            slug: 'clip-1',
            ten: 'Clip một',
            tinh_trang: 'xong',
            nhom: 'xong',
            chu_tinh_trang: 'Đã xong',
            giay: 240,
            co_video: true,
            co_goi: true
          }),
          makeJob({
            id: 'j-2',
            slug: 'clip-2',
            ten: 'Clip giữ tiêu điểm',
            co_video: true,
            co_goi: true
          })
        ]
      })
    });
  });

  await page.goto('/xuong.html');
  const card2 = page.getByTestId('xuong-viec-j-2');
  const approveBtn2 = card2.getByRole('button', { name: 'Duyệt và đặt lịch' });
  await expect(approveBtn2).toBeVisible();

  // Đánh dấu nút DOM + đặt tiêu điểm bàn phím, chờ lượt hỏi tiếp theo (3 giây) -> vẫn đúng nút cũ và giữ tiêu điểm
  await approveBtn2.focus();
  await approveBtn2.evaluate((el) => {
    (el as HTMLElement & { __marker?: string }).__marker = 'kept';
  });
  const pollsBefore = pollCount;
  await expect.poll(() => pollCount, { timeout: 6000 }).toBeGreaterThan(pollsBefore);
  await expect(approveBtn2).toBeFocused();
  const kept = await approveBtn2.evaluate((el) => (el as HTMLElement & { __marker?: string }).__marker);
  expect(kept).toBe('kept');

  // Mất kết nối -> hiện dải cảnh báo, giữ nguyên danh sách đang có
  mode = 'offline';
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await expect(page.getByTestId('xuong-offline-banner')).toHaveText('Mất kết nối với xưởng, đang thử lại…');
  await expect(card2).toBeVisible();

  // Nối lại + trạng thái chờ mà máy chưa chạy: phải chờ quá 20 giây mới hiện "Chạy ngay" (máy cần ~10 giây để khởi động)
  mode = 'idle';
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await expect(page.getByTestId('xuong-offline-banner')).toBeHidden();
  await expect(page.getByTestId('xuong-idle-banner')).toBeHidden(); // vừa bắt đầu chờ

  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await expect(page.getByTestId('xuong-idle-banner')).toBeHidden(); // hỏi nhiều lần nhưng chưa đủ lâu

  await page.evaluate(() => {
    const realNow = Date.now;
    Date.now = () => realNow() + 21_000;
  });
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await expect(page.getByTestId('xuong-idle-banner')).toBeVisible(); // đã quá 20 giây
  await expect(page.getByTestId('xuong-idle-banner')).toContainText(
    'Có video đang chờ nhưng máy dựng chưa chạy.'
  );

  await page.getByTestId('xuong-run-now-btn').click();
  await expect.poll(() => runNowCalled).toBe(1);

  // Việc chuyển sang xong lúc đang mở trang -> aria-live + nhãn "Mới" cho tới khi bấm thẻ
  mode = 'done';
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await expect(page.getByTestId('xuong-live-region')).toHaveText('“Clip một” đã dựng xong.');
  const card1 = page.getByTestId('xuong-viec-j-1');
  await expect(card1.locator('.xuong-badge-moi')).toBeVisible();
  await card1.click();
  await expect(card1.locator('.xuong-badge-moi')).toBeHidden();

  guards.assertNoErrors({ allowPatterns: [/ERR_FAILED|Failed to fetch/i] });
});

test('6 — Nút Duyệt mở đúng clip trong Lịch đăng; liên kết hai chiều giữa hai trang; bàn phím tới nút Duyệt', async ({ page }) => {
  const guards = attachConsoleGuards(page);

  let jobsStage: 'initial' | 'after-finish' = 'initial';
  let lichLoads = 0;

  await page.route('**/api/xuong/lua-chon', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: JSON.stringify(MOCK_CHOICES) })
  );
  await page.route('**/api/xuong/anh*', (route) =>
    route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG })
  );
  await page.route('**/api/xuong/mau*', (route) =>
    route.fulfill({ status: 200, contentType: 'video/mp4', body: sampleMp4 })
  );
  await page.route('**/api/xuong/video*', (route) =>
    route.fulfill({ status: 200, contentType: 'video/mp4', body: sampleMp4 })
  );
  await page.route('**/api/xuong/viec', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        may_dang_chay: jobsStage === 'initial',
        do_xuong_chay: jobsStage === 'initial',
        cho_chay: false,
        loi: null,
        viec: [
          makeJob({
            id: 'j-ready',
            slug: 'vi-da-xong',
            ten: 'Ví da đã xong',
            co_video: true,
            co_goi: true
          }),
          jobsStage === 'initial'
            ? makeJob({
                id: 'j-next',
                slug: 'vi-da-moi',
                ten: 'Ví da sắp xong',
                tinh_trang: 'dang-dung',
                nhom: 'dang-lam',
                chu_tinh_trang: 'Đang dựng và kiểm tra',
                co_video: false,
                co_goi: false
              })
            : makeJob({
                id: 'j-next',
                slug: 'vi-da-moi',
                ten: 'Ví da sắp xong',
                co_video: true,
                co_goi: true
              })
        ]
      })
    })
  );
  await page.route('**/api/lich-dang', (route) => {
    lichLoads += 1;
    const clips =
      jobsStage === 'initial'
        ? [{ slug: 'vi-da-xong', ten: 'Ví da đã xong' }]
        : [
            { slug: 'vi-da-xong', ten: 'Ví da đã xong' },
            { slug: 'vi-da-moi', ten: 'Ví da sắp xong' }
          ];
    return route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(makeLichDangPayload(clips))
    });
  });

  await page.goto('/xuong.html');

  // B9.2: Đi bằng bàn phím từ chọn phong cách tới nút "Duyệt và đặt lịch"
  const firstStyleRadio = page.locator('input[name="xuong-phong-cach"]').first();
  await firstStyleRadio.focus();
  let reachedApprove = false;
  for (let i = 0; i < 40; i += 1) {
    await page.keyboard.press('Tab');
    const activeText = await page.evaluate(() => (document.activeElement as HTMLElement | null)?.textContent?.trim() || '');
    if (activeText === 'Duyệt và đặt lịch') {
      reachedApprove = true;
      break;
    }
  }
  expect(reachedApprove).toBe(true);

  // Bấm Enter trên nút "Duyệt và đặt lịch" -> mở Lịch đăng, tải lại và làm nổi đúng clip
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('lich-dang-card')).toHaveAttribute('open', '');
  const clipCard = page.getByTestId('lich-dang-clip-vi-da-xong');
  await expect(clipCard).toBeVisible();
  await expect(clipCard).toHaveClass(/lich-dang-clip--highlight/);

  // B5: Khi một việc khác chuyển sang xong lúc Lịch đăng đang mở -> tự có clip mới
  const loadsBeforeFinish = lichLoads;
  jobsStage = 'after-finish';
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await expect.poll(() => lichLoads).toBeGreaterThan(loadsBeforeFinish);
  await expect(page.getByTestId('lich-dang-clip-vi-da-moi')).toBeVisible();

  // Liên kết hai chiều: xuong.html -> index.html -> xuong.html
  await page.getByTestId('link-video-ai').click();
  await expect(page).toHaveURL(/\/index\.html$/);
  const backLink = page.getByRole('link', { name: '🎬 Xưởng quay thật' });
  await expect(backLink).toBeVisible();
  await backLink.click();
  await expect(page).toHaveURL(/\/xuong\.html$/);

  guards.assertNoErrors();
});

test('7 — 390 px không tràn ngang, nút cao >= 44 px, tên dài/HTML không XSS', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  const xssName = '<img src=x onerror="window.__xuongXss=1"> Video giới thiệu ví da bò thủ công cực kỳ dài không có khoảng trắng_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.mp4';

  await mockDefaultApis(page, {
    jobsPayload: {
      may_dang_chay: false,
      do_xuong_chay: false,
      cho_chay: false,
      loi: null,
      viec: [
        makeJob({
          id: 'j-390',
          slug: 'clip-390',
          ten: xssName,
          san_pham: 'vi-nu-den',
          co_video: true,
          co_goi: true
        })
      ]
    }
  });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/xuong.html');

  const card = page.getByTestId('xuong-viec-j-390');
  await expect(card).toBeVisible();
  await expect(card).toContainText(xssName);
  const xssFlag = await page.evaluate(() => (window as unknown as { __xuongXss?: unknown }).__xuongXss);
  expect(xssFlag).toBeUndefined();

  // Không tràn ngang
  const dims = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth
  }));
  expect(dims.scrollWidth).toBeLessThanOrEqual(dims.clientWidth);

  // Nút trên điện thoại cao >= 44 px
  for (const label of ['Duyệt và đặt lịch', 'Xem video', 'Mở thư mục']) {
    const box = await card.getByRole('button', { name: label }).boundingBox();
    expect(box).not.toBeNull();
    expect(box!.height).toBeGreaterThanOrEqual(44);
  }

  guards.assertNoErrors();
});

test('8 — Ô tích "Cho tôi sửa chữ trước khi dựng" mặc định tắt, không nhớ qua tải lại, chốt tại lúc thả và chỉ gửi cho_sua=1 khi tích', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  await mockDefaultApis(page);

  const sentUrls: string[] = [];
  let releaseFirst: (() => void) | null = null;

  await page.route('**/api/xuong/tai-len*', async (route) => {
    const rawUrl = route.request().url();
    sentUrls.push(rawUrl);
    if (sentUrls.length === 1) {
      await new Promise<void>((resolve) => {
        releaseFirst = resolve;
      });
    }
    const u = new URL(rawUrl);
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        ok: true,
        id: `j-cs-${sentUrls.length}`,
        slug: `clip-cs-${sentUrls.length}`,
        ten: u.searchParams.get('ten') || 'clip.mp4',
        canh_bao: []
      })
    });
  });

  await page.goto('/xuong.html');

  const cb = page.getByTestId('xuong-cho-sua-checkbox');
  await expect(cb).toBeVisible();
  await expect(cb).not.toBeChecked();
  await expect(page.getByTestId('xuong-cho-sua-help')).toHaveText(
    'Máy nghe xong sẽ dừng lại chờ bạn. Không tích thì máy dựng luôn, bạn vẫn sửa được sau.'
  );

  // Tích rồi tải lại -> không nhớ sang lần mở trang sau
  await cb.check();
  await expect(cb).toBeChecked();
  await page.reload();
  await expect(cb).not.toBeChecked();

  // Tích -> thả 2 tệp -> bỏ tích giữa lúc tệp 1 đang gửi -> cả 2 vẫn chốt cho_sua=1
  await cb.check();
  await page.getByTestId('xuong-file-input').setInputFiles([
    { name: 'cho-sua-1.mp4', mimeType: 'video/mp4', buffer: Buffer.from('a') },
    { name: 'cho-sua-2.mp4', mimeType: 'video/mp4', buffer: Buffer.from('b') }
  ]);
  await expect.poll(() => sentUrls.length).toBe(1);
  await cb.uncheck();
  releaseFirst!();
  await expect.poll(() => sentUrls.length).toBe(2);

  // Thả thêm tệp 3 khi đang bỏ tích -> không có tham số cho_sua
  await page.getByTestId('xuong-file-input').setInputFiles({
    name: 'dung-luon-3.mp4',
    mimeType: 'video/mp4',
    buffer: Buffer.from('c')
  });
  await expect.poll(() => sentUrls.length).toBe(3);

  const u1 = new URL(sentUrls[0]);
  const u2 = new URL(sentUrls[1]);
  const u3 = new URL(sentUrls[2]);
  expect(u1.searchParams.get('cho_sua')).toBe('1');
  expect(u2.searchParams.get('cho_sua')).toBe('1');
  expect(u3.searchParams.has('cho_sua')).toBe(false);

  guards.assertNoErrors();
});
