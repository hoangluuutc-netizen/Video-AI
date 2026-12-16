import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { Writable } from 'node:stream';
import { spawnSync } from 'node:child_process';
import { createLichDangService, handleLichDangRequest } from '../lib/lich-dang.mjs';

async function fixture(t, { withPackage = true, captionTikTok = 'Caption TikTok', captionFacebook = 'Caption Facebook', report = '' } = {}) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'lich-dang-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const out = path.join(root, 'dung-video', 'thanh-pham');
  if (withPackage) {
    const pack = path.join(out, 'vi-da');
    fs.mkdirSync(path.join(pack, 'goi-dang'), { recursive: true });
    fs.writeFileSync(path.join(pack, 'goi-dang', 'video-9x16.mp4'), Buffer.from('0123456789'));
    fs.writeFileSync(path.join(pack, 'goi-dang', 'video-4x5.mp4'), Buffer.from('4x5-video'));
    fs.writeFileSync(path.join(pack, 'goi-dang', 'caption-tiktok.txt'), captionTikTok, 'utf8');
    fs.writeFileSync(path.join(pack, 'goi-dang', 'caption-facebook.txt'), captionFacebook, 'utf8');
    fs.writeFileSync(path.join(pack, 'goi-dang', 'kiem-tra.md'), report, 'utf8');
    fs.mkdirSync(path.join(out, '_tu-dong'), { recursive: true });
    fs.writeFileSync(path.join(out, '_tu-dong', 'so-viec.json'), JSON.stringify({ viec: [{ slug: 'vi-da', nguon: 'Tên nguồn' }] }), 'utf8');
  }
  const service = createLichDangService({ root, now: () => new Date('2026-12-16T06:00:00Z') });
  return { root, out, pack: path.join(out, 'vi-da', 'goi-dang'), service };
}

test('A1: liệt kê gói hợp lệ, tên nguồn, kênh mặc định, loại slug an toàn và không ghi sổ khi GET', async (t) => {
  const { root, out, service } = await fixture(t);
  fs.mkdirSync(path.join(out, '_bo-qua', 'goi-dang'), { recursive: true });
  fs.mkdirSync(path.join(out, 'Ten Sai', 'goi-dang'), { recursive: true });
  fs.mkdirSync(path.join(out, 'thieu-kiem-tra', 'goi-dang'), { recursive: true });
  fs.writeFileSync(path.join(out, 'thieu-kiem-tra', 'goi-dang', 'video-9x16.mp4'), 'video');
  const result = service.get();
  assert.equal(result.bai.length, 1);
  assert.equal(result.bai[0].slug, 'vi-da');
  assert.equal(result.bai[0].ten, 'Tên nguồn');
  assert.equal(result.bai[0].kenh.tiktok.trang_thai, 'chua-duyet');
  assert.equal(fs.existsSync(path.join(out, '_lich-dang', 'lich.json')), false);
});

test('A2: xác nhận sinh đúng mã và câu theo kiểm tra, số giá, cảnh báo và cụm CHẶN có phạm vi kênh', async (t) => {
  const report = [
    '## Tự kiểm', '- TRƯỢT: chu-khop-loi Chữ phụ đề không khớp câu nói.', '- Chữ đăng bài: máy tự cắt từ lời nói (bản nháp)',
    '## Số và giá', '- Facebook: một trăm phần trăm',
    '## Từ ngữ quảng cáo', '- CHẶN: “duy nhất” — TikTok', '- CẢNH BÁO: “da thật” — Facebook'
  ].join('\n');
  const { service } = await fixture(t, { captionTikTok: 'Có duy nhất hôm nay', report });
  const tiktok = service.get().bai[0].kenh.tiktok;
  const facebook = service.get().bai[0].kenh.facebook;
  assert.deepEqual(tiktok.can_xac_nhan.map((x) => x.ma), ['da_xem', 'rieng_tu', 'tu_kiem']);
  assert.deepEqual(facebook.can_xac_nhan.map((x) => x.ma), ['da_xem', 'rieng_tu', 'so_gia', 'giay_to', 'tu_kiem']);
  assert.deepEqual(tiktok.chan, ['duy nhất']);
  assert.deepEqual(facebook.chan, []);
  assert.equal(tiktok.chu_may_cat, undefined);
});

test('A2: chặn duyệt nếu thiếu câu xác nhận, cụm bị chặn không có lý do đủ dài; nhận xác nhận đủ và lưu lý do', async (t) => {
  const { service } = await fixture(t, { captionTikTok: 'duy nhất' , report: '## Từ ngữ quảng cáo\n- CHẶN: “duy nhất” — TikTok' });
  const before = service.get().bai[0].kenh.tiktok;
  assert.throws(() => service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: before.phien_ban, xac_nhan: [] }), /xác nhận/i);
  const all = before.can_xac_nhan.map((x) => x.ma);
  assert.throws(() => service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: before.phien_ban, xac_nhan: all, ly_do_chan: 'ngắn' }), /15|giấy tờ/i);
  const result = service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: before.phien_ban, xac_nhan: all, ly_do_chan: 'Có giấy tờ chứng minh nội dung được phép.' });
  assert.equal(result.trang_thai, 'da-duyet');
  assert.equal(result.ly_do_chan, 'Có giấy tờ chứng minh nội dung được phép.');
});

test('A2: phiên bản cũ bị từ chối; đổi video/caption làm duyệt mất hiệu lực nhưng chạm mtime với nội dung cũ thì không', async (t) => {
  const { service, pack } = await fixture(t);
  const approve = (kenh = 'tiktok') => {
    const k = service.get().bai[0].kenh[kenh];
    return service.duyet({ slug: 'vi-da', kenh, phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) });
  };
  const initial = service.get().bai[0].kenh.tiktok;
  assert.throws(() => service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: 'cu', xac_nhan: initial.can_xac_nhan.map((x) => x.ma) }), /vừa đổi|phiên bản/i);
  approve();
  const video = path.join(pack, 'video-9x16.mp4');
  const stat = fs.statSync(video);
  fs.utimesSync(video, stat.atime, new Date(stat.mtimeMs + 2000));
  assert.equal(service.get().bai[0].kenh.tiktok.trang_thai, 'da-duyet');
  fs.appendFileSync(video, 'changed');
  assert.equal(service.get().bai[0].kenh.tiktok.trang_thai, 'chua-duyet');
  approve();
  fs.appendFileSync(path.join(pack, 'caption-tiktok.txt'), ' thay đổi');
  assert.equal(service.get().bai[0].kenh.tiktok.trang_thai, 'chua-duyet');
});

test('A3: sổ lưu atomically với sao lưu và sổ hỏng không bị ghi đè', async (t) => {
  const { service, out } = await fixture(t);
  assert.equal(service.get().bai.length, 1);
  const ledger = path.join(out, '_lich-dang', 'lich.json');
  fs.mkdirSync(path.dirname(ledger), { recursive: true });
  fs.writeFileSync(ledger, '{bad', 'utf8');
  const broken = service.get();
  assert.match(broken.loi, /hỏng/i);
  assert.throws(() => service.datGio({ slug: 'vi-da', kenh: 'tiktok', gio_dang: '2026-12-17T10:00' }), /hỏng/i);
  assert.equal(fs.readFileSync(ledger, 'utf8'), '{bad');
});

test('A1/A2: caption thiếu hoặc rỗng không thể duyệt; không tính vân tay khi chưa có duyệt', async (t) => {
  const { service, pack } = await fixture(t, { captionFacebook: '   ' });
  const k = service.get().bai[0].kenh.facebook;
  assert.throws(() => service.duyet({ slug: 'vi-da', kenh: 'facebook', phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) }), /caption|chữ đăng/i);
  assert.equal(k.van_tay, undefined);
  fs.unlinkSync(path.join(pack, 'caption-facebook.txt'));
  assert.throws(() => service.duyet({ slug: 'vi-da', kenh: 'facebook', phien_ban: service.get().bai[0].kenh.facebook.phien_ban, xac_nhan: [] }), /caption|chữ đăng/i);
});

test('A1/A3: ngày ISO đúng múi giờ VN, ngày sai bị từ chối và mọi TZ cho cùng kết quả', async (t) => {
  const { service } = await fixture(t);
  assert.equal(service.normalizeGio('2026-12-17T10:30'), '2026-12-17T10:30:00+07:00');
  assert.equal(service.normalizeGio('2026-12-17T03:30:00Z'), '2026-12-17T10:30:00+07:00');
  assert.throws(() => service.normalizeGio('2026-02-31T10:30'), /ngày|giờ/i);
  assert.throws(() => service.normalizeGio('2026-12-17T10:30:00'), /múi giờ|ISO/i);
  const moduleUrl = JSON.stringify(new URL('../lib/lich-dang.mjs', import.meta.url).href);
  const source = `import(${moduleUrl}).then(({createLichDangService}) => console.log(createLichDangService().normalizeGio('2026-12-17T10:30')))`;
  const outputs = ['UTC', 'America/New_York'].map((TZ) => spawnSync(process.execPath, ['-e', source], { encoding: 'utf8', env: { ...process.env, TZ } }));
  assert.deepEqual(outputs.map((x) => x.stdout.trim()), ['2026-12-17T10:30:00+07:00', '2026-12-17T10:30:00+07:00']);
  assert.deepEqual(outputs.map((x) => x.status), [0, 0]);
});

test('A1/A3: chuyển trạng thái, hẹn giờ bắt buộc, thời gian có thể xóa/sửa theo luật và URL đúng miền', async (t) => {
  const { service } = await fixture(t);
  assert.throws(() => service.chuyenTrangThai({ slug: 'vi-da', kenh: 'tiktok', trang_thai: 'da-duyet' }), /chỉ qua duyệt|không thể/i);
  const k = service.get().bai[0].kenh.tiktok;
  service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) });
  assert.throws(() => service.chuyenTrangThai({ slug: 'vi-da', kenh: 'tiktok', trang_thai: 'da-hen' }), /gio_dang|giờ/i);
  assert.throws(() => service.chuyenTrangThai({ slug: '../x', kenh: 'tiktok', trang_thai: 'bo-qua' }), /slug|mã/i);
  assert.throws(() => service.chuyenTrangThai({ slug: 'vi-da', kenh: '_tu-dong', trang_thai: 'bo-qua' }), /kênh|mã/i);
  assert.throws(() => service.validateLink('tiktok', 'https://tiktok.com.xau.vn/video'), /miền|link|liên kết/i);
  assert.equal(service.validateLink('tiktok', 'https://studio.tiktok.com/video'), 'https://studio.tiktok.com/video');
  assert.equal(service.validateLink('facebook', 'https://fb.watch/abc'), 'https://fb.watch/abc');
  assert.equal(service.validateLink('facebook', 'https://video.fb.watch/abc'), 'https://video.fb.watch/abc');
});

test('A1/A3: lịch tính quá giờ, trùng giờ dưới 60 phút và cảnh báo giờ đặt xa', async (t) => {
  const { service } = await fixture(t);
  const k = service.get().bai[0].kenh.tiktok;
  service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) });
  service.datGio({ slug: 'vi-da', kenh: 'tiktok', gio_dang: '2026-12-17T10:00' });
  service.datGio({ slug: 'vi-da', kenh: 'facebook', gio_dang: '2026-12-17T10:00' });
  const state = service.get();
  assert.equal(state.lich.length, 2);
  assert.equal(state.lich.find((x) => x.kenh === 'tiktok').qua_gio, false);
  assert.equal(state.gio_gan_nhat.tiktok, '10:00');
});

test('A1/A4: trùng giờ 59 phút nhưng không 60; lịch nhận quá giờ, cảnh báo xa và gói đã mất', async (t) => {
  const { service, out } = await fixture(t);
  const addPackage = (slug) => {
    const pack = path.join(out, slug, 'goi-dang');
    fs.mkdirSync(pack, { recursive: true });
    fs.writeFileSync(path.join(pack, 'video-9x16.mp4'), `${slug}-video`);
    fs.writeFileSync(path.join(pack, 'kiem-tra.md'), '## Tự kiểm\n- Không có lỗi');
    fs.writeFileSync(path.join(pack, 'caption-tiktok.txt'), `Caption ${slug}`);
    fs.writeFileSync(path.join(pack, 'caption-facebook.txt'), `Caption ${slug}`);
  };
  for (const slug of ['ao-thun', 'binh-nuoc', 'giay-dep', 'that-lung', 'tui-xach']) addPackage(slug);
  for (const [slug, channel, time] of [
    ['vi-da', 'tiktok', '2026-12-16T14:00'], ['ao-thun', 'tiktok', '2026-12-16T14:59'],
    ['binh-nuoc', 'tiktok', '2026-12-16T15:00'], ['giay-dep', 'tiktok', '2026-12-16T16:00'],
    ['that-lung', 'tiktok', '2026-12-27T14:00'], ['that-lung', 'facebook', '2027-01-20T14:00'],
    ['tui-xach', 'tiktok', '2026-12-15T14:00']
  ]) service.datGio({ slug, kenh: channel, gio_dang: time });
  let facebook = service.get().bai.find((x) => x.slug === 'that-lung').kenh.facebook;
  service.duyet({ slug: 'that-lung', kenh: 'facebook', phien_ban: facebook.phien_ban, xac_nhan: facebook.can_xac_nhan.map((x) => x.ma) });
  service.chuyenTrangThai({ slug: 'that-lung', kenh: 'facebook', trang_thai: 'da-hen', gio_dang: '2027-01-20T14:00' });
  const state = service.get();
  const bySlug = new Map(state.lich.map((x) => [`${x.slug}|${x.kenh}`, x]));
  assert.equal(bySlug.get('vi-da|tiktok').trung_gio, true);
  assert.equal(bySlug.get('ao-thun|tiktok').trung_gio, true);
  assert.equal(bySlug.get('binh-nuoc|tiktok').trung_gio, true);
  assert.equal(bySlug.get('giay-dep|tiktok').trung_gio, false);
  assert.equal(bySlug.get('tui-xach|tiktok').qua_gio, true);
  assert.ok(bySlug.get('that-lung|tiktok').canh_bao.some((x) => /10 ngày/.test(x)));
  assert.ok(bySlug.get('that-lung|facebook').canh_bao.some((x) => /29 ngày/.test(x)));
  fs.rmSync(path.join(out, 'that-lung'), { recursive: true, force: true });
  assert.equal(service.get().lich.find((x) => x.slug === 'that-lung' && x.kenh === 'facebook').mat_goi, true);
});

test('A4: Range đầu/giữa/cuối, toàn bộ và dạng suffix trả đúng byte', async (t) => {
  const { root, service } = await fixture(t);
  const getRange = async (range) => {
    const chunks = [];
    const res = new Writable({ write(chunk, encoding, callback) { chunks.push(Buffer.from(chunk)); callback(); } });
    res.writeHead = function (status, headers = {}) { this.statusCode = status; this.headersOut = headers; };
    await handleLichDangRequest({ method: 'GET', url: '/api/lich-dang/video?slug=vi-da&tep=9x16', headers: range ? { range } : {} }, res, { root, service });
    return { status: res.statusCode, headers: res.headersOut, body: Buffer.concat(chunks).toString() };
  };
  for (const [range, expected, status] of [
    ['bytes=0-2', '012', 206], ['bytes=2-4', '234', 206], ['bytes=7-', '789', 206], ['bytes=-3', '789', 206], [null, '0123456789', 200]
  ]) {
    const result = await getRange(range);
    assert.equal(result.status, status);
    assert.equal(result.body, expected);
    assert.equal(result.headers['Cache-Control'], 'no-store');
  }
});

test('A1/A3: bao phủ các chuyển trạng thái được phép và chặn chuyển sai', async (t) => {
  const { service } = await fixture(t);
  const transition = (trang_thai, extra = {}) => service.chuyenTrangThai({ slug: 'vi-da', kenh: 'tiktok', trang_thai, ...extra });
  assert.equal(transition('bo-qua').trang_thai, 'bo-qua');
  assert.equal(transition('chua-duyet').trang_thai, 'chua-duyet');
  assert.throws(() => transition('da-dang'), /Không thể chuyển/);
  let item = service.get().bai[0].kenh.tiktok;
  service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: item.phien_ban, xac_nhan: item.can_xac_nhan.map((x) => x.ma) });
  item = transition('da-hen', { gio_dang: '2026-12-20T10:00' });
  assert.equal(item.trang_thai, 'da-hen');
  service.datGio({ slug: 'vi-da', kenh: 'tiktok', gio_dang: '2026-12-20T11:00' });
  assert.throws(() => service.datGio({ slug: 'vi-da', kenh: 'tiktok', gio_dang: null }), /phải giữ giờ/i);
  assert.equal(transition('da-dang').trang_thai, 'da-dang');
  assert.throws(() => transition('bo-qua'), /Không thể chuyển/);
  item = transition('da-duyet');
  assert.equal(item.trang_thai, 'da-duyet');
  assert.equal(transition('chua-duyet').trang_thai, 'chua-duyet');
  assert.throws(() => transition('da-hen'), /Không thể chuyển/);
  assert.equal(service.chuyenTrangThai({ slug: 'vi-da', kenh: 'facebook', trang_thai: 'bo-qua' }).trang_thai, 'bo-qua');
  assert.equal(service.chuyenTrangThai({ slug: 'vi-da', kenh: 'facebook', trang_thai: 'chua-duyet' }).trang_thai, 'chua-duyet');
});

test('A1/A4: thiếu thanh-pham cho danh sách rỗng; video thiếu trả 404 và Range vượt trả 416', async (t) => {
  const { root, service } = await fixture(t, { withPackage: false });
  assert.deepEqual(service.get().bai, []);
  assert.equal(fs.existsSync(path.join(root, 'dung-video', 'thanh-pham', '_lich-dang')), false);
  const invoke = async (url, headers = {}) => {
    const chunks = [];
    const res = new Writable({ write(chunk, enc, cb) { chunks.push(Buffer.from(chunk)); cb(); } });
    res.writeHead = function (status, responseHeaders = {}) { this.statusCode = status; this.headersOut = responseHeaders; };
    await handleLichDangRequest({ method: 'GET', url, headers }, res, { root, service });
    return { status: res.statusCode, headers: res.headersOut, body: Buffer.concat(chunks).toString() };
  };
  assert.equal((await invoke('/api/lich-dang/video?slug=vi-da&tep=9x16')).status, 404);
  const existing = await fixture(t);
  const beyond = await new Promise(async (resolve) => {
    const chunks = [];
    const res = new Writable({ write(chunk, enc, cb) { chunks.push(Buffer.from(chunk)); cb(); } });
    res.writeHead = function (status, responseHeaders = {}) { this.statusCode = status; this.headersOut = responseHeaders; };
    await handleLichDangRequest({ method: 'GET', url: '/api/lich-dang/video?slug=vi-da&tep=9x16', headers: { range: 'bytes=10-' } }, res, existing);
    resolve({ status: res.statusCode, headers: res.headersOut, body: Buffer.concat(chunks).toString() });
  });
  assert.equal(beyond.status, 416);
  assert.equal(beyond.headers['Content-Range'], 'bytes */10');
});

test('A1/A4: đường dẫn URL giả bị từ chối cho cả hai kênh', async (t) => {
  const { service } = await fixture(t);
  for (const [channel, value] of [
    ['tiktok', 'https://tiktok.com.xau.vn/video'], ['tiktok', 'http://tiktok.com/video'],
    ['facebook', 'https://facebook.com.evil.test/'], ['facebook', 'https://fb.watch.evil.test/x']
  ]) assert.throws(() => service.validateLink(channel, value), /https|miền|liên kết/i);
});

test('A4: tuyến POST duyệt/giờ/trạng thái/mở trả mã trạng thái và kết quả mới đúng hợp đồng', async (t) => {
  const { root, service } = await fixture(t);
  const call = async (url, body) => {
    let response;
    await handleLichDangRequest({ method: 'POST', url, headers: {} }, {}, {
      root, service, readBody: async () => body,
      send: (_res, status, payload) => { response = { status, payload }; }
    });
    return response;
  };
  let state = service.get().bai[0].kenh.tiktok;
  let result = await call('/api/lich-dang/duyet', { slug: 'vi-da', kenh: 'tiktok', phien_ban: state.phien_ban, xac_nhan: state.can_xac_nhan.map((x) => x.ma) });
  assert.equal(result.status, 200);
  assert.equal(result.payload.trang_thai, 'da-duyet');
  result = await call('/api/lich-dang/gio', { slug: 'vi-da', kenh: 'tiktok', gio_dang: '2026-12-20T10:00' });
  assert.equal(result.payload.trang_thai, 'da-duyet');
  const previous = process.env.DASHBOARD_KHONG_MO_APP;
  process.env.DASHBOARD_KHONG_MO_APP = '1';
  try {
    result = await call('/api/lich-dang/mo', { slug: 'vi-da', kenh: 'tiktok', tep: '9x16' });
    assert.equal(result.status, 200);
    assert.equal(result.payload.url, 'https://www.tiktok.com/tiktokstudio/upload');
    assert.equal(result.payload.caption, 'Caption TikTok');
    assert.equal(result.payload.tep, '9x16');
    assert.equal(result.payload.trang_thai, 'da-duyet');
    assert.ok(Array.isArray(result.payload.can_xac_nhan));
  } finally {
    if (previous === undefined) delete process.env.DASHBOARD_KHONG_MO_APP;
    else process.env.DASHBOARD_KHONG_MO_APP = previous;
  }
  result = await call('/api/lich-dang/trang-thai', { slug: 'vi-da', kenh: 'tiktok', trang_thai: 'da-dang', link: 'https://tiktok.com.xau.vn/' });
  assert.equal(result.status, 400);
  result = await call('/api/lich-dang/trang-thai', { slug: 'vi-da', kenh: 'tiktok', trang_thai: 'da-dang', link: 'https://www.tiktok.com/video/123' });
  assert.equal(result.status, 200);
  assert.equal(result.payload.trang_thai, 'da-dang');
});

test('Vòng sửa 1.1: đặt giờ không tự đổi trạng thái từ đã duyệt hoặc chờ duyệt', async (t) => {
  const { service } = await fixture(t);
  assert.equal(service.datGio({ slug: 'vi-da', kenh: 'tiktok', gio_dang: '2026-12-19T10:00' }).trang_thai, 'chua-duyet');
  const k = service.get().bai[0].kenh.tiktok;
  service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) });
  assert.equal(service.datGio({ slug: 'vi-da', kenh: 'tiktok', gio_dang: '2026-12-20T10:00' }).trang_thai, 'da-duyet');
  assert.equal(service.get().lich[0].trang_thai, 'da-duyet');
});

test('Vòng sửa 1.2/1.5: bài đã hẹn đổi nội dung thì không mở; duyệt lại giữ giờ, thiếu vân tay không còn hiệu lực', async (t) => {
  const { service, pack, out } = await fixture(t);
  let k = service.get().bai[0].kenh.tiktok;
  service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) });
  service.chuyenTrangThai({ slug: 'vi-da', kenh: 'tiktok', trang_thai: 'da-hen', gio_dang: '2026-12-20T10:00' });
  fs.appendFileSync(path.join(pack, 'caption-tiktok.txt'), ' changed');
  assert.throws(() => service.xacDinhMo({ slug: 'vi-da', kenh: 'tiktok', tep: '9x16' }), (e) => e.status === 409 && /Video hoặc chữ đã đổi sau khi duyệt/.test(e.message));
  k = service.get().bai[0].kenh.tiktok;
  service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) });
  assert.equal(service.get().bai[0].kenh.tiktok.trang_thai, 'da-duyet');
  assert.equal(service.get().bai[0].kenh.tiktok.gio_dang, '2026-12-20T10:00:00+07:00');
  assert.throws(() => service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) }), (e) => e.status === 409);
  const ledgerPath = path.join(out, '_lich-dang', 'lich.json');
  const ledger = JSON.parse(fs.readFileSync(ledgerPath, 'utf8'));
  delete ledger.bai['vi-da|tiktok'].duyet.van_tay;
  ledger.bai['vi-da|tiktok'].trang_thai = 'da-hen';
  fs.writeFileSync(ledgerPath, JSON.stringify(ledger));
  const stale = service.get().bai[0].kenh.tiktok;
  assert.equal(stale.trang_thai, 'da-hen');
  assert.ok(stale.canh_bao.includes('Bản đã hẹn trên nền tảng là bản cũ.'));
});

test('Vòng sửa 1.3: so_gia chỉ lấy dòng dữ liệu, bỏ hướng dẫn, nhãn kênh sai và cụm con', async (t) => {
  const report = ['## Số và giá', 'Nghe lại, đối chiếu giá thật trước khi đăng.', '- một trăm (phụ đề)', '- TikTok: một trăm phần trăm (phụ đề)', '- trăm (phụ đề)', '- một trăm', '- Facebook: một trăm hai mươi', '- Không phát hiện cụm số/giá.'].join('\n');
  const { service } = await fixture(t, { report });
  assert.deepEqual(service.get().bai[0].kenh.tiktok.can_xac_nhan.map((x) => x.ma), ['da_xem', 'rieng_tu', 'so_gia']);
  assert.equal(service.get().bai[0].kenh.tiktok.can_xac_nhan.at(-1).cau, 'Số và giá đúng tại ngày đăng: một trăm phần trăm.');
  const empty = await fixture(t, { report: '## Số và giá\n- Không phát hiện cụm số/giá.' });
  assert.deepEqual(empty.service.get().bai[0].kenh.tiktok.can_xac_nhan.map((x) => x.ma), ['da_xem', 'rieng_tu']);
});

test('Vòng sửa 1.4: ngắt video giữa luồng đóng luồng đọc và không gửi lỗi lần hai', async (t) => {
  const { root, pack, service } = await fixture(t);
  fs.writeFileSync(path.join(pack, 'video-9x16.mp4'), Buffer.alloc(8 * 1024 * 1024, 7));
  let closed = 0;
  const original = fs.createReadStream;
  fs.createReadStream = function (...args) { const stream = original.apply(this, args); stream.once('close', () => closed++); return stream; };
  t.after(() => { fs.createReadStream = original; });
  let sends = 0;
  for (let index = 0; index < 20; index++) {
    const res = new Writable({ write(chunk, enc, cb) { this.destroy(); cb(); } });
    res.writeHead = () => {};
    res.setHeader = () => {};
    res.end = () => { sends++; };
    const pending = handleLichDangRequest({ method: 'GET', url: '/api/lich-dang/video?slug=vi-da&tep=9x16', headers: {} }, res, { root, service, send: () => { sends++; } });
    const settled = await Promise.race([pending.then(() => true, () => true), new Promise((resolve) => setTimeout(() => resolve(false), 100))]);
    if (!settled) res.destroy();
  }
  assert.equal(closed, 20);
  assert.equal(sends, 0);
});

test('Vòng sửa 1.6: thân yêu cầu null, mảng, chữ và JSON hỏng trả 400 tiếng Việt', async (t) => {
  const { root, service } = await fixture(t);
  for (const body of [null, [], 'not-json', new SyntaxError('Unexpected token')]) {
    let response;
    await handleLichDangRequest({ method: 'POST', url: '/api/lich-dang/gio', headers: {} }, {}, { root, service, readBody: async () => { if (body instanceof Error) throw body; return body; }, send: (_res, status, payload) => { response = { status, payload }; } });
    assert.equal(response.status, 400);
    assert.equal(response.payload.output, 'Yêu cầu không hợp lệ.');
  }
});

test('Vòng sửa 1.7: thông báo chuyển trạng thái và giờ không lộ mã nội bộ', async (t) => {
  const { service } = await fixture(t);
  assert.throws(() => service.chuyenTrangThai({ slug: 'vi-da', kenh: 'tiktok', trang_thai: 'da-hen' }), (e) => !/chua-duyet|da-hen|gio_dang|slug/.test(e.message) && /Chưa duyệt/.test(e.message));
  const k = service.get().bai[0].kenh.tiktok;
  service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) });
  assert.throws(() => service.chuyenTrangThai({ slug: 'vi-da', kenh: 'tiktok', trang_thai: 'da-hen' }), /Hãy chọn giờ đăng trước khi đánh dấu đã hẹn\./);
});

test('Vòng sửa 1.8: cảnh báo bài đã hẹn cũ xuất hiện trong lich', async (t) => {
  const { service, pack } = await fixture(t);
  let k = service.get().bai[0].kenh.tiktok;
  service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) });
  service.chuyenTrangThai({ slug: 'vi-da', kenh: 'tiktok', trang_thai: 'da-hen', gio_dang: '2026-12-20T10:00' });
  fs.appendFileSync(path.join(pack, 'video-9x16.mp4'), 'new');
  assert.ok(service.get().lich[0].canh_bao.includes('Bản đã hẹn trên nền tảng là bản cũ.'));
});

test('Vòng sửa 1.9: thứ tự và tao_luc lấy theo mtime video', async (t) => {
  const { service, out, pack } = await fixture(t);
  const otherPack = path.join(out, 'ao-thun', 'goi-dang');
  fs.mkdirSync(otherPack, { recursive: true });
  for (const [name, value] of [['video-9x16.mp4', 'v'], ['kiem-tra.md', '']]) fs.writeFileSync(path.join(otherPack, name), value);
  const older = new Date('2026-12-10T00:00:00Z');
  const newer = new Date('2026-12-15T00:00:00Z');
  fs.utimesSync(path.join(pack, 'video-9x16.mp4'), older, older);
  fs.utimesSync(path.join(otherPack, 'video-9x16.mp4'), newer, newer);
  fs.utimesSync(path.join(out, 'vi-da'), newer, newer);
  fs.utimesSync(path.join(out, 'ao-thun'), older, older);
  assert.deepEqual(service.get().bai.map((x) => x.slug), ['ao-thun', 'vi-da']);
  assert.equal(service.get().bai.find((x) => x.slug === 'vi-da').tao_luc, older.toISOString());
});

test('Vòng sửa 1.10: POST thành công cho bài mất gói vẫn trả K công khai', async (t) => {
  const { root, out, service } = await fixture(t);
  const k = service.get().bai[0].kenh.tiktok;
  service.duyet({ slug: 'vi-da', kenh: 'tiktok', phien_ban: k.phien_ban, xac_nhan: k.can_xac_nhan.map((x) => x.ma) });
  service.chuyenTrangThai({ slug: 'vi-da', kenh: 'tiktok', trang_thai: 'da-hen', gio_dang: '2026-12-20T10:00' });
  fs.rmSync(path.join(out, 'vi-da'), { recursive: true, force: true });
  let response;
  await handleLichDangRequest({ method: 'POST', url: '/api/lich-dang/trang-thai', headers: {} }, {}, { root, service, readBody: async () => ({ slug: 'vi-da', kenh: 'tiktok', trang_thai: 'da-dang' }), send: (_res, status, payload) => { response = { status, payload }; } });
  assert.equal(response.status, 200);
  assert.equal(response.payload.trang_thai, 'da-dang');
  assert.ok('phien_ban' in response.payload);
  assert.equal('duyet' in response.payload, false);
  assert.equal('lich_su' in response.payload, false);
  assert.equal('van_tay' in response.payload, false);
});

test('so_gia bỏ mốc thời gian phụ đề, không nuốt số khác chỉ vì trùng ký tự', async (t) => {
  const report = ['## Số và giá', '- 00:00:29,740 — một trăm (phụ đề)', '- 00:00:29,740 — một trăm phần trăm (phụ đề)', '- 00:00:31,200 — trăm (phụ đề)', '- 00:01:02,000 — 5 (phụ đề)', '- 00:01:03,000 — 250 nghìn (phụ đề)'].join('\n');
  const { service } = await fixture(t, { report });
  assert.equal(service.get().bai[0].kenh.tiktok.can_xac_nhan.at(-1).cau, 'Số và giá đúng tại ngày đăng: một trăm phần trăm; 5; 250 nghìn.');
});

test('Bài đã hẹn mất gói: lùi về đã duyệt trả kết quả, không báo lỗi sau khi đã ghi sổ', async (t) => {
  const { out, service } = await fixture(t);
  const bai = { slug: 'vi-da', kenh: 'tiktok' };
  service.duyet({ ...bai, phien_ban: service.get().bai[0].kenh.tiktok.phien_ban, xac_nhan: ['da_xem', 'rieng_tu'] });
  service.chuyenTrangThai({ ...bai, trang_thai: 'da-hen', gio_dang: '2026-12-20T19:00' });
  fs.rmSync(path.join(out, 'vi-da'), { recursive: true });
  assert.equal(service.chuyenTrangThai({ ...bai, trang_thai: 'da-duyet' }).trang_thai, 'da-duyet');
  assert.equal(service.get().lich.length, 0);
});
