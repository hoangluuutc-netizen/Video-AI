import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import http from 'node:http';
import { execFileSync } from 'node:child_process';
import { EventEmitter } from 'node:events';
import { spawn } from 'node:child_process';
import { createXuongService, handleXuongRequest, slugXuong, spawnHidden } from '../lib/xuong.mjs';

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

test('upload chỉ ghi cho_sua vào sidecar khi được yêu cầu', async (t) => {
  const { port, kvaiRoot } = await fixture(t);
  await postUpload(port, 'edit.mp4', Buffer.from('video'), '&phong_cach=thuong-mai&cho_sua=1');
  const sidecar = JSON.parse(await fs.promises.readFile(path.join(kvaiRoot, 'dau-vao', 'tu-dong', 'edit.mp4.kvai.json'), 'utf8'));
  assert.equal(sidecar.cho_sua, true);
  await postUpload(port, 'legacy.mp4', Buffer.from('video'));
  const legacy = JSON.parse(await fs.promises.readFile(path.join(kvaiRoot, 'dau-vao', 'tu-dong', 'legacy.mp4.kvai.json'), 'utf8'));
  assert.deepEqual(legacy, { version: 1, phong_cach: 'thuong-mai', ten_goc: 'legacy.mp4' });
});

test('editor APIs preview read-only, persist edits, queue rerender, and stream source ranges', async (t) => {
  const calls = [];
  const { port, kvaiRoot, service } = await fixture(t, { runEditor: async (...args) => { calls.push(args); return { ok: true, cum: [] }; } });
  const slug = 'clip'; const folder = path.join(kvaiRoot, 'thanh-pham', slug); const work = path.join(folder, 'work');
  await fs.promises.mkdir(work, { recursive: true });
  for (const file of ['edit_plan.json', 'transcript.json', 'source.mp4']) await fs.promises.writeFile(path.join(work, file), file === 'source.mp4' ? 'abcdef' : '{}');
  await fs.promises.mkdir(service.inbox, { recursive: true }); await fs.promises.writeFile(path.join(service.inbox, 'clip.mp4'), 'original');
  await fs.promises.writeFile(path.join(folder, `${slug}__thuong-mai.mp4`), 'old');
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(service.storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [{ id: 'a'.repeat(12), slug, nguon: 'clip.mp4', phong_cach: 'thuong-mai', trang_thai: 'can-xem' }] }));
  const status = (await service.getJobs()).viec.find((item) => item.id === 'a'.repeat(12));
  assert.equal(status.sua_duoc, true); assert.equal(status.dung_lai_duoc, true); assert.equal(status.cho_dung, 0);
  const preview = await fetch(`http://127.0.0.1:${port}/api/xuong/sua-chu?id=${'a'.repeat(12)}`);
  assert.equal(preview.status, 200); assert.equal((await preview.json()).ok, true);
  assert.equal(calls[0][0], 'xem');
  assert.equal((await fs.promises.readdir(path.join(service.storeDir, 'lenh')).catch(() => [])).length, 0);
  const saved = await postJson(port, '/api/xuong/sua-chu', { id: 'a'.repeat(12), phien_ban: 'hash', doi: [], so_dung: [], dong_y_go: false, dung_lai: false });
  assert.equal(saved.status, 200); assert.equal(calls[1][0], 'luu');
  const rerender = await postJson(port, '/api/xuong/dung-lai', { id: 'a'.repeat(12) });
  assert.equal(rerender.status, 200);
  const commandDir = path.join(service.storeDir, 'lenh');
  assert.equal(JSON.parse(await fs.promises.readFile(path.join(commandDir, (await fs.promises.readdir(commandDir))[0]), 'utf8')).loai, 'dung-lai');
  const range = await fetch(`http://127.0.0.1:${port}/api/xuong/nguon?slug=${slug}`, { headers: { Range: 'bytes=1-3' } });
  assert.equal(range.status, 206); assert.equal(await range.text(), 'bcd');
  const escaped = await fetch(`http://127.0.0.1:${port}/api/xuong/nguon?slug=..%2Foutside`);
  assert.equal(escaped.status, 400);
});

test('editor APIs report disabled runner in Vietnamese without invoking Python', async (t) => {
  const prev = process.env.DASHBOARD_KHONG_CHAY_KVAI; process.env.DASHBOARD_KHONG_CHAY_KVAI = '1';
  t.after(() => { if (prev === undefined) delete process.env.DASHBOARD_KHONG_CHAY_KVAI; else process.env.DASHBOARD_KHONG_CHAY_KVAI = prev; });
  let calls = 0;
  const { port, service } = await fixture(t, { runEditor: async () => { calls++; return { ok: true }; } });
  const result = await postJson(port, '/api/xuong/sua-chu', { id: 'a'.repeat(12) });
  assert.equal(result.status, 503); assert.match(result.body.output, /tắt/); assert.equal(calls, 0);
});

test('rerender queue is reported as queued and malformed edit count becomes zero', async (t) => {
  const { service, kvaiRoot } = await fixture(t);
  const folder = path.join(kvaiRoot, 'thanh-pham', 'clip', 'work');
  await fs.promises.mkdir(folder, { recursive: true });
  await fs.promises.writeFile(path.join(folder, 'sua-chu.json'), JSON.stringify({ cho_dung: 'sai' }));
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(service.storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [
    { id: 'queued', slug: 'clip', nguon: 'clip.mp4', phong_cach: 'thuong-mai', trang_thai: 'cho-dung-lai' }
  ] }));
  const state = await service.getJobs();
  assert.equal(state.viec[0].tinh_trang, 'cho');
  assert.equal(state.viec[0].cho_dung, 0);
  assert.equal(state.cho_chay, true);
});

test('rerender requires the dropped original source and missing source API is localized', async (t) => {
  const { port, service, kvaiRoot } = await fixture(t);
  const work = path.join(kvaiRoot, 'thanh-pham', 'clip', 'work');
  await fs.promises.mkdir(work, { recursive: true });
  for (const name of ['edit_plan.json', 'transcript.json', 'source.mp4']) await fs.promises.writeFile(path.join(work, name), '{}');
  await fs.promises.mkdir(path.dirname(path.join(kvaiRoot, 'thanh-pham', 'clip', 'clip__thuong-mai.mp4')), { recursive: true });
  await fs.promises.writeFile(path.join(kvaiRoot, 'thanh-pham', 'clip', 'clip__thuong-mai.mp4'), 'rendered');
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(service.storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [
    { id: 'source', slug: 'clip', nguon: 'clip.mp4', phong_cach: 'thuong-mai', trang_thai: 'can-xem' }
  ] }));
  assert.equal((await service.getJobs()).viec[0].dung_lai_duoc, false);
  await fs.promises.rm(path.join(work, 'source.mp4'));
  const response = await fetch(`http://127.0.0.1:${port}/api/xuong/nguon?slug=clip`);
  assert.equal(response.status, 404);
  assert.equal((await response.json()).output, 'Không tìm thấy video nguồn.');
});

test('editor rejects reads and saves while a render is active', async (t) => {
  const { port, service, kvaiRoot } = await fixture(t, { runEditor: async () => ({ ok: true }) });
  const work = path.join(kvaiRoot, 'thanh-pham', 'clip', 'work'); await fs.promises.mkdir(work, { recursive: true });
  for (const name of ['edit_plan.json', 'transcript.json', 'source.mp4']) await fs.promises.writeFile(path.join(work, name), '{}');
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(service.storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [
    { id: 'busy', slug: 'clip', nguon: 'clip.mp4', phong_cach: 'thuong-mai', trang_thai: 'dang-dung' }
  ] }));
  const heartbeat = { ma: 'owner', pid: process.pid, luc: new Date().toISOString() };
  await fs.promises.writeFile(path.join(service.storeDir, 'nhip.json'), JSON.stringify(heartbeat));
  await fs.promises.writeFile(path.join(service.storeDir, 'xuong-chay.json'), JSON.stringify(heartbeat));
  const preview = await fetch(`http://127.0.0.1:${port}/api/xuong/sua-chu?id=busy`);
  assert.equal(preview.status, 409); assert.equal((await preview.json()).output, 'Video đang được dựng. Đợi xong rồi sửa tiếp.');
  const save = await postJson(port, '/api/xuong/sua-chu', { id: 'busy', phien_ban: 'h', doi: [], so_dung: [] });
  assert.equal(save.status, 409); assert.equal(save.body.output, 'Video đang được dựng. Đợi xong rồi sửa tiếp.');
});

test('save succeeds when rerender is unavailable and explains why it was not queued', async (t) => {
  const { port, service, kvaiRoot } = await fixture(t, { runEditor: async () => ({ ok: true }) });
  const work = path.join(kvaiRoot, 'thanh-pham', 'clip', 'work'); await fs.promises.mkdir(work, { recursive: true });
  for (const name of ['edit_plan.json', 'transcript.json', 'source.mp4']) await fs.promises.writeFile(path.join(work, name), '{}');
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(service.storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [
    { id: 'edit', slug: 'clip', nguon: 'clip.mp4', phong_cach: 'thuong-mai', trang_thai: 'can-xem' }
  ] }));
  const response = await postJson(port, '/api/xuong/sua-chu', { id: 'edit', phien_ban: 'h', doi: [], so_dung: [], dung_lai: true });
  assert.equal(response.status, 200);
  assert.match(response.body.thong_diep, /chưa sẵn sàng để dựng lại/);
  assert.equal((await fs.promises.readdir(path.join(service.storeDir, 'lenh')).catch(() => [])).length, 0);
});

test('editor routes serialize work per slug and cap POST bodies at 1 MB', async (t) => {
  let enter; let release;
  const entered = new Promise((resolve) => { enter = resolve; });
  const gate = new Promise((resolve) => { release = resolve; });
  const { port, kvaiRoot, service } = await fixture(t, { runEditor: async () => { enter(); await gate; return { ok: true }; } });
  const work = path.join(kvaiRoot, 'thanh-pham', 'clip', 'work'); await fs.promises.mkdir(work, { recursive: true });
  for (const name of ['edit_plan.json', 'transcript.json', 'source.mp4']) await fs.promises.writeFile(path.join(work, name), '{}');
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(service.storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [{ id: 'b'.repeat(12), slug: 'clip', nguon: 'clip.mp4', phong_cach: 'thuong-mai', trang_thai: 'can-xem' }] }));
  const first = fetch(`http://127.0.0.1:${port}/api/xuong/sua-chu?id=${'b'.repeat(12)}`);
  await entered;
  const competing = await fetch(`http://127.0.0.1:${port}/api/xuong/sua-chu?id=${'b'.repeat(12)}`);
  assert.equal(competing.status, 409); assert.match((await competing.json()).output, /Đang lưu/);
  release(); assert.equal((await first).status, 200);
  const oversized = await postJson(port, '/api/xuong/sua-chu', { id: 'x', value: 'a'.repeat(1024 * 1024) });
  assert.equal(oversized.status, 413);
});

test('editor save maps confirmation, stale and invalid replies to the documented HTTP codes', async (t) => {
  let reply = { ok: false, loai: 'can-xac-nhan', so: [], go: [] };
  const { port, service, kvaiRoot } = await fixture(t, { runEditor: async (_action) => reply });
  const work = path.join(kvaiRoot, 'thanh-pham', 'clip', 'work'); await fs.promises.mkdir(work, { recursive: true });
  for (const name of ['edit_plan.json', 'transcript.json', 'source.mp4']) await fs.promises.writeFile(path.join(work, name), '{}');
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(service.storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [{ id: 'c'.repeat(12), slug: 'clip', trang_thai: 'can-xem' }] }));
  const body = { id: 'c'.repeat(12), phien_ban: 'h', doi: [], so_dung: [], dong_y_go: false };
  let response = await postJson(port, '/api/xuong/sua-chu', body);
  assert.equal(response.status, 409); assert.equal(response.body.loai, 'can-xac-nhan');
  reply = { ok: false, loai: 'da-doi', thong_diep: 'Nội dung vừa được sửa.' };
  response = await postJson(port, '/api/xuong/sua-chu', body);
  assert.equal(response.status, 409); assert.equal(response.body.loai, 'da-doi');
  reply = { ok: false, loai: 'khong-hop-le', loi: [] };
  response = await postJson(port, '/api/xuong/sua-chu', body);
  assert.equal(response.status, 400); assert.equal(response.body.loai, 'khong-hop-le');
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

test('runner uses one real child for close starts, writes its code to log and resumes queued work on exit', async (t) => {
  const prev = process.env.DASHBOARD_KHONG_CHAY_KVAI; delete process.env.DASHBOARD_KHONG_CHAY_KVAI;
  t.after(() => { if (prev === undefined) delete process.env.DASHBOARD_KHONG_CHAY_KVAI; else process.env.DASHBOARD_KHONG_CHAY_KVAI = prev; });
  const root = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'gd5-real-runner-'));
  t.after(() => fs.promises.rm(root, { recursive: true, force: true }));
  const kvaiRoot = path.join(root, 'dung-video');
  const fakePython = path.join(kvaiRoot, '.venv', 'Scripts', 'python.exe');
  await fs.promises.mkdir(path.dirname(fakePython), { recursive: true }); await fs.promises.writeFile(fakePython, 'fake runner marker');
  let spawns = 0; const children = [];
  const childScript = "process.stdout.write('runner ' + process.env.KVAI_XUONG + '\\n'); setTimeout(() => process.exit(0), 700)";
  const service = createXuongService({ root, kvaiRoot, spawnProcess: (_file, args, options) => { spawns++; const child = spawn(process.execPath, ['-e', childScript], options); children.push(child); return child; } });
  const first = await service.start(); const second = await service.start();
  assert.equal(first.pid, second.pid); assert.equal(spawns, 1);
  const owner = JSON.parse(await fs.promises.readFile(path.join(service.storeDir, 'xuong-chay.json'), 'utf8'));
  assert.match(owner.ma, /^[a-f0-9]{32}$/);
  const logPath = path.join(service.storeDir, 'xuong.log');
  const deadline = Date.now() + 4000;
  while (Date.now() < deadline && !(await fs.promises.readFile(logPath, 'utf8').catch(() => '')).includes(owner.ma)) await new Promise((resolve) => setTimeout(resolve, 25));
  assert.match(await fs.promises.readFile(logPath, 'utf8'), new RegExp(owner.ma));
  await fs.promises.mkdir(service.inbox, { recursive: true }); await fs.promises.writeFile(path.join(service.inbox, 'queued.mp4'), 'queued');
  while (Date.now() < deadline && spawns < 2) await new Promise((resolve) => setTimeout(resolve, 30));
  assert.equal(spawns, 2, 'tiến trình mới tiếp tục hàng chờ sau khi tiến trình trước thoát');
  await fs.promises.rm(path.join(service.inbox, 'queued.mp4'), { force: true });
  await Promise.all(children.map((child) => child.exitCode === null ? new Promise((resolve) => child.once('exit', resolve)) : Promise.resolve()));
  const lines = (await fs.promises.readFile(logPath, 'utf8')).trim().split(/\r?\n/);
  assert.equal(lines.filter((line) => line === `runner ${owner.ma}`).length, 2, 'mã chủ được giữ nguyên qua lượt khởi động lại');
});

test('a restarted dashboard resumes queued work after the lock owner stops', async (t) => {
  const prev = process.env.DASHBOARD_KHONG_CHAY_KVAI; delete process.env.DASHBOARD_KHONG_CHAY_KVAI;
  t.after(() => { if (prev === undefined) delete process.env.DASHBOARD_KHONG_CHAY_KVAI; else process.env.DASHBOARD_KHONG_CHAY_KVAI = prev; });
  const root = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'gd5-resume-real-'));
  t.after(() => fs.promises.rm(root, { recursive: true, force: true }));
  const kvaiRoot = path.join(root, 'dung-video');
  const py = path.join(kvaiRoot, '.venv', 'Scripts', 'python.exe');
  await fs.promises.mkdir(path.dirname(py), { recursive: true }); await fs.promises.writeFile(py, 'fake runner marker');
  const storeDir = path.join(root, 'dung-video', 'thanh-pham', '_tu-dong');
  await fs.promises.mkdir(storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [
    { id: 'running', slug: 'running', nguon: 'running.mp4', trang_thai: 'dang-dung', buoc: 'dung', phong_cach: 'thuong-mai', tao_luc: '2026-01-01T00:00:00Z' },
    ...['one', 'two'].map((slug) => ({ id: slug, slug, nguon: `${slug}.mp4`, trang_thai: 'cho', phong_cach: 'thuong-mai', tao_luc: '2026-01-01T00:00:01Z' }))
  ] }));
  let foreignLock = true; let launches = 0; const ownChildren = [];
  const serviceOptions = {
    root, kvaiRoot,
    spawnProcess: (_file, args, options) => {
      launches++;
      const script = `if (${JSON.stringify(launches)} === 1 && ${JSON.stringify(foreignLock)}) process.exit(1); process.stdout.write('started\\n'); setTimeout(() => process.exit(0), 1200)`;
      const child = spawn(process.execPath, ['-e', script], options); ownChildren.push(child); return child;
    }
  };
  t.after(() => { for (const child of ownChildren) if (child.exitCode === null) child.kill(); });
  const firstService = createXuongService(serviceOptions);
  const ownerCode = '0123456789abcdef0123456789abcdef';
  await fs.promises.writeFile(path.join(storeDir, 'xuong-chay.json'), JSON.stringify({ ma: ownerCode }));
  await fs.promises.writeFile(path.join(storeDir, 'nhip.json'), JSON.stringify({ pid: process.pid, luc: new Date().toISOString(), ma: ownerCode }));
  await firstService.start();
  const firstFailed = Date.now() + 3000;
  while (Date.now() < firstFailed && ownChildren.length < 1) await new Promise((resolve) => setTimeout(resolve, 20));
  while (Date.now() < firstFailed && ownChildren[0]?.exitCode === null) await new Promise((resolve) => setTimeout(resolve, 20));
  assert.equal(ownChildren[0]?.exitCode, 1, 'tiến trình mới ban đầu thoát vì khóa giả còn chủ');
  const stopService = createXuongService({ ...serviceOptions, stopRunner: async () => {
    foreignLock = false;
  } });
  const server = http.createServer((req, res) => void handleXuongRequest(req, res, { service: stopService }));
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise((resolve) => { server.closeAllConnections?.(); server.close(resolve); }));
  const stopped = await Promise.race([
    postJson(server.address().port, '/api/xuong/dung', { id: 'running' }),
    new Promise((_, reject) => setTimeout(() => reject(new Error('POST /dung không trả lời trong 4 giây')), 4000))
  ]);
  assert.equal(stopped.status, 200);
  const deadline = Date.now() + 15_000;
  while (Date.now() < deadline && launches < 2) await new Promise((resolve) => setTimeout(resolve, 30));
  assert.equal(launches, 2, 'máy dựng phải được mở lại đúng một lần');
  await Promise.all(ownChildren.map((child) => child.exitCode === null ? new Promise((resolve) => child.once('exit', resolve)) : Promise.resolve()));
});

test('runner retries queued work when a foreign lock owner exits after the first runner', async (t) => {
  const prev = process.env.DASHBOARD_KHONG_CHAY_KVAI; delete process.env.DASHBOARD_KHONG_CHAY_KVAI;
  t.after(() => { if (prev === undefined) delete process.env.DASHBOARD_KHONG_CHAY_KVAI; else process.env.DASHBOARD_KHONG_CHAY_KVAI = prev; });
  const root = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'gd5-owner-exit-'));
  t.after(() => fs.promises.rm(root, { recursive: true, force: true }));
  const kvaiRoot = path.join(root, 'dung-video');
  const py = path.join(kvaiRoot, '.venv', 'Scripts', 'python.exe');
  await fs.promises.mkdir(path.dirname(py), { recursive: true }); await fs.promises.writeFile(py, 'fake runner marker');
  const storeDir = path.join(root, 'dung-video', 'thanh-pham', '_tu-dong');
  await fs.promises.mkdir(storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [{ id: 'queued', slug: 'queued', nguon: 'queued.mp4', trang_thai: 'cho', phong_cach: 'thuong-mai' }] }));
  const lockOwner = spawn(process.execPath, ['-e', "setTimeout(() => process.exit(0), 1800)"], { stdio: 'ignore', windowsHide: true });
  const ownerCode = 'abcdef0123456789abcdef0123456789';
  await fs.promises.writeFile(path.join(storeDir, 'xuong-chay.json'), JSON.stringify({ ma: ownerCode }));
  await fs.promises.writeFile(path.join(storeDir, 'nhip.json'), JSON.stringify({ pid: lockOwner.pid, luc: new Date().toISOString(), ma: ownerCode }));
  let launches = 0; const children = [];
  const service = createXuongService({ root, kvaiRoot, spawnProcess: (_file, _args, options) => {
    launches++;
    const script = launches === 1 ? 'process.exit(1)' : "setTimeout(() => process.exit(0), 900)";
    const child = spawn(process.execPath, ['-e', script], options); children.push(child); return child;
  } });
  await service.start(); // Explicit user request arms the queue monitor.
  const exitDeadline = Date.now() + 3000;
  while (Date.now() < exitDeadline && children[0]?.exitCode === null) await new Promise((resolve) => setTimeout(resolve, 20));
  assert.equal(children[0]?.exitCode, 1);
  if (lockOwner.exitCode === null) await new Promise((resolve) => lockOwner.once('exit', resolve));
  const deadline = Date.now() + 15_000;
  while (Date.now() < deadline && launches < 2) await new Promise((resolve) => setTimeout(resolve, 30));
  assert.equal(launches, 2, 'hàng chờ được tiếp tục sau khi chủ khóa bên ngoài thoát');
  await Promise.all(children.map((child) => child.exitCode === null ? new Promise((resolve) => child.once('exit', resolve)) : Promise.resolve()));
});

test('queue monitor survives an unreadable job instead of crashing the dashboard', async (t) => {
  const prev = process.env.DASHBOARD_KHONG_CHAY_KVAI; delete process.env.DASHBOARD_KHONG_CHAY_KVAI;
  t.after(() => { if (prev === undefined) delete process.env.DASHBOARD_KHONG_CHAY_KVAI; else process.env.DASHBOARD_KHONG_CHAY_KVAI = prev; });
  const root = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'gd5-monitor-error-'));
  const children = [];
  t.after(async () => {
    await Promise.all(children.filter((child) => child.exitCode === null).map((child) => new Promise((resolve) => { child.once('exit', resolve); child.kill(); })));
    await fs.promises.rm(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  });
  const kvaiRoot = path.join(root, 'dung-video');
  const py = path.join(kvaiRoot, '.venv', 'Scripts', 'python.exe');
  await fs.promises.mkdir(path.dirname(py), { recursive: true }); await fs.promises.writeFile(py, 'fake runner marker');
  const storeDir = path.join(kvaiRoot, 'thanh-pham', '_tu-dong');
  await fs.promises.mkdir(storeDir, { recursive: true });
  const store = path.join(storeDir, 'so-viec.json');
  const job = (nguon) => JSON.stringify({ version: 1, viec: [{ id: 'queued', slug: 'queued', nguon, trang_thai: 'cho', phong_cach: 'thuong-mai' }] });
  await fs.promises.writeFile(store, job('queued.mp4'));
  const unhandled = []; const onUnhandled = (error) => unhandled.push(error);
  process.on('unhandledRejection', onUnhandled);
  t.after(() => process.off('unhandledRejection', onUnhandled));
  const service = createXuongService({ root, kvaiRoot, spawnProcess: (_file, _args, options) => {
    const child = spawn(process.execPath, ['-e', 'setTimeout(() => process.exit(0), 60000)'], options); children.push(child); return child;
  } });
  await service.start();
  await fs.promises.writeFile(store, job(5));
  await assert.rejects(service.getJobs());
  await new Promise((resolve) => setTimeout(resolve, 5600));
  assert.deepEqual(unhandled.map((e) => e.message), [], 'lỗi lúc kiểm hàng chờ không được làm sập Dashboard');
  await fs.promises.writeFile(store, job('queued.mp4'));
  assert.match((await service.getJobs()).loi, /Không kiểm tra được hàng chờ/);
});

test('hidden launcher keeps arguments, environment, log output and exit code', async (t) => {
  const dir = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'gd5 cửa sổ ẩn '));
  t.after(() => fs.promises.rm(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }));
  const script = path.join(dir, 'việc.cjs'); const log = path.join(dir, 'ra.log');
  await fs.promises.writeFile(script, "console.log(JSON.stringify([process.argv.slice(2), process.env.KVAI_XUONG, process.cwd()])); process.exit(3);");
  const fd = fs.openSync(log, 'a');
  const child = spawnHidden(process.execPath, [script, '--den-het', '--thu-muc', 'Kho thử "xưởng"'], { cwd: dir, env: { ...process.env, KVAI_XUONG: 'ma-chu' }, detached: true, windowsHide: true, stdio: ['ignore', fd, fd] });
  fs.closeSync(fd);
  const code = await new Promise((resolve, reject) => { child.once('exit', resolve); child.once('error', reject); });
  assert.equal(code, 3);
  assert.deepEqual(JSON.parse(await fs.promises.readFile(log, 'utf8')), [['--den-het', '--thu-muc', 'Kho thử "xưởng"'], 'ma-chu', dir]);
  if (process.platform === 'win32') assert.equal(child.spawnargs[1], '-e', 'trên Windows phải đi qua tiến trình trung gian');
  const missing = spawnHidden(path.join(dir, 'khong-co.exe'), [], { stdio: 'ignore', windowsHide: true });
  assert.notEqual(await new Promise((resolve) => { missing.once('exit', resolve); missing.once('error', () => resolve('loi')); }), 0);
});

test('stop trusts whether the runner is really gone, not the kill command exit code', async (t) => {
  const root = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'gd5-stop-race-'));
  const worker = spawn(process.execPath, ['-e', 'setInterval(() => {}, 1000)'], { stdio: 'ignore', windowsHide: true });
  t.after(async () => { worker.kill(); await fs.promises.rm(root, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }); });
  const storeDir = path.join(root, 'dung-video', 'thanh-pham', '_tu-dong');
  await fs.promises.mkdir(storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [{ id: 'running', slug: 'running', nguon: 'running.mp4', trang_thai: 'dang-dung', phong_cach: 'thuong-mai' }] }));
  await fs.promises.writeFile(path.join(storeDir, 'xuong-chay.json'), JSON.stringify({ ma: 'ma-chu' }));
  await fs.promises.writeFile(path.join(storeDir, 'nhip.json'), JSON.stringify({ pid: worker.pid, luc: new Date().toISOString(), ma: 'ma-chu' }));
  let really = false; let starts = 0;
  const service = createXuongService({ root, startRunner: async () => { starts++; return { chay: 'bat' }; }, stopRunner: async () => {
    if (really) { worker.kill(); await new Promise((resolve) => worker.once('exit', resolve)); }
    throw new Error('Command failed: taskkill /PID 1 /T /F ERROR: The operation attempted is not supported.');
  } });
  const server = http.createServer((req, res) => void handleXuongRequest(req, res, { service }));
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise((resolve) => { server.closeAllConnections?.(); server.close(resolve); }));
  const alive = await postJson(server.address().port, '/api/xuong/dung', { id: 'running' });
  assert.equal(alive.status, 500);
  assert.match(JSON.stringify(alive), /Chưa dừng được máy dựng/); assert.doesNotMatch(JSON.stringify(alive), /taskkill/);
  assert.equal(starts, 0, 'máy cũ còn sống thì không mở máy mới');
  really = true;
  const gone = await postJson(server.address().port, '/api/xuong/dung', { id: 'running' });
  assert.equal(gone.status, 200); assert.equal(starts, 1, 'máy cũ đã tắt thì hàng chờ phải chạy tiếp');
});

test('GET does not start a runner for an old queued job', async (t) => {
  const root = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'gd5-get-inert-'));
  t.after(() => fs.promises.rm(root, { recursive: true, force: true }));
  const kvaiRoot = path.join(root, 'dung-video');
  const py = path.join(kvaiRoot, '.venv', 'Scripts', 'python.exe');
  await fs.promises.mkdir(path.dirname(py), { recursive: true }); await fs.promises.writeFile(py, 'fake');
  const storeDir = path.join(root, 'dung-video', 'thanh-pham', '_tu-dong');
  await fs.promises.mkdir(storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [{ id: 'queued', slug: 'queued', nguon: 'queued.mp4', trang_thai: 'cho', phong_cach: 'thuong-mai' }] }));
  let spawns = 0;
  const service = createXuongService({ root, kvaiRoot, spawnProcess: () => { spawns++; throw new Error('GET không được mở tiến trình'); } });
  assert.equal((await service.getJobs()).cho_chay, true);
  assert.equal(spawns, 0);
});

test('removed runner helpers were dead code only', async () => {
  const source = await fs.promises.readFile(new URL('../lib/xuong.mjs', import.meta.url), 'utf8');
  assert.doesNotMatch(source, /const lockAlive\s*=\s*false/);
  assert.doesNotMatch(source, /async function findInputBySlug\s*\(/);
  assert.doesNotMatch(source, /const dir\s*=\s*path\.join\(inbox, slug\)/);
  assert.doesNotMatch(source, /\{\s*slug\s*,\s*dir\s*\}/);
});

test('job book survives concurrent real Python atomic writes and Node reads', async (t) => {
  const { service } = await fixture(t);
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  const python = path.resolve('dung-video/.venv/Scripts/python.exe');
  const writer = spawn(python, ['-c', "import sys,time; from pathlib import Path; from kvai.tu_dong import _atomic; p=Path(sys.argv[1]); [_atomic(p, {'version':1,'viec':[{'id':str(i)}]}) for i in range(500)]", path.join(service.storeDir, 'so-viec.json')], { cwd: path.resolve('dung-video'), windowsHide: true, stdio: 'ignore' });
  let readErrors = 0;
  while (writer.exitCode === null) { const state = await service.getJobs(); if (state.loi) readErrors++; }
  assert.equal(writer.exitCode, 0);
  assert.equal(readErrors, 0);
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

test('external KVAI installation keeps all working data under project dung-video', async (t) => {
  const root = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'gd5-external-kvai-'));
  t.after(() => fs.promises.rm(root, { recursive: true, force: true }));
  const kvaiRoot = path.join(root, 'python-install');
  await fs.promises.mkdir(path.join(kvaiRoot, 'dna', 'thuong-mai'), { recursive: true });
  await fs.promises.writeFile(path.join(kvaiRoot, 'dna', 'thuong-mai', 'current.txt'), 'v1');
  const service = createXuongService({ root, kvaiRoot, freeBytes: async () => 100_000_000_000, probeVideo: async () => ({ video: true, audio: true, duration: 1 }), startRunner: async () => ({ chay: 'bat' }) });
  const server = http.createServer((req, res) => void handleXuongRequest(req, res, { service }));
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve)); t.after(() => new Promise((resolve) => server.close(resolve)));
  const result = await postUpload(server.address().port, 'data.mp4');
  assert.equal(result.status, 200);
  assert.equal(service.inbox, path.join(root, 'dung-video', 'dau-vao', 'tu-dong'));
  assert.ok(fs.existsSync(path.join(service.inbox, 'data.mp4')));
});

test('slug conflicts compare normalized names and runner failure keeps accepted upload', async (t) => {
  const failure = await fixture(t, { startRunner: async () => { throw new Error('spawn ENOENT at D:\\path'); } });
  const first = await postUpload(failure.port, 'Ví Nữ 01.mp4');
  const second = await postUpload(failure.port, 'vi-nu-01.mp4');
  assert.equal(first.body.slug, 'vi-nu-01'); assert.equal(second.body.slug, 'vi-nu-01-2');
  assert.match(first.body.thong_diep, /Đã nhận video/);
  const inbox = path.join(failure.root, 'dung-video', 'dau-vao', 'tu-dong');
  assert.equal(await fs.promises.readFile(path.join(inbox, 'vi-nu-01.mp4'), 'utf8'), 'fixture');
  assert.ok(await fs.promises.readFile(path.join(inbox, 'vi-nu-01.mp4.kvai.json'), 'utf8'));
});

test('job state describes active work and only completed outputs count as video or package', async (t) => {
  const { service, root } = await fixture(t);
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(service.storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [
    { id: 'a', nguon: 'source.mp4', slug: 'source', phong_cach: 'thuong-mai', trang_thai: 'dang-chuan-bi', buoc: 'chuan-bi' },
    { id: 'b', nguon: 'render.mp4', slug: 'render', phong_cach: 'thuong-mai', trang_thai: 'dang-dung', buoc: 'goi-dang' },
    { id: 'c', nguon: 'done.mp4', slug: 'done', phong_cach: 'thuong-mai', trang_thai: 'xong' }
  ] }));
  await fs.promises.writeFile(path.join(service.storeDir, 'nhip.json'), JSON.stringify({ pid: process.pid, luc: new Date().toISOString(), ma: 'test-runner' }));
  await fs.promises.writeFile(path.join(service.storeDir, 'xuong-chay.json'), JSON.stringify({ ma: 'test-runner' }));
  await fs.promises.mkdir(service.inbox, { recursive: true });
  for (const name of ['source.mp4', 'render.mp4', 'done.mp4']) await fs.promises.writeFile(path.join(service.inbox, name), 'raw');
  const out = path.join(root, 'dung-video', 'thanh-pham');
  await fs.promises.mkdir(path.join(out, 'done', 'goi-dang'), { recursive: true });
  await fs.promises.writeFile(path.join(out, 'done', 'done__thuong-mai.mp4'), 'rendered');
  await fs.promises.writeFile(path.join(out, 'done', 'goi-dang', 'video-9x16.mp4'), 'rendered');
  const state = await service.getJobs();
  const prep = state.viec.find((x) => x.id === 'a'); const pack = state.viec.find((x) => x.id === 'b'); const done = state.viec.find((x) => x.id === 'c');
  assert.equal(prep.chu_tinh_trang, 'Đang nghe lời nói'); assert.equal(prep.buoc_chu, null); assert.equal(prep.co_video, false);
  assert.equal(pack.chu_tinh_trang, 'Đang tạo gói đăng');
  assert.equal(done.co_video, true); assert.equal(done.co_goi, false);
  await fs.promises.writeFile(path.join(out, 'done', 'goi-dang', 'kiem-tra.md'), 'ok');
  assert.equal((await service.getJobs()).viec.find((x) => x.id === 'c').co_goi, true);
});

test('choices shorten style notes, prettify fallback product names and rounded duration warns above 300 sec', async (t) => {
  const env = await fixture(t, { probeVideo: async () => ({ video: true, audio: true, duration: 330 }) });
  await fs.promises.mkdir(path.join(env.kvaiRoot, 'dna', 'thuong-mai', 'v1'), { recursive: true });
  await fs.promises.writeFile(path.join(env.kvaiRoot, 'dna', 'thuong-mai', 'v1', 'rules.md'), `Chất: **${'phong cách rất dài, '.repeat(10)}kết thúc. tiếp theo**`);
  await fs.promises.writeFile(path.join(env.kvaiRoot, 'dna', 'thuong-mai', 'current.txt'), 'v1');
  await fs.promises.mkdir(path.join(env.kvaiRoot, 'kho-canh', 'vi-nu-den'), { recursive: true });
  await fs.promises.writeFile(path.join(env.kvaiRoot, 'kho-canh', 'vi-nu-den', 'danh-muc.json'), JSON.stringify({ scenes: [{}] }));
  const choices = await env.service.choices();
  const desc = choices.phong_cach.find((x) => x.ma === 'thuong-mai').mo_ta;
  assert.ok(desc.length <= 90); assert.doesNotMatch(desc, /\*\*/); assert.match(choices.san_pham[0].ten, /Vi Nu Den/);
  const uploaded = await postUpload(env.port, 'long.mp4');
  assert.equal(uploaded.body.canh_bao[0].startsWith('Video dài 6 phút'), true);
});

test('open selects only rendered output and stopped jobs get the specific response', async (t) => {
  const opened = [];
  const { port, service } = await fixture(t, { openFile: (arg) => opened.push(arg) });
  await fs.promises.mkdir(service.inbox, { recursive: true });
  await fs.promises.writeFile(path.join(service.inbox, 'raw.mp4'), 'raw');
  await fs.promises.mkdir(service.storeDir, { recursive: true });
  await fs.promises.writeFile(path.join(service.storeDir, 'so-viec.json'), JSON.stringify({ version: 1, viec: [
    { id: 'rawid', nguon: 'raw.mp4', slug: 'raw', phong_cach: 'thuong-mai', trang_thai: 'xong' },
    { id: 'idle', nguon: 'gone.mp4', slug: 'idle', trang_thai: 'xong' }
  ] }));
  const noRendered = await postJson(port, '/api/xuong/mo', { slug: 'raw' });
  assert.equal(noRendered.status, 404); assert.deepEqual(opened, []);
  const rendered = path.join(service.output, 'raw', 'goi-dang', 'video-9x16.mp4');
  await fs.promises.mkdir(path.dirname(rendered), { recursive: true }); await fs.promises.writeFile(rendered, 'done');
  const ok = await postJson(port, '/api/xuong/mo', { slug: 'raw' });
  assert.equal(ok.status, 200); assert.equal(opened[0], `/select,"${rendered}"`);
  const stop = await postJson(port, '/api/xuong/dung', { id: 'idle' });
  assert.equal(stop.status, 409); assert.equal(stop.body.output, 'Việc này không còn chạy.');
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
  const queued = await service.getJobs();
  assert.equal(queued.cho_chay, true); assert.equal(queued.viec.find((x) => x.id === 'bbbbbbbbbbbb').tinh_trang, 'cho');
  assert.equal(queued.viec.find((x) => x.id === 'bbbbbbbbbbbb').chay_lai_duoc, false);
  await fs.promises.writeFile(path.join(service.storeDir, 'xuong-chay.json'), JSON.stringify({ ma: 'node-owned' }));
  const stopped = await postJson(port, '/api/xuong/dung', { id: 'aaaaaaaaaaaa' });
  assert.equal(stopped.status, 200); assert.deepEqual(stops, [process.pid]);
});
