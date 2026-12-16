import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import http from 'node:http';
import { execFileSync } from 'node:child_process';
import { EventEmitter } from 'node:events';
import { createXuongService, handleXuongRequest, slugXuong } from '../lib/xuong.mjs';

async function fixture(t, options = {}) {
  const root = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'gd5-xuong-'));
  t.after(() => fs.promises.rm(root, { recursive: true, force: true }));
  const kvaiRoot = path.join(root, 'dung-video');
  await fs.promises.mkdir(path.join(kvaiRoot, 'dna', 'thuong-mai'), { recursive: true });
  await fs.promises.writeFile(path.join(kvaiRoot, 'dna', 'thuong-mai', 'current.txt'), 'v1');
  const { realProbe = false, ...overrides } = options;
  const service = createXuongService({ root, kvaiRoot, ...(!realProbe ? { probeVideo: async () => ({ video: true, audio: true, duration: 1 }) } : {}), freeBytes: async () => 100_000_000_000, startRunner: async () => ({ chay: 'bat' }), ...overrides });
  const server = http.createServer((req, res) => void handleXuongRequest(req, res, { service }));
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise((resolve) => server.close(resolve)));
  return { root, kvaiRoot, service, port: server.address().port };
}

async function postUpload(port, name, bytes = Buffer.from('fixture'), query = '&phong_cach=thuong-mai') {
  return await new Promise((resolve, reject) => {
    const req = http.request({ host: '127.0.0.1', port, path: `/api/xuong/tai-len?ten=${encodeURIComponent(name)}${query}`, method: 'POST', headers: { 'content-type': 'application/octet-stream', 'content-length': bytes.length } }, (res) => {
      const chunks = []; res.on('data', (chunk) => chunks.push(chunk)); res.on('end', () => resolve({ status: res.statusCode, body: JSON.parse(Buffer.concat(chunks).toString()) }));
    });
    req.on('error', reject); req.end(bytes);
  });
}

async function postJson(port, route, body) {
  return await new Promise((resolve, reject) => {
    const req = http.request({ host: '127.0.0.1', port, path: route, method: 'POST', headers: { 'content-type': 'application/json', 'content-length': Buffer.byteLength(JSON.stringify(body)) } }, (res) => {
      const chunks = []; res.on('data', (chunk) => chunks.push(chunk)); res.on('end', () => resolve({ status: res.statusCode, body: JSON.parse(Buffer.concat(chunks).toString()) }));
    });
    req.on('error', reject); req.end(JSON.stringify(body));
  });
}

test('slugXuong giữ luật KVAI, chặn tên thiết bị Windows và rút gọn 60 ký tự', () => {
  assert.equal(slugXuong('Đầm nữ 01'), 'dam-nu-01');
  assert.equal(slugXuong('CON'), 'video-con');
  assert.equal(slugXuong('a'.repeat(80)).length, 60);
  assert.equal(slugXuong('...'), 'video');
});

test('upload ghi video và sidecar vào thư mục tạm với style và tên gốc', async (t) => {
  const { port, kvaiRoot } = await fixture(t);
  const result = await postUpload(port, 'Đầm nữ.MP4', Buffer.from('video'), '&phong_cach=thuong-mai');
  assert.equal(result.status, 200);
  assert.equal(result.body.ok, true);
  assert.equal(result.body.slug, 'dam-nu');
  const video = path.join(kvaiRoot, 'dau-vao', 'tu-dong', 'dam-nu.mp4');
  assert.equal(await fs.promises.readFile(video, 'utf8'), 'video');
  assert.deepEqual(JSON.parse(await fs.promises.readFile(`${video}.kvai.json`, 'utf8')), { version: 1, phong_cach: 'thuong-mai', ten_goc: 'Đầm nữ.MP4' });
  assert.equal((await fs.promises.readdir(path.dirname(video))).some((name) => name.endsWith('.xuong-part')), false);
});

test('upload cùng tên đồng thời không ghi đè; lỗi probe dọn tệp tạm', async (t) => {
  const { port, kvaiRoot } = await fixture(t);
  const [a, b] = await Promise.all([postUpload(port, 'clip.mp4', Buffer.from('one')), postUpload(port, 'clip.mp4', Buffer.from('two'))]);
  assert.equal(a.status, 200); assert.equal(b.status, 200);
  assert.notEqual(a.body.slug, b.body.slug);
  const files = await fs.promises.readdir(path.join(kvaiRoot, 'dau-vao', 'tu-dong'));
  assert.equal(files.filter((x) => x.endsWith('.mp4')).length, 2);
  const bad = await fixture(t, { probeVideo: async () => ({ video: false, audio: false, duration: 0 }) });
  const rejected = await postUpload(bad.port, 'bad.mp4');
  assert.equal(rejected.status, 400);
  assert.equal(rejected.body.output, 'Tệp này không phải video đọc được.');
  const badDir = path.join(bad.kvaiRoot, 'dau-vao', 'tu-dong');
  assert.deepEqual(await fs.promises.readdir(badDir).catch(() => []), []);
});

test('ID việc mới khớp Python và việc đang chạy mất heartbeat được báo bị ngắt', async (t) => {
  const { kvaiRoot, service } = await fixture(t);
  const inbox = path.join(kvaiRoot, 'dau-vao', 'tu-dong');
  await fs.promises.mkdir(inbox, { recursive: true });
  const file = path.join(inbox, 'clip.mp4'); await fs.promises.writeFile(file, 'sample');
  const st = await fs.promises.stat(file, { bigint: true });
  const expected = (await import('node:crypto')).default.createHash('sha1').update(`clip.mp4|${st.size}|${st.mtimeNs}`).digest('hex').slice(0, 12);
  const state = await service.getJobs();
  assert.equal(state.viec[0].id, expected);
  const storeDir = service.storeDir;
  await fs.promises.mkdir(storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [{ id: expected, nguon: 'clip.mp4', slug: 'clip', trang_thai: 'dang-dung', phong_cach: 'thuong-mai', tao_luc: new Date().toISOString() }] }));
  const recovered = await service.getJobs();
  assert.equal(recovered.viec[0].tinh_trang, 'bi-ngat');
  assert.equal(recovered.viec[0].nhom, 'loi');
  assert.equal(recovered.viec[0].dung_duoc, false);
});

test('upload rejects unsupported type and insufficient space before writing', async (t) => {
  const fixtureA = await fixture(t);
  const unsupported = await postUpload(fixtureA.port, 'clip.avi');
  assert.equal(unsupported.status, 400);
  const fixtureB = await fixture(t, { freeBytes: async () => 1 });
  const full = await postUpload(fixtureB.port, 'clip.mp4');
  assert.equal(full.status, 507);
  assert.match(full.body.output, /hết chỗ/);
  assert.deepEqual(await fs.promises.readdir(path.join(fixtureB.kvaiRoot, 'dau-vao', 'tu-dong')).catch(() => []), []);
});

test('GET video supports Range and rejects directory traversal', async (t) => {
  const { port, kvaiRoot } = await fixture(t);
  const dir = path.join(kvaiRoot, 'thanh-pham', 'demo', 'goi-dang');
  await fs.promises.mkdir(dir, { recursive: true });
  await fs.promises.writeFile(path.join(dir, 'video-9x16.mp4'), '0123456789');
  const range = await new Promise((resolve, reject) => {
    http.get({ host: '127.0.0.1', port, path: '/api/xuong/video?slug=demo', headers: { range: 'bytes=2-5' } }, (res) => {
      const chunks = []; res.on('data', (x) => chunks.push(x)); res.on('end', () => resolve({ status: res.statusCode, body: Buffer.concat(chunks).toString(), headers: res.headers }));
    }).on('error', reject);
  });
  assert.equal(range.status, 206); assert.equal(range.body, '2345');
  const traversal = await new Promise((resolve, reject) => http.get({ host: '127.0.0.1', port, path: '/api/xuong/video?slug=..%2fsecrets' }, (res) => { res.resume(); res.on('end', () => resolve(res.statusCode)); }).on('error', reject));
  assert.equal(traversal, 400);
});

test('upload accepts a one-second FFmpeg video and rejects one without audio', async (t) => {
  const env = await fixture(t, { realProbe: true });
  const work = path.join(env.root, 'fixtures'); await fs.promises.mkdir(work, { recursive: true });
  const withAudio = path.join(work, 'voice.mp4');
  const silent = path.join(work, 'silent.mp4');
  try {
    execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=64x64:d=1', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', withAudio], { windowsHide: true });
    execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=c=black:s=64x64:d=1', '-t', '1', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', silent], { windowsHide: true });
  } catch (e) { t.skip(`FFmpeg không sẵn sàng cho fixture tổng hợp: ${e.message}`); return; }
  const accepted = await postUpload(env.port, 'voice.mp4', await fs.promises.readFile(withAudio));
  assert.equal(accepted.status, 200);
  const noAudio = await postUpload(env.port, 'silent.mp4', await fs.promises.readFile(silent));
  assert.equal(noAudio.status, 400);
  assert.equal(noAudio.body.output, 'Video không có tiếng nói nên không dựng được.');
});

test('disconnect during upload leaves no partial file or sidecar', async (t) => {
  const { port, kvaiRoot } = await fixture(t);
  await new Promise((resolve) => {
    const req = http.request({ host: '127.0.0.1', port, path: '/api/xuong/tai-len?ten=interrupted.mp4&phong_cach=thuong-mai', method: 'POST', headers: { 'content-type': 'application/octet-stream', 'content-length': 10_000_000 } });
    req.on('error', resolve); req.write(Buffer.alloc(1024)); req.destroy();
  });
  await new Promise((resolve) => setTimeout(resolve, 50));
  const dir = path.join(kvaiRoot, 'dau-vao', 'tu-dong');
  assert.deepEqual(await fs.promises.readdir(dir).catch(() => []), []);
});

test('runner filters secret-looking environment variables and stops after three retries without progress', async (t) => {
  const envBefore = process.env.DASHBOARD_KHONG_CHAY_KVAI;
  delete process.env.DASHBOARD_KHONG_CHAY_KVAI;
  t.after(() => { if (envBefore === undefined) delete process.env.DASHBOARD_KHONG_CHAY_KVAI; else process.env.DASHBOARD_KHONG_CHAY_KVAI = envBefore; });
  process.env.XUONG_TEST_SECRET = 'must-not-pass';
  t.after(() => { delete process.env.XUONG_TEST_SECRET; });
  const root = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'gd5-runner-'));
  t.after(() => fs.promises.rm(root, { recursive: true, force: true }));
  const kvaiRoot = path.join(root, 'dung-video');
  const py = path.join(kvaiRoot, '.venv', 'Scripts', 'python.exe');
  await fs.promises.mkdir(path.dirname(py), { recursive: true }); await fs.promises.writeFile(py, 'fixture');
  await fs.promises.mkdir(path.join(kvaiRoot, 'dau-vao', 'tu-dong'), { recursive: true });
  await fs.promises.writeFile(path.join(kvaiRoot, 'dau-vao', 'tu-dong', 'queued.mp4'), 'x');
  const children = []; const envSeen = [];
  const service = createXuongService({ root, kvaiRoot, spawnProcess: (_file, _args, options) => { envSeen.push(options.env); const child = new EventEmitter(); child.pid = 12345; child.unref = () => {}; children.push(child); return child; } });
  await service.start();
  assert.equal(envSeen[0].PYTHONUTF8, '1'); assert.equal(envSeen[0].XUONG_TEST_SECRET, undefined);
  for (let i = 0; i < 3; i++) {
    assert.ok(children[i], `Chưa khởi động lại lượt ${i + 1}: ${JSON.stringify(await service.getJobs())}`);
    children[i].emit('exit', 1);
    const deadline = Date.now() + 2000;
    while (Date.now() < deadline) {
      if (i < 2 ? children.length > i + 1 : /đã dừng nhiều lần/.test((await service.getJobs()).loi || '')) break;
      await new Promise((resolve) => setTimeout(resolve, 40));
    }
  }
  assert.equal(children.length, 3);
  assert.match((await service.getJobs()).loi, /đã dừng nhiều lần/);
});

test('GET choices reads approved styles, sample availability and product scenes', async (t) => {
  const { kvaiRoot, service } = await fixture(t);
  await fs.promises.mkdir(path.join(kvaiRoot, 'dna', 'dien-anh'), { recursive: true });
  await fs.promises.writeFile(path.join(kvaiRoot, 'dna', 'dien-anh', 'current.txt'), 'v1');
  await fs.promises.mkdir(path.join(kvaiRoot, 'kho-canh', 'vi-nu'), { recursive: true });
  await fs.promises.writeFile(path.join(kvaiRoot, 'kho-canh', 'vi-nu', 'danh-muc.json'), JSON.stringify({ scenes: [{ id: 'a' }, { id: 'b' }] }));
  await fs.promises.mkdir(path.join(kvaiRoot, 'mau-dang'), { recursive: true });
  await fs.promises.writeFile(path.join(kvaiRoot, 'mau-dang', 'san-pham.toml'), '[vi-nu]\nten = "Ví nữ"\n');
  await fs.promises.writeFile(path.join(kvaiRoot, 'kvai.toml'), '[tu_dong]\nphong_cach = "dien-anh"\n');
  const result = await service.choices();
  assert.equal(result.phong_cach.find((x) => x.ma === 'dien-anh').mac_dinh, true);
  assert.deepEqual(result.san_pham, [{ ma: 'vi-nu', ten: 'Ví nữ', so_canh: 2 }]);
  assert.match(result.ghi_chu_san_pham, /chưa tự chèn cảnh/);
});

test('corrupt job book is reported without replacement; warnings and groups are translated', async (t) => {
  const { service, kvaiRoot } = await fixture(t);
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  const book = path.join(service.storeDir, 'so-viec.json');
  await fs.promises.writeFile(book, 'broken');
  assert.match((await service.getJobs()).loi, /Sổ việc bị hỏng/);
  assert.equal(await fs.promises.readFile(book, 'utf8'), 'broken');
  await fs.promises.writeFile(book, JSON.stringify({ version: 1, viec: [
    { id: '1', slug: 'active', nguon: 'active.mp4', trang_thai: 'dang-dung', buoc: 'dung', tao_luc: '2026-12-16T10:00:00Z' },
    { id: '2', slug: 'wait', nguon: 'wait.mp4', trang_thai: 'cho', tao_luc: '2026-12-16T09:00:00Z', canh_bao: ['Bản tự động: chưa qua biên tập'] },
    { id: '3', slug: 'bad', nguon: 'bad.mp4', trang_thai: 'loi', tao_luc: '2026-12-16T11:00:00Z' }
  ] }));
  await fs.promises.writeFile(path.join(service.storeDir, 'nhip.json'), JSON.stringify({ pid: process.pid, luc: new Date().toISOString(), ma: '' }));
  const state = await service.getJobs();
  assert.deepEqual(state.viec.map((x) => x.id), ['1', '2', '3']);
  assert.equal(state.viec[0].nhom, 'dang-lam');
  assert.deepEqual(state.viec[1].canh_bao, ['Máy tự dựng, chưa sửa chữ nghe sai.']);
  assert.equal(state.viec[2].chay_lai_duoc, true);
});

test('upload sanitizes traversal and reserved Windows filename before saving', async (t) => {
  const { port, kvaiRoot } = await fixture(t);
  const result = await postUpload(port, '../CON.mp4');
  assert.equal(result.status, 200);
  assert.equal(result.body.slug, 'video-con');
  assert.equal(await fs.promises.readFile(path.join(kvaiRoot, 'dau-vao', 'tu-dong', 'video-con.mp4'), 'utf8'), 'fixture');
});

test('stop and retry APIs only act when heartbeat ownership and job state match', async (t) => {
  const stops = [];
  const { port, service } = await fixture(t, { stopRunner: async (pid) => stops.push(pid) });
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  const book = path.join(service.storeDir, 'so-viec.json');
  await fs.promises.writeFile(book, JSON.stringify({ version: 1, viec: [
    { id: 'aaaaaaaaaaaa', nguon: 'stopped.mp4', slug: 'stopped', trang_thai: 'dang-dung', buoc: 'dung' },
    { id: 'bbbbbbbbbbbb', nguon: 'missing.mp4', slug: 'retry', trang_thai: 'bi-ngat' }
  ] }));
  const beat = { pid: process.pid, luc: new Date().toISOString(), ma: 'node-owned' };
  await fs.promises.writeFile(path.join(service.storeDir, 'nhip.json'), JSON.stringify(beat));
  await fs.promises.writeFile(path.join(service.storeDir, 'xuong-chay.json'), JSON.stringify({ ma: 'other-window' }));
  const denied = await postJson(port, '/api/xuong/dung', { id: 'aaaaaaaaaaaa' });
  assert.equal(denied.status, 409); assert.deepEqual(stops, []);
  await fs.promises.writeFile(path.join(service.storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [{ id: 'aaaaaaaaaaaa', nguon: 'stopped.mp4', slug: 'stopped', trang_thai: 'dang-dung', buoc: 'dung' }, { id: 'bbbbbbbbbbbb', nguon: 'missing.mp4', slug: 'retry', trang_thai: 'bi-ngat' }] }));
  const retried = await postJson(port, '/api/xuong/lai', { id: 'bbbbbbbbbbbb' });
  assert.equal(retried.status, 200);
  assert.equal((await fs.promises.readdir(path.join(service.storeDir, 'lenh'))).length, 1);
  await fs.promises.writeFile(path.join(service.storeDir, 'xuong-chay.json'), JSON.stringify({ ma: 'node-owned' }));
  const stopped = await postJson(port, '/api/xuong/dung', { id: 'aaaaaaaaaaaa' });
  assert.equal(stopped.status, 200); assert.deepEqual(stops, [process.pid]);
});
