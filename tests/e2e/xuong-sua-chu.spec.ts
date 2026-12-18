import { test, expect, type Page } from '@playwright/test';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const dataRoot = process.env.E2E_DATA_ROOT || path.resolve(process.cwd(), '.e2e-tmp', 'data');
const dungVideoRoot = path.join(dataRoot, 'dung-video');
const thanhPhamRoot = path.join(dungVideoRoot, 'thanh-pham');
const tuDongStore = path.join(thanhPhamRoot, '_tu-dong');

const TINY_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/XioAAAAASUVORK5CYII=',
  'base64'
);

let sampleVideo4s: Buffer;

function createSampleMp4Buffer(durationSec = 4): Buffer {
  const tmpFile = path.join(os.tmpdir(), `e2e-xsc-${process.pid}-${durationSec}s.mp4`);
  try {
    execFileSync(
      'ffmpeg',
      [
        '-hide_banner',
        '-loglevel',
        'error',
        '-y',
        '-f',
        'lavfi',
        '-i',
        `color=c=0x1e293b:s=180x320:d=${durationSec}`,
        '-f',
        'lavfi',
        '-i',
        `anullsrc=r=44100:cl=mono:d=${durationSec}`,
        '-c:v',
        'libx264',
        '-pix_fmt',
        'yuv420p',
        '-c:a',
        'aac',
        '-shortest',
        '-movflags',
        '+faststart',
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
  sampleVideo4s = createSampleMp4Buffer(4);
});

const MOCK_CHOICES = {
  phong_cach: [
    {
      ma: 'thuong-mai',
      ten: 'Thương mại',
      mo_ta: 'Nhịp nhanh, sáng rõ, phù hợp giới thiệu sản phẩm.',
      mac_dinh: true,
      co_mau: true
    }
  ],
  san_pham: [{ ma: 'vi-nu-den', ten: 'Ví nữ đen', so_canh: 11 }],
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
  sua_duoc?: boolean;
  dung_lai_duoc?: boolean;
  cho_dung?: number;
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
    giay: 180,
    tao_luc: '2026-12-17T10:00:00+07:00',
    canh_bao: [],
    thong_diep: '',
    co_video: true,
    co_goi: true,
    dung_duoc: false,
    chay_lai_duoc: false,
    sua_duoc: true,
    dung_lai_duoc: true,
    cho_dung: 0,
    ...overrides
  };
}

interface MockCum {
  ma: string;
  tu: number[];
  chu: string;
  goc: string;
  bat_dau: number;
  ket_thuc: number;
  bo: boolean;
  doi: boolean;
  nghi: number[];
  gan: string[];
}

function makeEditorPayload(overrides: Partial<{
  slug: string;
  phien_ban: string;
  da_dung: boolean;
  cho_dung: number;
  thoi_luong: number;
  cum: MockCum[];
}> = {}) {
  return {
    ok: true,
    slug: 'clip-sua',
    phien_ban: 'ver-1',
    da_dung: true,
    cho_dung: 0,
    thoi_luong: 4.0,
    cum: [
      {
        ma: '0-1-2',
        tu: [0, 1, 2],
        chu: 'hôm nay tôi',
        goc: 'hôm nay tôi',
        bat_dau: 0.0,
        ket_thuc: 1.0,
        bo: false,
        doi: false,
        nghi: [0],
        gan: []
      },
      {
        ma: '3-4-5',
        tu: [3, 4, 5],
        chu: 'giới thiệu chiếc ví',
        goc: 'giới thiệu chiếc ví',
        bat_dau: 1.0,
        ket_thuc: 2.0,
        bo: false,
        doi: false,
        nghi: [],
        gan: ['Cảnh sản phẩm “ví đen mở gập”']
      },
      {
        ma: '6-7-8',
        tu: [6, 7, 8],
        chu: 'bảo và rất cao',
        goc: 'bảo và rất cao',
        bat_dau: 2.0,
        ket_thuc: 3.0,
        bo: false,
        doi: true,
        nghi: [1],
        gan: []
      },
      {
        ma: '9-10-11',
        tu: [9, 10, 11],
        chu: 'giá 299k hôm nay',
        goc: 'giá 299k hôm nay',
        bat_dau: 3.0,
        ket_thuc: 3.9,
        bo: false,
        doi: false,
        nghi: [],
        gan: []
      }
    ],
    ...overrides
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

async function mockBaseApis(page: Page, jobs: MockJob[]) {
  await page.route('**/api/xuong/lua-chon', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: JSON.stringify(MOCK_CHOICES) })
  );
  await page.route('**/api/xuong/viec', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({ may_dang_chay: false, do_xuong_chay: false, cho_chay: false, loi: null, viec: jobs })
    })
  );
  await page.route('**/api/xuong/anh*', (route) =>
    route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG })
  );
  await page.route('**/api/xuong/nguon*', (route) => {
    const range = route.request().headers().range;
    if (range) {
      const m = /^bytes=(\d*)-(\d*)$/.exec(range);
      if (m) {
        const start = m[1] ? Number(m[1]) : 0;
        const end = m[2] ? Math.min(Number(m[2]), sampleVideo4s.length - 1) : sampleVideo4s.length - 1;
        const slice = sampleVideo4s.subarray(start, end + 1);
        return route.fulfill({
          status: 206,
          headers: {
            'Content-Type': 'video/mp4',
            'Content-Range': `bytes ${start}-${end}/${sampleVideo4s.length}`,
            'Accept-Ranges': 'bytes',
            'Content-Length': String(slice.length)
          },
          body: slice
        });
      }
    }
    return route.fulfill({
      status: 200,
      headers: {
        'Content-Type': 'video/mp4',
        'Accept-Ranges': 'bytes',
        'Content-Length': String(sampleVideo4s.length)
      },
      body: sampleVideo4s
    });
  });
  await page.route('**/api/lich-dang', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        ok: true,
        loi: null,
        gio_gan_nhat: { tiktok: '19:00', facebook: '20:00' },
        trang: { tiktok: '', facebook: '', facebook_lich: '' },
        lich: [],
        bai: []
      })
    })
  );
}

test('1 — Bảng nút B3 từng dòng, huy hiệu cho_dung, nút Dựng luôn/Dựng lại và thông báo chuyển sang cho-sua', async ({ page }) => {
  const guards = attachConsoleGuards(page);

  let stage: 'first' | 'second' = 'first';
  const rebuildCalls: string[] = [];

  await page.route('**/api/xuong/lua-chon', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json; charset=utf-8', body: JSON.stringify(MOCK_CHOICES) })
  );
  await page.route('**/api/xuong/anh*', (route) =>
    route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG })
  );
  await page.route('**/api/lich-dang', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({ ok: true, loi: null, gio_gan_nhat: {}, trang: {}, lich: [], bai: [] })
    })
  );
  await page.route('**/api/xuong/dung-lai', async (route) => {
    const body = route.request().postDataJSON();
    rebuildCalls.push(body.id);
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: true }) });
  });

  await page.route('**/api/xuong/viec', (route) => {
    const jobs: MockJob[] = [
      // (a) cho-sua: Sửa chữ đứng trước Dựng luôn (nút chính), ẩn Thử lại/Chạy lại
      makeJob({
        id: 'j-cho-sua',
        slug: 'clip-cho-sua',
        ten: 'Clip chờ sửa chữ',
        tinh_trang: 'cho-sua',
        nhom: 'can-xem',
        chu_tinh_trang: 'Chờ bạn sửa chữ',
        co_video: false,
        co_goi: false,
        chay_lai_duoc: true,
        sua_duoc: true,
        dung_lai_duoc: true,
        cho_dung: 0
      }),
      // (b) xong có cho_dung > 0: huy hiệu + Sửa chữ + Dựng lại (nút chính) + Duyệt thành nút thường
      makeJob({
        id: 'j-xong-cho-dung',
        slug: 'clip-xong-cho-dung',
        ten: 'Clip có chỗ sửa chưa dựng',
        tinh_trang: 'xong',
        nhom: 'xong',
        chu_tinh_trang: 'Đã xong',
        co_video: true,
        co_goi: true,
        chay_lai_duoc: true,
        sua_duoc: true,
        dung_lai_duoc: true,
        cho_dung: 3
      }),
      // (c) bi-ngat có dung_lai_duoc + cho_dung > 0 -> Dựng lại hiện, Chạy lại ẩn
      makeJob({
        id: 'j-ngat-cho-dung',
        slug: 'clip-ngat-cho-dung',
        ten: 'Clip ngắt có chỗ sửa',
        tinh_trang: 'bi-ngat',
        nhom: 'loi',
        chu_tinh_trang: 'Bị ngắt giữa chừng',
        co_video: false,
        co_goi: false,
        chay_lai_duoc: true,
        sua_duoc: true,
        dung_lai_duoc: true,
        cho_dung: 1
      }),
      // (d) đang dựng lại (nhóm dang-lam) dù cho_dung > 0 KHÔNG hiện huy hiệu và KHÔNG hiện Sửa chữ
      makeJob({
        id: 'j-dang-dung-lai',
        slug: 'clip-dang-dung-lai',
        ten: 'Clip đang dựng lại',
        tinh_trang: 'dang-dung',
        nhom: 'dang-lam',
        chu_tinh_trang: 'Đang dựng lại',
        co_video: true,
        co_goi: true,
        dung_duoc: true,
        sua_duoc: false,
        dung_lai_duoc: false,
        cho_dung: 2
      }),
      // (e) chuyển từ dang-chuan-bi sang cho-sua ở lượt hỏi 2
      stage === 'first'
        ? makeJob({
            id: 'j-chuyen-cho-sua',
            slug: 'clip-moi-cho-sua',
            ten: 'Ví da mới nghe xong',
            tinh_trang: 'dang-chuan-bi',
            nhom: 'dang-lam',
            chu_tinh_trang: 'Đang nghe lời nói',
            co_video: false,
            co_goi: false,
            sua_duoc: false,
            dung_lai_duoc: false
          })
        : makeJob({
            id: 'j-chuyen-cho-sua',
            slug: 'clip-moi-cho-sua',
            ten: 'Ví da mới nghe xong',
            tinh_trang: 'cho-sua',
            nhom: 'can-xem',
            chu_tinh_trang: 'Chờ bạn sửa chữ',
            co_video: false,
            co_goi: false,
            sua_duoc: true,
            dung_lai_duoc: true
          })
    ];
    return route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({ may_dang_chay: true, do_xuong_chay: true, cho_chay: false, loi: null, viec: jobs })
    });
  });

  await page.goto('/xuong.html');

  // (a) cho-sua: Sửa chữ trước Dựng luôn (nút chính)
  const cardChoSua = page.getByTestId('xuong-viec-j-cho-sua');
  await expect(cardChoSua).toContainText('Chờ bạn sửa chữ');
  const visibleLabelsChoSua = await cardChoSua.locator('.xuong-job-actions button:not([hidden])').allTextContents();
  expect(visibleLabelsChoSua).toEqual(['Sửa chữ', 'Dựng luôn']);
  await expect(cardChoSua.getByRole('button', { name: 'Dựng luôn' })).toHaveClass(/lich-dang-btn--primary/);
  await cardChoSua.getByRole('button', { name: 'Dựng luôn' }).click();
  await expect.poll(() => rebuildCalls).toEqual(['j-cho-sua']);

  // (b) xong có cho_dung=3
  const cardXongChoDung = page.getByTestId('xuong-viec-j-xong-cho-dung');
  await expect(cardXongChoDung.getByTestId('xuong-badge-cho-dung')).toHaveText(
    'Có 3 chỗ sửa chưa dựng. Video đang xem là bản cũ.'
  );
  await expect(cardXongChoDung.getByRole('button', { name: 'Dựng lại' })).toHaveClass(/lich-dang-btn--primary/);
  await expect(cardXongChoDung.getByRole('button', { name: 'Duyệt và đặt lịch' })).not.toHaveClass(/lich-dang-btn--primary/);
  await expect(cardXongChoDung.getByRole('button', { name: 'Thử lại' })).toBeHidden();
  await expect(cardXongChoDung.getByRole('button', { name: 'Sửa chữ' })).toBeVisible();
  await cardXongChoDung.getByRole('button', { name: 'Dựng lại' }).click();
  await expect.poll(() => rebuildCalls).toEqual(['j-cho-sua', 'j-xong-cho-dung']);

  // (c) bi-ngat có Dựng lại -> ẩn Chạy lại
  const cardNgat = page.getByTestId('xuong-viec-j-ngat-cho-dung');
  await expect(cardNgat.getByRole('button', { name: 'Dựng lại' })).toBeVisible();
  await expect(cardNgat.getByRole('button', { name: 'Chạy lại' })).toBeHidden();

  // (d) dang-lam ẩn huy hiệu cho_dung
  const cardDang = page.getByTestId('xuong-viec-j-dang-dung-lai');
  await expect(cardDang.getByTestId('xuong-badge-cho-dung')).toBeHidden();
  await expect(cardDang.getByRole('button', { name: 'Sửa chữ' })).toBeHidden();

  // (e) chuyển sang cho-sua -> nhãn Mới + đọc đúng câu
  stage = 'second';
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await expect(page.getByTestId('xuong-live-region')).toHaveText('“Ví da mới nghe xong” đang chờ bạn sửa chữ.');
  const cardMoi = page.getByTestId('xuong-viec-j-chuyen-cho-sua');
  await expect(cardMoi.locator('.xuong-badge-moi')).toBeVisible();

  guards.assertNoErrors();
});

test('2 — Mở có trạng thái chờ, sửa 1 chữ chỉ gửi đúng đoạn đó, sửa rồi trả lại không có gì để lưu, bỏ/lấy lại, ô trống bị chặn', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  const job = makeJob({ id: 'j-edit', slug: 'clip-sua', ten: 'Video giới thiệu ví' });
  await mockBaseApis(page, [job]);

  let releaseGet: (() => void) | null = null;
  await page.route('**/api/xuong/sua-chu?id=j-edit', async (route) => {
    await new Promise<void>((resolve) => {
      releaseGet = resolve;
    });
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(makeEditorPayload())
    });
  });

  const savedBodies: any[] = [];
  await page.route('**/api/xuong/sua-chu', async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    const body = route.request().postDataJSON();
    savedBodies.push(body);
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({ ...makeEditorPayload({ cho_dung: 1 }), da_go: [] })
    });
  });

  await page.goto('/xuong.html');

  // Bấm Sửa chữ -> hiện hộp ngay với "Đang mở phần chữ…"
  const editBtn = page.getByTestId('xuong-viec-j-edit').getByRole('button', { name: 'Sửa chữ' });
  await editBtn.click();
  const dlg = page.getByTestId('xuong-sua-chu-dialog');
  await expect(dlg).toBeVisible();
  await expect(page.getByTestId('xsc-loading')).toHaveText('Đang mở phần chữ…');

  // Cho GET trả về
  releaseGet!();
  await expect(page.getByTestId('xsc-workspace')).toBeVisible();
  await expect(page.getByTestId('xsc-suspect-text')).toHaveText('Có 2 chỗ nghe chưa chắc');
  await expect(page.getByTestId('xsc-row-0')).toContainText('Nghe chưa chắc: “hôm”');
  await expect(page.getByTestId('xsc-row-2')).toContainText('Đã lưu, chưa dựng');
  await expect(page.getByTestId('xsc-summary-text')).toHaveText('Chưa sửa gì');
  await expect(page.getByTestId('xsc-primary-btn')).toBeDisabled();

  // Sửa đoạn 0 rồi trả lại y cũ -> không có gì để lưu
  const input0 = page.getByTestId('xsc-input-0');
  await input0.fill('hôm qua tôi');
  await expect(page.getByTestId('xsc-row-0')).toContainText('Máy nghe: “hôm nay tôi”');
  await expect(page.getByTestId('xsc-row-0')).toContainText('Chưa lưu');
  await expect(page.getByTestId('xsc-summary-text')).toHaveText('Sửa chữ 1 đoạn, chưa lưu');
  await input0.fill('hôm nay tôi');
  await expect(page.getByTestId('xsc-summary-text')).toHaveText('Chưa sửa gì');
  await expect(page.getByTestId('xsc-primary-btn')).toBeDisabled();

  // Ô trống bị chặn và khóa cả hai nút lưu
  await input0.fill('   ');
  await expect(page.getByTestId('xsc-row-0')).toContainText(
    'Không để trống phụ đề. Muốn bỏ đoạn này thì bấm Bỏ.'
  );
  await expect(page.getByTestId('xsc-save-later-btn')).toBeDisabled();
  await expect(page.getByTestId('xsc-primary-btn')).toBeDisabled();
  await input0.fill('hôm nay tôi');

  // Bỏ đoạn 1 (có gan) -> gạch ngang, khóa ô, hiện nhãn + Gỡ kèm -> rồi Lấy lại
  const toggle1 = page.getByTestId('xsc-toggle-1');
  await toggle1.click();
  await expect(toggle1).toHaveText('Lấy lại');
  await expect(page.getByTestId('xsc-input-1')).toBeDisabled();
  await expect(page.getByTestId('xsc-row-1')).toContainText('Sẽ cắt khỏi video');
  await expect(page.getByTestId('xsc-row-1')).toContainText('Gỡ kèm: Cảnh sản phẩm “ví đen mở gập”');
  await expect(page.getByTestId('xsc-summary-text')).toHaveText('Bỏ 1 đoạn, chưa lưu');
  await toggle1.click();
  await expect(toggle1).toHaveText('Bỏ');
  await expect(page.getByTestId('xsc-input-1')).toBeEnabled();
  await expect(page.getByTestId('xsc-summary-text')).toHaveText('Chưa sửa gì');

  // Sửa đúng 1 chữ ở đoạn 2 -> Lưu, dựng sau -> chỉ gửi đúng đoạn 2
  await page.getByTestId('xsc-input-2').fill('bảo là rất cao');
  await page.getByTestId('xsc-save-later-btn').click();

  await expect(dlg).not.toBeVisible();
  expect(savedBodies).toEqual([
    {
      id: 'j-edit',
      phien_ban: 'ver-1',
      doi: [{ tu: [6, 7, 8], chu: 'bảo là rất cao' }],
      so_dung: [],
      dong_y_go: false,
      dung_lai: false
    }
  ]);
  await expect(page.getByTestId('xuong-live-region')).toHaveText('Đã lưu.');
  await expect(editBtn).toBeFocused();

  guards.assertNoErrors();
});

test('3 — Xác nhận con số (khóa tới khi tích, gửi lại đúng so_dung) + xác nhận gỡ cảnh + thông báo da_go', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  const job = makeJob({ id: 'j-confirm', slug: 'clip-sua', ten: 'Video đổi giá' });
  await mockBaseApis(page, [job]);

  await page.route('**/api/xuong/sua-chu?id=j-confirm', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(makeEditorPayload())
    })
  );

  const posts: any[] = [];
  await page.route('**/api/xuong/sua-chu', async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    const body = route.request().postDataJSON();
    posts.push(body);
    if (!body.dong_y_go || !Array.isArray(body.so_dung) || body.so_dung.length === 0) {
      await route.fulfill({
        status: 409,
        contentType: 'application/json; charset=utf-8',
        body: JSON.stringify({
          ok: false,
          loai: 'can-xac-nhan',
          so: [{ tu: [9, 10, 11], cu: 'giá 299k hôm nay', moi: 'giá 199k hôm nay' }],
          go: ['Cảnh sản phẩm “ví đen mở gập”']
        })
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        ...makeEditorPayload({ cho_dung: 2 }),
        da_go: ['Cảnh sản phẩm “ví đen mở gập”']
      })
    });
  });

  await page.goto('/xuong.html');
  await page.getByTestId('xuong-viec-j-confirm').getByRole('button', { name: 'Sửa chữ' }).click();
  await expect(page.getByTestId('xsc-workspace')).toBeVisible();

  await page.getByTestId('xsc-toggle-1').click();
  await page.getByTestId('xsc-input-3').fill('giá 199k hôm nay');
  await expect(page.getByTestId('xsc-summary-text')).toHaveText('Sửa chữ 1 đoạn, bỏ 1 đoạn, chưa lưu');

  await page.getByTestId('xsc-primary-btn').click();

  // Hộp xác nhận mở chồng lên, nút Đồng ý khóa tới khi tích
  const confirmDlg = page.getByTestId('xuong-sua-chu-confirm-dialog');
  await expect(confirmDlg).toBeVisible();
  await expect(confirmDlg).toContainText('Con số đã đổi');
  await expect(confirmDlg).toContainText('Máy nghe: “giá 299k hôm nay”');
  await expect(confirmDlg).toContainText('Bạn sửa: “giá 199k hôm nay”');
  await expect(confirmDlg).toContainText('Chữ trên video phải khớp lời nói. Nếu giá đã thay đổi, hãy quay lại đoạn đó.');
  await expect(confirmDlg).toContainText('Những thứ này sẽ bị gỡ khỏi video:');
  await expect(confirmDlg).toContainText('Cảnh sản phẩm “ví đen mở gập”');

  const okBtn = page.getByTestId('xsc-confirm-ok-btn');
  await expect(okBtn).toBeDisabled();

  // Quay lại sửa -> không mất chữ đang sửa
  await page.getByTestId('xsc-confirm-back-btn').click();
  await expect(confirmDlg).not.toBeVisible();
  await expect(page.getByTestId('xsc-input-3')).toHaveValue('giá 199k hôm nay');

  // Lưu lại -> tích xác nhận -> gửi lại đúng so_dung và dong_y_go=true, giữ dung_lai=true
  await page.getByTestId('xsc-primary-btn').click();
  await expect(confirmDlg).toBeVisible();
  await page.getByTestId('xsc-confirm-so-check-0').check();
  await expect(okBtn).toBeEnabled();
  await okBtn.click();

  await expect(page.getByTestId('xuong-sua-chu-dialog')).not.toBeVisible();
  expect(posts).toHaveLength(3);
  expect(posts[2]).toEqual({
    id: 'j-confirm',
    phien_ban: 'ver-1',
    doi: [
      { tu: [3, 4, 5], bo: true },
      { tu: [9, 10, 11], chu: 'giá 199k hôm nay' }
    ],
    so_dung: [[9, 10, 11]],
    dong_y_go: true,
    dung_lai: true
  });
  await expect(page.getByTestId('xuong-live-region')).toHaveText(
    'Đã lưu. Máy đang dựng lại, video cũ vẫn dùng được cho tới khi bản mới xong. Đã gỡ: Cảnh sản phẩm “ví đen mở gập”.'
  );

  guards.assertNoErrors({ allowPatterns: [/status of 409/i] });
});

test('4 — Xung đột da-doi, lỗi 400 khong-hop-le tại dòng, lỗi mạng không mất chữ và không còn video gốc', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  const job = makeJob({
    id: 'j-err',
    slug: 'clip-sua',
    ten: 'Video lỗi',
    dung_lai_duoc: false
  });
  await mockBaseApis(page, [job]);

  let getCount = 0;
  await page.route('**/api/xuong/sua-chu?id=j-err', (route) => {
    getCount += 1;
    return route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(
        makeEditorPayload({
          phien_ban: `ver-${getCount}`,
          cum: [
            {
              ma: '0-1',
              tu: [0, 1],
              chu: getCount === 1 ? 'bản cũ' : 'bản mới nhất',
              goc: 'bản cũ',
              bat_dau: 0,
              ket_thuc: 1,
              bo: false,
              doi: false,
              nghi: [],
              gan: []
            }
          ]
        })
      )
    });
  });

  let postMode: 'network' | 'invalid' | 'conflict' = 'network';
  await page.route('**/api/xuong/sua-chu', async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    if (postMode === 'network') {
      await route.abort('failed');
      return;
    }
    if (postMode === 'invalid') {
      await route.fulfill({
        status: 400,
        contentType: 'application/json; charset=utf-8',
        body: JSON.stringify({
          ok: false,
          loai: 'khong-hop-le',
          loi: [{ tu: [0, 1], thong_diep: 'Không dùng ký tự đặc biệt ở đoạn này.' }]
        })
      });
      return;
    }
    await route.fulfill({
      status: 409,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        ok: false,
        loai: 'da-doi',
        thong_diep: 'Nội dung vừa được sửa ở nơi khác. Đóng rồi mở lại để xem bản mới.'
      })
    });
  });

  await page.goto('/xuong.html');
  await page.getByTestId('xuong-viec-j-err').getByRole('button', { name: 'Sửa chữ' }).click();
  await expect(page.getByTestId('xsc-workspace')).toBeVisible();

  // dung_lai_duoc=false -> chỉ có nút Lưu + câu báo mất video gốc
  await expect(page.getByTestId('xsc-no-source-note')).toHaveText('Không còn video gốc nên không dựng lại được.');
  await expect(page.getByTestId('xsc-save-later-btn')).toBeHidden();
  await expect(page.getByTestId('xsc-primary-btn')).toHaveText('Lưu');
  await expect(page.getByTestId('xsc-primary-btn')).toBeDisabled();

  // 1) Mất mạng -> giữ nguyên chữ đang sửa
  const input0 = page.getByTestId('xsc-input-0');
  await input0.fill('chữ vừa gõ');
  await page.getByTestId('xsc-primary-btn').click();
  await expect(page.getByTestId('xsc-footer-error')).toHaveText(
    'Mất kết nối với xưởng. Các chỗ sửa vẫn còn đây, bấm Lưu lại khi có kết nối.'
  );
  await expect(input0).toHaveValue('chữ vừa gõ');

  // 2) 400 khong-hop-le -> lỗi hiện ngay tại dòng, không mất chữ
  postMode = 'invalid';
  await page.getByTestId('xsc-primary-btn').click();
  await expect(page.getByTestId('xsc-row-0')).toContainText('Không dùng ký tự đặc biệt ở đoạn này.');
  await expect(input0).toHaveValue('chữ vừa gõ');

  // 3) 409 da-doi -> hiện thong_diep + cảnh báo mất chỗ sửa + nút Tải lại bản mới
  postMode = 'conflict';
  await page.getByTestId('xsc-primary-btn').click();
  const conflictBox = page.getByTestId('xsc-conflict-box');
  await expect(conflictBox).toBeVisible();
  await expect(conflictBox).toContainText('Nội dung vừa được sửa ở nơi khác.');
  await expect(conflictBox).toContainText('Các chỗ vừa sửa ở đây sẽ mất.');
  await expect(input0).toHaveValue('chữ vừa gõ');

  await page.getByTestId('xsc-reload-latest-btn').click();
  await expect(input0).toHaveValue('bản mới nhất');

  guards.assertNoErrors({ allowPatterns: [/ERR_FAILED|Failed to fetch|status of 400|status of 409/i] });
});

test('5 — Đóng khi chưa lưu (nút Đóng, Esc, bấm nền), trả lời muộn không hiện sang video khác và chống XSS', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  const xss = '<img src=x onerror="window.__xscXss=1"> chữ an toàn';
  const jobs = [
    makeJob({ id: 'j-slow', slug: 'clip-slow', ten: 'Video mở chậm' }),
    makeJob({ id: 'j-fast', slug: 'clip-fast', ten: xss })
  ];
  await mockBaseApis(page, jobs);

  let releaseSlow: (() => void) | null = null;
  await page.route('**/api/xuong/sua-chu?id=j-slow', async (route) => {
    await new Promise<void>((resolve) => {
      releaseSlow = resolve;
    });
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(
        makeEditorPayload({
          slug: 'clip-slow',
          cum: [
            {
              ma: '0',
              tu: [0],
              chu: 'CHỮ CỦA VIDEO CHẬM KHÔNG ĐƯỢC HIỆN',
              goc: 'CHỮ CỦA VIDEO CHẬM KHÔNG ĐƯỢC HIỆN',
              bat_dau: 0,
              ket_thuc: 1,
              bo: false,
              doi: false,
              nghi: [],
              gan: []
            }
          ]
        })
      )
    });
  });
  await page.route('**/api/xuong/sua-chu?id=j-fast', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(
        makeEditorPayload({
          slug: 'clip-fast',
          cum: [
            {
              ma: '0',
              tu: [0],
              chu: xss,
              goc: xss,
              bat_dau: 0,
              ket_thuc: 1,
              bo: false,
              doi: false,
              nghi: [],
              gan: [xss]
            }
          ]
        })
      )
    })
  );

  await page.goto('/xuong.html');

  // Mở video chậm -> đóng ngay -> mở video nhanh -> cho video chậm trả về muộn
  await page.getByTestId('xuong-viec-j-slow').getByRole('button', { name: 'Sửa chữ' }).click();
  await expect(page.getByTestId('xsc-loading')).toBeVisible();
  await page.getByTestId('xsc-close-btn').click();
  await expect(page.getByTestId('xuong-sua-chu-dialog')).not.toBeVisible();

  await page.getByTestId('xuong-viec-j-fast').getByRole('button', { name: 'Sửa chữ' }).click();
  await expect(page.getByTestId('xsc-input-0')).toHaveValue(xss);

  releaseSlow!();
  await page.waitForTimeout(150);
  await expect(page.getByTestId('xsc-input-0')).toHaveValue(xss);
  await expect(page.getByTestId('xsc-list')).not.toContainText('CHỮ CỦA VIDEO CHẬM');

  // Chống XSS
  const xssFlag = await page.evaluate(() => (window as any).__xscXss);
  expect(xssFlag).toBeUndefined();

  // Sửa chữ -> thử đóng bằng nút Đóng -> hiện hộp "Bỏ các chỗ vừa sửa?", tiêu điểm mặc định ở "Sửa tiếp"
  await page.getByTestId('xsc-input-0').fill('đã sửa chưa lưu');
  await page.getByTestId('xsc-close-btn').click();
  const discardDlg = page.getByTestId('xuong-sua-chu-discard-dialog');
  await expect(discardDlg).toBeVisible();
  await expect(discardDlg).toContainText('Bỏ các chỗ vừa sửa?');
  await expect(page.getByTestId('xsc-discard-keep-btn')).toBeFocused();
  await page.getByTestId('xsc-discard-keep-btn').click();
  await expect(discardDlg).not.toBeVisible();

  // Thử đóng bằng Esc
  await page.keyboard.press('Escape');
  await expect(discardDlg).toBeVisible();
  await page.getByTestId('xsc-discard-keep-btn').click();

  // Thử đóng bằng bấm nền (tọa độ góc trái trên ngoài khung dialog)
  await page.mouse.click(4, 4);
  await expect(discardDlg).toBeVisible();
  await page.getByTestId('xsc-discard-confirm-btn').click();

  // Đóng hẳn -> video đã gỡ src
  await expect(page.getByTestId('xuong-sua-chu-dialog')).not.toBeVisible();
  await expect(page.getByTestId('xsc-video')).not.toHaveAttribute('src', /.+/);

  guards.assertNoErrors();
});

test('6 — Video: ▶ phát đúng đoạn kể cả đoạn bị bỏ rồi dừng ở ket_thuc; phát liên tục nhảy qua dãy đoạn bỏ', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  const job = makeJob({ id: 'j-vid', slug: 'clip-vid', ten: 'Video kiểm phát' });
  await mockBaseApis(page, [job]);

  await page.route('**/api/xuong/sua-chu?id=j-vid', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(
        makeEditorPayload({
          slug: 'clip-vid',
          thoi_luong: 4.0,
          cum: [
            { ma: '0', tu: [0], chu: 'đoạn một', goc: 'đoạn một', bat_dau: 0.0, ket_thuc: 0.8, bo: false, doi: false, nghi: [], gan: [] },
            { ma: '1', tu: [1], chu: 'đoạn hai bỏ', goc: 'đoạn hai bỏ', bat_dau: 0.8, ket_thuc: 1.8, bo: true, doi: false, nghi: [], gan: [] },
            { ma: '2', tu: [2], chu: 'đoạn ba bỏ', goc: 'đoạn ba bỏ', bat_dau: 1.8, ket_thuc: 2.8, bo: true, doi: false, nghi: [], gan: [] },
            { ma: '3', tu: [3], chu: 'đoạn bốn giữ', goc: 'đoạn bốn giữ', bat_dau: 2.8, ket_thuc: 3.9, bo: false, doi: false, nghi: [], gan: [] }
          ]
        })
      )
    })
  );

  await page.goto('/xuong.html');
  await page.getByTestId('xuong-viec-j-vid').getByRole('button', { name: 'Sửa chữ' }).click();
  await expect(page.getByTestId('xsc-workspace')).toBeVisible();

  const video = page.getByTestId('xsc-video');
  // Đợi metadata sẵn sàng
  await expect.poll(async () => video.evaluate((v: HTMLVideoElement) => v.readyState)).toBeGreaterThanOrEqual(1);

  // 1) Bấm ▶ trên đoạn 1 (đang bị bỏ, 0.8 -> 1.8): vẫn phát và dừng gần 1.8
  await page.getByTestId('xsc-play-1').click();
  await expect(page.getByTestId('xsc-video-overlay')).toHaveText('đoạn hai bỏ');
  await expect.poll(
    async () => video.evaluate((v: HTMLVideoElement) => v.paused && v.currentTime >= 1.65),
    { timeout: 5000 }
  ).toBe(true);
  const stoppedAt = await video.evaluate((v: HTMLVideoElement) => v.currentTime);
  expect(stoppedAt).toBeGreaterThanOrEqual(1.65);
  expect(stoppedAt).toBeLessThanOrEqual(2.15);

  // 2) Phát liên tục từ 0.5 -> gặp dãy bỏ [0.8..1.8, 1.8..2.8] -> nhảy một lần tới >= 2.8
  await video.evaluate(async (v: HTMLVideoElement) => {
    v.muted = true;
    v.currentTime = 0.5;
    await v.play();
  });
  await expect.poll(
    async () => video.evaluate((v: HTMLVideoElement) => v.currentTime),
    { timeout: 5000 }
  ).toBeGreaterThanOrEqual(2.75);
  await expect(page.getByTestId('xsc-video-overlay')).toHaveText('đoạn bốn giữ');

  await video.evaluate((v: HTMLVideoElement) => v.pause());
  guards.assertNoErrors();
});

test('7 — Đi bằng bàn phím từ Sửa chữ tới Lưu và dựng lại, Enter/Shift+Enter, 390 px không tràn ngang, 200 đoạn & poll nền không cướp tiêu điểm', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  const job = makeJob({ id: 'j-kbd', slug: 'clip-kbd', ten: 'Video bàn phím' });
  await mockBaseApis(page, [job]);

  const manyCum: MockCum[] = Array.from({ length: 200 }, (_, i) => ({
    ma: `${i}`,
    tu: [i],
    chu: `đoạn thoại số ${i + 1}`,
    goc: `đoạn thoại số ${i + 1}`,
    bat_dau: i * 0.02,
    ket_thuc: (i + 1) * 0.02,
    bo: i === 1, // đoạn 2 đang bị bỏ để thử Enter nhảy qua
    doi: false,
    nghi: i === 2 ? [0] : [],
    gan: []
  }));

  await page.route('**/api/xuong/sua-chu?id=j-kbd', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(makeEditorPayload({ slug: 'clip-kbd', cum: manyCum }))
    })
  );

  await page.goto('/xuong.html');

  // 1) Đi bằng bàn phím từ nút "Sửa chữ" -> Enter mở hộp -> sửa ô -> Tab tới "Lưu và dựng lại"
  const editBtn = page.getByTestId('xuong-viec-j-kbd').getByRole('button', { name: 'Sửa chữ' });
  await editBtn.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByTestId('xsc-workspace')).toBeVisible();
  await expect(page.locator('.xsc-row')).toHaveCount(200);

  // Enter từ ô 0 nhảy qua ô 1 (đang bỏ) sang ô 2; Shift+Enter về lại ô 0
  const input0 = page.getByTestId('xsc-input-0');
  const input2 = page.getByTestId('xsc-input-2');
  await input0.focus();
  await input0.fill('đoạn thoại đã sửa');
  await page.keyboard.press('Enter');
  await expect(input2).toBeFocused();
  await page.keyboard.press('Shift+Enter');
  await expect(input0).toBeFocused();

  // Poll nền chạy lúc đang gõ -> không cướp tiêu điểm, không đóng hộp
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
  await page.waitForTimeout(150);
  await expect(page.getByTestId('xuong-sua-chu-dialog')).toBeVisible();
  await expect(input0).toBeFocused();

  // Tab từ nút Tới chỗ tiếp theo (hoặc nút Lưu, dựng sau) tới "Lưu và dựng lại"
  await page.getByTestId('xsc-save-later-btn').focus();
  await page.keyboard.press('Tab');
  await expect(page.getByTestId('xsc-primary-btn')).toBeFocused();
  await expect(page.getByTestId('xsc-primary-btn')).toHaveText('Lưu và dựng lại');

  // 2) 390 px: không tràn ngang, nút và ô chữ cao >= 44 px, font-size input >= 16 px
  await page.setViewportSize({ width: 390, height: 844 });
  const layout390 = await page.evaluate(() => {
    const dlg = document.getElementById('xuong-sua-chu-dialog')!;
    const inp = dlg.querySelector('.xsc-input') as HTMLInputElement;
    const play = dlg.querySelector('.xsc-play-btn') as HTMLElement;
    const primary = dlg.querySelector('[data-testid="xsc-primary-btn"]') as HTMLElement;
    const listScroll = dlg.querySelector('.xsc-list-scroll') as HTMLElement;
    return {
      docOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
      dlgOverflow: dlg.scrollWidth > dlg.clientWidth,
      inputHeight: inp.getBoundingClientRect().height,
      inputFontSize: parseFloat(getComputedStyle(inp).fontSize),
      playHeight: play.getBoundingClientRect().height,
      primaryHeight: primary.getBoundingClientRect().height,
      listScrollHeight: listScroll.getBoundingClientRect().height
    };
  });
  expect(layout390.docOverflow).toBe(false);
  expect(layout390.dlgOverflow).toBe(false);
  expect(layout390.inputHeight).toBeGreaterThanOrEqual(44);
  expect(layout390.inputFontSize).toBeGreaterThanOrEqual(16);
  expect(layout390.playHeight).toBeGreaterThanOrEqual(44);
  expect(layout390.primaryHeight).toBeGreaterThanOrEqual(44);
  expect(layout390.listScrollHeight).toBeGreaterThanOrEqual(200);

  guards.assertNoErrors();
});

test('8 — Đi qua máy chủ thử thật (DASHBOARD_KHONG_CHAY_KVAI=1) thấy câu 503 tiếng Việt', async ({ page }) => {
  const guards = attachConsoleGuards(page);

  const slug = 'clip-503-that';
  const jobId = 'j503real0001';
  const workDir = path.join(thanhPhamRoot, slug, 'work');
  const soViecPath = path.join(tuDongStore, 'so-viec.json');
  const prevSoViec = fs.existsSync(soViecPath) ? fs.readFileSync(soViecPath, 'utf8') : null;

  fs.mkdirSync(workDir, { recursive: true });
  fs.mkdirSync(tuDongStore, { recursive: true });
  fs.writeFileSync(path.join(workDir, 'edit_plan.json'), '{"version":1}\n', 'utf8');
  fs.writeFileSync(path.join(workDir, 'transcript.json'), '{"sentences":[]}\n', 'utf8');
  fs.writeFileSync(path.join(workDir, 'source.mp4'), sampleVideo4s);
  fs.writeFileSync(
    soViecPath,
    JSON.stringify({
      version: 1,
      viec: [
        {
          id: jobId,
          slug,
          nguon: `${slug}.mp4`,
          ten_goc: 'Video thử 503 thật.mp4',
          phong_cach: 'thuong-mai',
          trang_thai: 'xong',
          tao_luc: '2026-12-17T10:00:00+07:00',
          giay: 60
        }
      ]
    }),
    'utf8'
  );

  try {
    // KHÔNG mock /api/xuong/viec hay /api/xuong/sua-chu — đi thẳng qua máy chủ sandbox thật
    await page.goto('/xuong.html');

    const card = page.getByTestId(`xuong-viec-${jobId}`);
    await expect(card).toBeVisible();
    await card.getByRole('button', { name: 'Sửa chữ' }).click();

    await expect(page.getByTestId('xsc-error-pane')).toBeVisible();
    await expect(page.getByTestId('xsc-load-error')).toHaveText('Máy dựng đang tắt theo cấu hình.');
    await expect(page.getByTestId('xsc-retry-load-btn')).toBeVisible();

    guards.assertNoErrors({ allowPatterns: [/status of 503/i] });
  } finally {
    fs.rmSync(path.join(thanhPhamRoot, slug), { recursive: true, force: true });
    if (prevSoViec !== null) {
      fs.writeFileSync(soViecPath, prevSoViec, 'utf8');
    } else {
      fs.rmSync(soViecPath, { force: true });
    }
  }
});

test('9 — B9.1: Bấm Esc nhiều lần khi chưa lưu hoặc đang lưu không đóng hộp và không mất chữ', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  const job = makeJob({ id: 'j-esc', slug: 'clip-sua', ten: 'Video chống mất chữ Esc' });
  await mockBaseApis(page, [job]);

  await page.route('**/api/xuong/sua-chu?id=j-esc', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(makeEditorPayload())
    })
  );

  const savedBodies: any[] = [];
  await page.route('**/api/xuong/sua-chu', async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    savedBodies.push(route.request().postDataJSON());
    // Treo 3 giây để kiểm Esc lúc đang lưu
    await new Promise((resolve) => setTimeout(resolve, 3000));
    await route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({ ...makeEditorPayload({ cho_dung: 1 }), da_go: [] })
    });
  });

  await page.goto('/xuong.html');
  await page.getByTestId('xuong-viec-j-esc').getByRole('button', { name: 'Sửa chữ' }).click();
  await expect(page.getByTestId('xsc-workspace')).toBeVisible();

  const dlg = page.getByTestId('xuong-sua-chu-dialog');
  const discardDlg = page.getByTestId('xuong-sua-chu-discard-dialog');
  const input0 = page.getByTestId('xsc-input-0');

  // 1) Có chỗ sửa chưa lưu: bấm Esc 6 lần liên tiếp (xen 150 ms) -> hộp chính vẫn mở, chữ còn nguyên
  await input0.fill('chữ quan trọng chưa lưu');
  await input0.focus();
  for (let i = 0; i < 6; i += 1) {
    await page.keyboard.press('Escape');
    await page.waitForTimeout(150);
  }
  await expect(dlg).toBeVisible();
  await expect(input0).toHaveValue('chữ quan trọng chưa lưu');

  if (await discardDlg.isVisible()) {
    await page.getByTestId('xsc-discard-keep-btn').click();
    await expect(discardDlg).not.toBeVisible();
  }

  // 2) Đang lưu (treo 3 giây): bấm Esc 3 lần -> hộp chính vẫn mở, không hiện hộp bỏ, lưu xong bình thường
  await page.getByTestId('xsc-save-later-btn').click();
  await expect(page.getByTestId('xsc-save-later-btn')).toHaveText('Đang lưu…');

  for (let i = 0; i < 3; i += 1) {
    await page.keyboard.press('Escape');
    await page.waitForTimeout(150);
  }
  await expect(dlg).toBeVisible();
  await expect(discardDlg).not.toBeVisible();

  // Đợi lưu xong bình thường
  await expect(dlg).not.toBeVisible({ timeout: 6000 });
  expect(savedBodies).toHaveLength(1);
  expect(savedBodies[0].doi).toEqual([{ tu: [0, 1, 2], chu: 'chữ quan trọng chưa lưu' }]);
  await expect(page.getByTestId('xuong-live-region')).toHaveText('Đã lưu.');

  guards.assertNoErrors();
});

test('10 — B9.2: 390x430 (mở bàn phím ảo) vùng danh sách >= 40%, thấy trọn >= 2 dòng, ô đang gõ không bị chân hộp che', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  await page.setViewportSize({ width: 390, height: 430 });

  const job = makeJob({ id: 'j-kb-mobile', slug: 'clip-sua', ten: 'Video điện thoại mở bàn phím' });
  await mockBaseApis(page, [job]);

  await page.route('**/api/xuong/sua-chu?id=j-kb-mobile', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(makeEditorPayload())
    })
  );

  await page.goto('/xuong.html');
  await page.getByTestId('xuong-viec-j-kb-mobile').getByRole('button', { name: 'Sửa chữ' }).click();
  await expect(page.getByTestId('xsc-workspace')).toBeVisible();

  // Sửa đoạn 0 để cả 2 nút lưu đều hiện ở chân hộp (tình huống chật nhất)
  await page.getByTestId('xsc-input-0').fill('hôm nay shop');

  const metrics = await page.evaluate(() => {
    const dlg = document.getElementById('xuong-sua-chu-dialog')!;
    const headSub = dlg.querySelector('.xsc-head-sub') as HTMLElement;
    const listScroll = dlg.querySelector('.xsc-list-scroll') as HTMLElement;
    const footer = dlg.querySelector('.xsc-footer') as HTMLElement;
    const rows = Array.from(dlg.querySelectorAll('.xsc-row')) as HTMLElement[];

    const scrollRect = listScroll.getBoundingClientRect();
    const footerRect = footer.getBoundingClientRect();
    const fullyVisibleRows = rows.filter((row) => {
      const r = row.getBoundingClientRect();
      return r.height > 0 && r.top >= scrollRect.top - 1 && r.bottom <= scrollRect.bottom + 1;
    }).length;

    const activeInput = document.activeElement as HTMLElement | null;
    const activeRect = activeInput ? activeInput.getBoundingClientRect() : null;

    return {
      winHeight: window.innerHeight,
      docOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
      dlgOverflow: dlg.scrollWidth > dlg.clientWidth,
      headSubHidden: getComputedStyle(headSub).display === 'none' || headSub.getBoundingClientRect().height === 0,
      listScrollHeight: scrollRect.height,
      fullyVisibleRows,
      activeInputInsideScroll: Boolean(
        activeRect &&
          activeRect.top >= scrollRect.top - 1 &&
          activeRect.bottom <= scrollRect.bottom + 1 &&
          activeRect.bottom <= footerRect.top + 1
      )
    };
  });

  expect(metrics.docOverflow).toBe(false);
  expect(metrics.dlgOverflow).toBe(false);
  expect(metrics.headSubHidden).toBe(true);
  expect(metrics.listScrollHeight).toBeGreaterThanOrEqual(metrics.winHeight * 0.4);
  expect(metrics.fullyVisibleRows).toBeGreaterThanOrEqual(2);
  expect(metrics.activeInputInsideScroll).toBe(true);

  // Chuyển sang ô cuối (ô 3) để chắc chắn ô đang gõ không bị chân hộp che
  const input3 = page.getByTestId('xsc-input-3');
  await input3.scrollIntoViewIfNeeded();
  await input3.focus();
  const bottomFocusOk = await page.evaluate(() => {
    const dlg = document.getElementById('xuong-sua-chu-dialog')!;
    const footerRect = dlg.querySelector('.xsc-footer')!.getBoundingClientRect();
    const scrollRect = dlg.querySelector('.xsc-list-scroll')!.getBoundingClientRect();
    const activeRect = (document.activeElement as HTMLElement).getBoundingClientRect();
    return activeRect.top >= scrollRect.top - 1 && activeRect.bottom <= footerRect.top + 1;
  });
  expect(bottomFocusOk).toBe(true);

  // Nút ▶ từng dòng vẫn chạy ở 390x430
  const video = page.getByTestId('xsc-video');
  await expect.poll(async () => video.evaluate((v: HTMLVideoElement) => v.readyState)).toBeGreaterThanOrEqual(1);
  await page.getByTestId('xsc-play-0').click();
  await expect.poll(
    async () => video.evaluate((v: HTMLVideoElement) => v.paused && v.currentTime >= 0.85),
    { timeout: 5000 }
  ).toBe(true);

  guards.assertNoErrors();
});

test('11 — B9.3: Sau hộp xác nhận con số (Quay lại sửa / Đóng), tiêu điểm trả về đúng nút lưu đã bấm', async ({ page }) => {
  const guards = attachConsoleGuards(page);
  const job = makeJob({ id: 'j-focus-confirm', slug: 'clip-sua', ten: 'Video tiêu điểm xác nhận' });
  await mockBaseApis(page, [job]);

  await page.route('**/api/xuong/sua-chu?id=j-focus-confirm', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify(makeEditorPayload())
    })
  );

  await page.route('**/api/xuong/sua-chu', async (route) => {
    if (route.request().method() !== 'POST') return route.continue();
    await route.fulfill({
      status: 409,
      contentType: 'application/json; charset=utf-8',
      body: JSON.stringify({
        ok: false,
        loai: 'can-xac-nhan',
        so: [{ tu: [9, 10, 11], cu: 'giá 299k hôm nay', moi: 'giá 199k hôm nay' }],
        go: []
      })
    });
  });

  await page.goto('/xuong.html');
  await page.getByTestId('xuong-viec-j-focus-confirm').getByRole('button', { name: 'Sửa chữ' }).click();
  await expect(page.getByTestId('xsc-workspace')).toBeVisible();

  await page.getByTestId('xsc-input-3').fill('giá 199k hôm nay');

  const confirmDlg = page.getByTestId('xuong-sua-chu-confirm-dialog');
  const primaryBtn = page.getByTestId('xsc-primary-btn');
  const saveLaterBtn = page.getByTestId('xsc-save-later-btn');

  // 1) Bấm nút chính ("Lưu và dựng lại") -> Quay lại sửa -> activeElement phải là nút chính
  await primaryBtn.click();
  await expect(confirmDlg).toBeVisible();
  await page.getByTestId('xsc-confirm-back-btn').click();
  await expect(confirmDlg).not.toBeVisible();
  await expect(primaryBtn).toBeFocused();

  // 2) Bấm nút phụ ("Lưu, dựng sau") -> Đóng hộp xác nhận -> activeElement phải là nút phụ
  await saveLaterBtn.click();
  await expect(confirmDlg).toBeVisible();
  await confirmDlg.getByRole('button', { name: 'Đóng' }).click();
  await expect(confirmDlg).not.toBeVisible();
  await expect(saveLaterBtn).toBeFocused();

  guards.assertNoErrors({ allowPatterns: [/status of 409/i] });
});
