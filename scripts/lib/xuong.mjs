import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFile, spawn } from 'node:child_process';
import { promisify } from 'node:util';
import { pipeline } from 'node:stream/promises';

const execFileAsync = promisify(execFile);
const MAX_UPLOAD = 8 * 1024 ** 3;
const MIN_FREE = 5 * 1024 ** 3;
const SECRET_ENV = /(KEY|TOKEN|SECRET|PASSWORD|APP_ID)/i;
const STYLE_NAMES = { 'thuong-mai': 'Thương mại', 'dien-anh': 'Điện ảnh', 'toi-gian': 'Tối giản' };
const STYLE_DESC = { 'thuong-mai': 'Nhịp nhanh, sáng rõ, phù hợp giới thiệu sản phẩm.', 'dien-anh': 'Hình ảnh giàu cảm xúc, nhịp kể điện ảnh.', 'toi-gian': 'Ít hiệu ứng, tập trung vào lời nói và sản phẩm.' };

export function slugXuong(value) {
  let slug = String(value ?? '').replace(/Đ/g, 'D').replace(/đ/g, 'd').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60).replace(/-+$/g, '');
  if (!slug) slug = 'video';
  if (/^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)/i.test(slug)) slug = `video-${slug}`;
  return slug;
}

function json(res, status, value) {
  if (res.headersSent || res.destroyed) return;
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  res.end(JSON.stringify(value));
}
const fail = (status, output) => Object.assign(new Error(output), { status });
const pidAlive = (pid) => { try { process.kill(Number(pid), 0); return true; } catch (e) { return e.code === 'EPERM'; } };
const isSafeSlug = (s) => typeof s === 'string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(s) && s.length <= 60;

async function readJson(file, fallback) {
  try { return JSON.parse(await fsp.readFile(file, 'utf8')); } catch { return fallback; }
}

async function defaultProbe(file) {
  const { stdout } = await execFileAsync('ffprobe', ['-v', 'error', '-show_format', '-show_streams', '-of', 'json', file], { windowsHide: true, maxBuffer: 2 * 1024 * 1024 });
  const data = JSON.parse(stdout);
  return { video: data.streams?.some((s) => s.codec_type === 'video') || false,
    audio: data.streams?.some((s) => s.codec_type === 'audio') || false,
    duration: Number(data.format?.duration || 0) };
}

function within(base, file) {
  const rel = path.relative(base, file);
  return rel !== '' && !rel.startsWith(`..${path.sep}`) && rel !== '..' && !path.isAbsolute(rel);
}

// Windows: python chạy tách rời sẽ tự bật một cửa sổ đen, người dùng đóng nó là máy ngừng dựng. Node trung gian cho python một cửa sổ ẩn mà vẫn sống khi Dashboard tắt.
const HIDDEN_RELAY = "const [f,...a]=process.argv.slice(1);require('node:child_process').spawn(f,a,{stdio:'inherit',windowsHide:true}).on('error',()=>process.exit(127)).on('exit',(c)=>process.exit(c??1))";
export const spawnHidden = (file, args, options) => process.platform === 'win32'
  ? spawn(process.execPath, ['-e', HIDDEN_RELAY, file, ...args], options) : spawn(file, args, options);

export function createXuongService({ root = process.cwd(), kvaiRoot = process.env.XUONG_KVAI_ROOT || path.join(root, 'dung-video'),
  probeVideo = defaultProbe, freeBytes = async (dir) => { const s = await fsp.statfs(dir); return Number(s.bavail) * Number(s.bsize); },
  startRunner, stopRunner, openFile, spawnProcess = spawnHidden, runEditor, now = Date.now } = {}) {
  root = path.resolve(root); kvaiRoot = path.resolve(kvaiRoot);
  const dataRoot = path.join(root, 'dung-video');
  const inbox = path.join(dataRoot, 'dau-vao', 'tu-dong');
  const output = path.join(dataRoot, 'thanh-pham');
  const storeDir = path.join(output, '_tu-dong');
  const reservations = new Set();
  const editorFlights = new Set();
  let retryCount = 0;
  let runnerError = null;
  let activeChild = null;
  let startFlight = null;
  let queueWanted = false;
  let queueTimer = null;
  let queueCheckFlight = null;
  let lastStartSnapshot = null;

  async function queueSnapshot() {
    const state = await getJobs();
    const pending = await fsp.readdir(path.join(storeDir, 'lenh')).catch(() => []);
    return JSON.stringify({ viec: state.viec.map((x) => [x.id, x.tinh_trang]), lenh: pending.sort() });
  }

  async function lastLogLine() {
    const content = await fsp.readFile(path.join(storeDir, 'xuong.log'), 'utf8').catch(() => '');
    return content.trim().split(/\r?\n/).at(-1)?.slice(-240) || 'Chưa có dòng nhật ký.';
  }

  function scheduleQueueCheck(delay = 5000) {
    if (!queueWanted || queueTimer) return;
    queueTimer = setTimeout(() => {
      queueTimer = null;
      ensureQueueRunner().catch((e) => { runnerError = `Không kiểm tra được hàng chờ: ${e.message}`; scheduleQueueCheck(); });
    }, delay);
    queueTimer.unref?.();
  }

  function scheduleRestart(child) {
    child.once?.('exit', () => void (async () => {
      if (activeChild === child) activeChild = null;
      await ensureQueueRunner();
    })().catch((e) => { runnerError = `Không khởi động lại được máy dựng: ${e.message}`; }));
    child.on?.('error', (error) => { runnerError = `Không khởi động được máy dựng: ${error.message}`; });
  }

  async function chooseName(baseSlug, ext) {
    const records = await readJson(path.join(storeDir, 'so-viec.json'), { viec: [] });
    const usedIds = new Set((Array.isArray(records?.viec) ? records.viec : []).filter((x) => x && typeof x === 'object').map((x) => x.slug));
    for (let i = 1; ; i++) {
      const slug = i === 1 ? baseSlug : `${baseSlug.slice(0, Math.max(1, 57 - String(i).length))}-${i}`;
      let collision = reservations.has(slug) || usedIds.has(slug) || fs.existsSync(path.join(output, slug));
      const reservedHere = !collision;
      if (reservedHere) reservations.add(slug);
      if (!collision && fs.existsSync(inbox)) {
        const stack = [inbox];
        while (stack.length && !collision) {
          const current = stack.pop();
          for (const ent of await fsp.readdir(current, { withFileTypes: true })) {
            const full = path.join(current, ent.name);
            if (ent.isDirectory() && !ent.isSymbolicLink()) stack.push(full);
            else if (ent.isFile() && slugXuong(path.parse(ent.name).name) === slug) { collision = true; break; }
          }
        }
      }
      if (!collision) return { slug };
      if (reservedHere) reservations.delete(slug);
    }
  }

  async function cleanupParts() {
    const cutoff = now() - 24 * 60 * 60 * 1000;
    async function walk(dir) {
      let entries; try { entries = await fsp.readdir(dir, { withFileTypes: true }); } catch { return; }
      for (const ent of entries) {
        const full = path.join(dir, ent.name);
        if (ent.isDirectory() && !ent.isSymbolicLink()) await walk(full);
        else if (ent.isFile() && ent.name.endsWith('.xuong-part')) {
          try { if ((await fsp.stat(full)).mtimeMs < cutoff) await fsp.rm(full); } catch {}
        }
      }
    }
    await walk(inbox);
  }

  async function startImpl() {
    if (process.env.DASHBOARD_KHONG_CHAY_KVAI === '1') return { chay: 'tat' };
    if (startRunner) return await startRunner();
    if (activeChild && activeChild.exitCode === null) return { chay: 'bat', pid: activeChild.pid };
    const python = path.join(kvaiRoot, '.venv', 'Scripts', 'python.exe');
    if (!fs.existsSync(python)) return { chay: 'thieu-cai-dat' };
    await fsp.mkdir(storeDir, { recursive: true });
    const log = path.join(storeDir, 'xuong.log');
    try {
      if ((await fsp.stat(log)).size > 5 * 1024 * 1024) {
        await fsp.rm(`${log}.1`, { force: true });
        await fsp.rename(log, `${log}.1`).catch(() => {});
      }
    } catch {}
    const ownerPath = path.join(storeDir, 'xuong-chay.json');
    const owner = await readJson(ownerPath, null);
    const code = owner?.ma || crypto.randomBytes(16).toString('hex');
    const env = Object.fromEntries(Object.entries(process.env).filter(([key]) => !SECRET_ENV.test(key)));
    env.PYTHONUTF8 = '1'; env.KVAI_XUONG = code;
    const args = ['-m', 'kvai', 'tu-dong', '--den-het'];
    if (path.resolve(kvaiRoot) !== path.resolve(root, 'dung-video')) {
      args.push('--thu-muc', path.join(root, 'dung-video', 'dau-vao', 'tu-dong'), '--work-root', path.join(root, 'dung-video'));
    }
    const before = await queueSnapshot();
    lastStartSnapshot = before;
    const logFd = fs.openSync(log, 'a');
    let child;
    try { child = spawnProcess(python, args, { cwd: kvaiRoot, env, detached: true, windowsHide: true, stdio: ['ignore', logFd, logFd] }); }
    finally { fs.closeSync(logFd); }
    activeChild = child;
    runnerError = null;
    scheduleRestart(child);
    child.once?.('error', () => { if (activeChild === child) activeChild = null; });
    child.unref();
    await fsp.writeFile(ownerPath, JSON.stringify({ ma: code, luc: new Date(now()).toISOString() }) + '\n', 'utf8');
    return { chay: 'bat', pid: child.pid };
  }

  async function start() {
    if (process.env.DASHBOARD_KHONG_CHAY_KVAI === '1') return { chay: 'tat' };
    if (startRunner) return await startRunner();
    retryCount = 0;
    queueWanted = true;
    if (activeChild && activeChild.exitCode === null) {
      const result = { chay: 'bat', pid: activeChild.pid };
      scheduleQueueCheck();
      return result;
    }
    if (startFlight) return startFlight;
    startFlight = startImpl();
    try {
      const result = await startFlight;
      if (result.chay === 'bat') lastStartSnapshot = await queueSnapshot();
      scheduleQueueCheck();
      return result;
    } finally { startFlight = null; }
  }

  async function editText(action, slug, payload) {
    if (process.env.DASHBOARD_KHONG_CHAY_KVAI === '1') throw fail(503, 'Máy dựng đang tắt theo cấu hình.');
    if (runEditor) return await runEditor(action, slug, payload);
    const python = path.join(kvaiRoot, '.venv', 'Scripts', 'python.exe');
    const args = ['-m', 'kvai.sua_chu', action, slug, '--work-root', dataRoot];
    const options = { cwd: kvaiRoot, windowsHide: true, env: { ...Object.fromEntries(Object.entries(process.env).filter(([key]) => !SECRET_ENV.test(key))), PYTHONUTF8: '1' }, timeout: 120_000, maxBuffer: 20 * 1024 * 1024 };
    return await new Promise((resolve, reject) => {
      const child = spawn(python, args, { ...options, stdio: ['pipe', 'pipe', 'pipe'] });
      const stdout = []; let stderr = ''; let size = 0; let settled = false;
      const finishError = (error) => { if (settled) return; settled = true; clearTimeout(timer); reject(error); };
      const timer = setTimeout(() => { child.kill(); finishError(fail(504, 'Xử lý quá lâu. Hãy thử lại.')); }, 120_000);
      child.stdout.on('data', (chunk) => { size += chunk.length; if (size > 20 * 1024 * 1024) child.kill(); else stdout.push(chunk); });
      child.stderr.on('data', (chunk) => { if (stderr.length < 20_000) stderr += chunk.toString('utf8'); });
      child.once('error', () => finishError(fail(500, 'Không xử lý được phần chữ. Hãy thử lại.')));
      child.stdin.on('error', () => {});
      child.once('close', (code) => {
        if (settled) return; settled = true; clearTimeout(timer);
        if (code !== 0 && stderr) console.error(`kvai.sua_chu: ${stderr.trim().slice(-1000)}`);
        const output = Buffer.concat(stdout).toString('utf8').trim().split(/\r?\n/).at(-1);
        try { resolve(JSON.parse(output)); }
        catch { if (stderr) console.error(`kvai.sua_chu: ${stderr.trim().slice(-1000)}`); reject(fail(500, 'Không xử lý được phần chữ. Hãy thử lại.')); }
      });
      if (payload !== undefined) child.stdin.end(JSON.stringify(payload), 'utf8'); else child.stdin.end();
    });
  }

  async function ensureQueueRunner() {
    if (!queueWanted) return;
    if (queueCheckFlight) return queueCheckFlight;
    queueCheckFlight = (async () => {
      const state = await getJobs();
      const commandPending = (await fsp.readdir(path.join(storeDir, 'lenh')).catch(() => [])).length > 0;
      if (!state.cho_chay && !commandPending) {
        queueWanted = false; retryCount = 0; lastStartSnapshot = null;
        if (queueTimer) clearTimeout(queueTimer);
        queueTimer = null;
        return;
      }
      if (activeChild && activeChild.exitCode === null) { scheduleQueueCheck(); return; }
      if (startFlight) { scheduleQueueCheck(); return; }
      const beat = await readJson(path.join(storeDir, 'nhip.json'), null);
      const owner = await readJson(path.join(storeDir, 'xuong-chay.json'), null);
      let foreignAlive = false;
      if (beat?.ma && beat.ma === owner?.ma && Number.isFinite(Date.parse(beat.luc)) && now() - Date.parse(beat.luc) <= 90_000) {
        try { process.kill(Number(beat.pid), 0); foreignAlive = true; } catch (e) { foreignAlive = e.code === 'EPERM'; }
      }
      if (foreignAlive) { scheduleQueueCheck(); return; }

      const snapshot = await queueSnapshot();
      if (lastStartSnapshot !== null && snapshot !== lastStartSnapshot) retryCount = 0;
      else if (lastStartSnapshot !== null) retryCount++;
      if (retryCount >= 3) {
        runnerError = `Máy dựng đã dừng nhiều lần. Nhật ký cuối: ${await lastLogLine()}`;
        queueWanted = false;
        return;
      }
      lastStartSnapshot = snapshot;
      try {
        const result = await startImpl();
        if (result.chay === 'thieu-cai-dat' || result.chay === 'tat') { queueWanted = false; return; }
      } catch (e) { runnerError = `Không khởi động lại được máy dựng: ${e.message}`; }
      scheduleQueueCheck();
    })().finally(() => { queueCheckFlight = null; });
    return queueCheckFlight;
  }

  async function getJobs() {
    const storeFile = path.join(storeDir, 'so-viec.json');
    let raw;
    let readError;
    for (let attempt = 0; attempt < 5; attempt++) {
      try { raw = JSON.parse(await fsp.readFile(storeFile, 'utf8')); readError = null; break; }
      catch (e) {
        readError = e;
        if (e.code === 'ENOENT' || !['EPERM', 'EBUSY', 'EACCES'].includes(e.code)) break;
        await new Promise((resolve) => setTimeout(resolve, 20 * (attempt + 1)));
      }
    }
    if (readError) {
      if (readError.code !== 'ENOENT') return { may_dang_chay: false, do_xuong_chay: false, cho_chay: false, loi: 'Sổ việc bị hỏng, cần kiểm tra trước khi tiếp tục.', viec: [] };
      raw = { viec: [] };
    }
    if (!Array.isArray(raw?.viec) || raw.viec.some((x) => !x || typeof x !== 'object' || Array.isArray(x))) return { may_dang_chay: false, do_xuong_chay: false, cho_chay: false, loi: 'Sổ việc bị hỏng, cần kiểm tra trước khi tiếp tục.', viec: [] };
    const records = raw.viec;
    const retryFiles = await fsp.readdir(path.join(storeDir, 'lenh')).catch(() => []);
    const retryIds = new Set();
    for (const file of retryFiles.filter((x) => x.endsWith('.json'))) {
      const command = await readJson(path.join(storeDir, 'lenh', file), null);
      if (command?.version === 1 && ['chay-lai', 'dung-lai'].includes(command?.loai) && typeof command.id === 'string') retryIds.add(command.id);
    }
    const known = new Set(records.map((x) => x.id));
    const discovered = [];
    async function scan(dir, depth = 0) {
      let ents; try { ents = await fsp.readdir(dir, { withFileTypes: true }); } catch { return; }
      for (const ent of ents) {
        const file = path.join(dir, ent.name);
        if (ent.isDirectory() && !ent.isSymbolicLink() && depth === 0) await scan(file, depth + 1);
        else if (ent.isFile() && ['.mp4', '.mov', '.m4v'].includes(path.extname(ent.name).toLowerCase())) {
          try {
            const st = await fsp.stat(file, { bigint: true });
            const rel = path.relative(inbox, file).split(path.sep).join('/');
            const id = crypto.createHash('sha1').update(`${rel}|${st.size}|${st.mtimeNs}`).digest('hex').slice(0, 12);
            if (!known.has(id)) {
              const sidecar = await readJson(`${file}.kvai.json`, {});
              discovered.push({ id, nguon: rel, slug: slugXuong(path.parse(ent.name).name), trang_thai: 'cho', phong_cach: sidecar.phong_cach || null, ten_goc: sidecar.ten_goc || null, san_pham: path.dirname(file) === inbox ? null : path.basename(path.dirname(file)), tao_luc: new Date(Number(st.mtimeMs)).toISOString() });
            }
          } catch {}
        }
      }
    }
    await scan(inbox);
    let heartbeat = await readJson(path.join(storeDir, 'nhip.json'), null);
    const heartbeatFresh = heartbeat && Number.isFinite(Date.parse(heartbeat.luc)) && now() - Date.parse(heartbeat.luc) <= 90_000 && pidAlive(heartbeat.pid);
    const owner = await readJson(path.join(storeDir, 'xuong-chay.json'), null);
    const doXuong = Boolean(heartbeatFresh && owner?.ma && owner.ma === heartbeat.ma);
    const jobs = await Promise.all([...records, ...discovered].map(async (item) => {
      const state = String(item.trang_thai || 'cho');
      const crashed = state.startsWith('dang-') && !heartbeatFresh;
      const normalized = retryIds.has(item.id) || state === 'cho-dung-lai' ? 'cho' : crashed ? 'bi-ngat' : state;
      const group = ['cho', 'cho-dung-lai', 'dang-chuan-bi', 'dang-dung'].includes(normalized) ? 'dang-lam' :
        ['can-xem', 'cho-sua'].includes(normalized) ? 'can-xem' : normalized === 'xong' ? 'xong' : 'loi';
      const slug = isSafeSlug(item.slug) ? item.slug : '';
      const folder = slug ? path.join(output, slug) : '';
      const pack = folder ? path.join(folder, 'goi-dang') : '';
      const workDir = folder ? path.join(folder, 'work') : '';
      const sourceExists = Boolean(folder && (fs.existsSync(path.join(folder, `${slug}__${item.phong_cach}.mp4`)) || fs.existsSync(path.join(folder, '.ban-truoc', 'du-lieu', `${slug}__${item.phong_cach}.mp4`))));
      const rawSource = path.resolve(inbox, String(item.nguon || ''));
      const hasSource = within(inbox, rawSource) && fs.existsSync(rawSource) && fs.statSync(rawSource).isFile();
      const packExists = Boolean(pack && fs.existsSync(path.join(pack, 'video-9x16.mp4')) && fs.existsSync(path.join(pack, 'kiem-tra.md')));
      const canEdit = Boolean(workDir && ['edit_plan.json', 'transcript.json', 'source.mp4'].every((name) => fs.existsSync(path.join(workDir, name))) && !['cho', 'cho-dung-lai'].includes(normalized) && !normalized.startsWith('dang-') && !retryIds.has(item.id));
      let queuedEdits = 0;
      try { const count = JSON.parse(await fsp.readFile(path.join(workDir, 'sua-chu.json'), 'utf8')).cho_dung; queuedEdits = Number.isFinite(count) ? Math.max(0, count) : 0; } catch {}
      return { id: String(item.id || ''), slug, ten: String(item.ten_goc || path.basename(item.nguon || slug)), phong_cach: item.phong_cach || null,
        phong_cach_ten: STYLE_NAMES[item.phong_cach] || item.phong_cach || null, san_pham: item.san_pham || null,
        tinh_trang: crashed ? 'bi-ngat' : normalized, nhom: group,
        chu_tinh_trang: normalized === 'cho-sua' ? 'Chờ bạn sửa chữ' : group === 'dang-lam' ? ({ cho: 'Đang chờ', 'cho-dung-lai': 'Đang chờ dựng lại', 'dang-chuan-bi': 'Đang nghe lời nói', 'dang-dung': item.dung_lai ? 'Đang dựng lại' : item.buoc === 'goi-dang' ? 'Đang tạo gói đăng' : 'Đang dựng và kiểm tra' }[normalized] || 'Đang chờ') : group === 'can-xem' ? 'Cần xem' : group === 'xong' ? 'Đã xong' : normalized === 'bi-ngat' ? 'Bị ngắt giữa chừng' : 'Bị lỗi',
        buoc_chu: null,
        bat_dau: item.bat_dau || null, giay: Number(item.giay || 0), tao_luc: item.tao_luc || null,
        canh_bao: Array.isArray(item.canh_bao) ? item.canh_bao.map((x) => /WARNING_UNEDITED|Bản tự động: chưa qua biên tập/i.test(String(x)) ? 'Máy tự dựng, chưa sửa chữ nghe sai.' : x) : [],
        thong_diep: String(item.thong_diep || '').startsWith('Trượt kiểm bắt buộc') ? await qcMessage(folder) : item.thong_diep || '',
        co_video: Boolean(sourceExists || packExists), co_goi: packExists, dung_duoc: normalized.startsWith('dang-') && doXuong,
        chay_lai_duoc: !retryIds.has(item.id) && ['bi-ngat', 'loi', 'can-xem'].includes(normalized),
        sua_duoc: canEdit, dung_lai_duoc: canEdit && hasSource, cho_dung: queuedEdits };
    }));
    const rank = (x) => x.tinh_trang.startsWith('dang-') ? 0 : x.tinh_trang === 'cho' ? 1 : 2;
    jobs.sort((a, b) => rank(a) - rank(b) || (rank(a) < 2 ? String(a.tao_luc).localeCompare(String(b.tao_luc)) : String(b.tao_luc).localeCompare(String(a.tao_luc))));
    return { may_dang_chay: Boolean(heartbeatFresh), do_xuong_chay: doXuong, cho_chay: jobs.some((x) => x.tinh_trang === 'cho') || retryIds.size > 0, loi: runnerError, viec: jobs.slice(0, 100) };
  }

  async function qcMessage(folder) {
    const report = await fsp.readFile(path.join(folder || '', 'work', 'qc_report.md'), 'utf8').catch(() => '');
    const failed = report.split(/\r?\n/).map((x) => x.replace(/^\s*[-*#>\s]+/, '').trim()).find((x) => x && /(trượt|không đạt|fail)/i.test(x));
    return failed ? `Video chưa đạt kiểm tra bắt buộc: ${failed.slice(0, 180)}` : 'Video chưa đạt kiểm tra bắt buộc; mở báo cáo kiểm tra để xem mục cần xử lý.';
  }

  async function choices() {
    const styles = [];
    const configText = await fsp.readFile(path.join(kvaiRoot, 'kvai.toml'), 'utf8').catch(() => '');
    const defaultMatch = /\[tu_dong\][\s\S]*?^phong_cach\s*=\s*"([^"]+)"/m.exec(configText);
    const defaultStyle = defaultMatch?.[1] || 'thuong-mai';
    const catalogText = await fsp.readFile(path.join(kvaiRoot, 'mau-dang', 'san-pham.toml'), 'utf8').catch(() => '');
    const productNames = new Map();
    let productKey = null;
    for (const line of catalogText.split(/\r?\n/)) {
      const section = /^\[([a-z0-9_-]+)\]$/i.exec(line.trim());
      if (section) { productKey = section[1]; continue; }
      const name = /^ten\s*=\s*"([^"]*)"/.exec(line.trim());
      if (name && productKey) productNames.set(productKey, name[1]);
    }
    const dna = path.join(kvaiRoot, 'dna');
    for (const ent of await fsp.readdir(dna, { withFileTypes: true }).catch(() => [])) {
      if (!ent.isDirectory() || !fs.existsSync(path.join(dna, ent.name, 'current.txt'))) continue;
      const current = (await fsp.readFile(path.join(dna, ent.name, 'current.txt'), 'utf8').catch(() => '')).trim();
      const version = /^[a-z0-9._-]{1,40}$/i.test(current) ? current : '';
      const rules = version ? await fsp.readFile(path.join(dna, ent.name, version, 'rules.md'), 'utf8').catch(() => '') : '';
      const ruleSummary = rules.split(/\r?\n/).map((x) => x.trim()).find((x) => x && !x.startsWith('#') && /(Chất:|Cảm giác:)/i.test(x)) ||
        rules.split(/\r?\n/).map((x) => x.trim()).find((x) => x && !x.startsWith('#')) || '';
      let summary = ruleSummary.includes('Cảm giác:') ? `Cảm giác ${ruleSummary.split('Cảm giác:')[1].trim()}` :
        ruleSummary.replace(/^.*?Chất:\s*/i, 'Phong cách ');
      summary = summary.replace(/\*\*/g, '').trim();
      let description = summary || STYLE_DESC[ent.name] || ent.name;
      if (description.length > 90) {
        const cut = description.slice(0, 90); const sentence = cut.search(/[.!?](?:\s|$)/);
        const clause = Math.max(cut.lastIndexOf(';'), cut.lastIndexOf(','), cut.lastIndexOf(' '));
        description = cut.slice(0, sentence >= 0 ? sentence + 1 : Math.max(1, clause)).trim();
      }
      const sampleDirs = await fsp.readdir(output, { withFileTypes: true }).catch(() => []);
      const coMau = sampleDirs.filter((x) => x.isDirectory() && x.name.startsWith('video-mau')).some((x) => {
        try { return fs.readdirSync(path.join(output, x.name)).some((f) => f.endsWith(`__${ent.name}.mp4`)); } catch { return false; }
      });
      styles.push({ ma: ent.name, ten: STYLE_NAMES[ent.name] || ent.name, mo_ta: description, mac_dinh: ent.name === defaultStyle, co_mau: coMau });
    }
    const products = [];
    const broll = path.join(kvaiRoot, 'kho-canh');
    for (const ent of await fsp.readdir(broll, { withFileTypes: true }).catch(() => [])) {
      if (!ent.isDirectory()) continue;
      const cat = await readJson(path.join(broll, ent.name, 'danh-muc.json'), null);
      const count = Array.isArray(cat) ? cat.length : Array.isArray(cat?.scenes) ? cat.scenes.length : Array.isArray(cat?.canh) ? cat.canh.length : 0;
      if (!count) continue;
      products.push({ ma: ent.name, ten: productNames.get(ent.name) || ent.name.replace(/[-_]+/g, ' ').replace(/\b\p{L}/gu, (x) => x.toUpperCase()), so_canh: count });
    }
    return { phong_cach: styles, san_pham: products, ghi_chu_san_pham: 'Dùng cho chữ đăng bài. Máy chưa tự chèn cảnh sản phẩm khi dựng tự động.' };
  }

  async function upload(req, url) {
    const length = req.headers['content-length'];
    if (!/^\d+$/.test(String(length || ''))) throw fail(411, 'Cần gửi đúng kích thước video.');
    const size = Number(length);
    if (!Number.isSafeInteger(size) || size <= 0) throw fail(400, 'Tệp video đang trống hoặc kích thước không đúng.');
    if (size > MAX_UPLOAD) throw fail(413, 'Video lớn hơn giới hạn 8 GB.');
    const extRaw = path.extname(url.searchParams.get('ten') || '').toLowerCase();
    if (!['.mp4', '.mov', '.m4v'].includes(extRaw)) throw fail(400, 'Chỉ nhận video MP4, MOV hoặc M4V.');
    const style = url.searchParams.get('phong_cach') || '';
    if (!/^[a-z0-9-]{1,64}$/i.test(style) || !fs.existsSync(path.join(kvaiRoot, 'dna', style, 'current.txt'))) throw fail(400, 'Hãy chọn một phong cách đã có.');
    const product = url.searchParams.get('san_pham') || '';
    if (product && !/^[a-z0-9_-]{1,64}$/i.test(product)) throw fail(400, 'Sản phẩm đã chọn không có trong kho.');
    if (product) {
      const catalog = await readJson(path.join(kvaiRoot, 'kho-canh', product, 'danh-muc.json'), null);
      const count = Array.isArray(catalog?.scenes) ? catalog.scenes.length : Array.isArray(catalog?.canh) ? catalog.canh.length : 0;
      if (!count) throw fail(400, 'Sản phẩm đã chọn không có trong kho.');
    }
    await fsp.mkdir(inbox, { recursive: true });
    if (await freeBytes(inbox) < size + MIN_FREE) throw fail(507, 'Ổ đĩa sắp hết chỗ trống. Hãy giải phóng ít nhất 5 GB rồi thử lại.');
    await cleanupParts();
    const originalName = path.basename(url.searchParams.get('ten') || 'video');
    const baseSlug = slugXuong(path.parse(originalName).name);
    const { slug } = await chooseName(baseSlug, extRaw);
    const targetDir = product ? path.join(inbox, product) : inbox;
    let madeProduct = false;
    if (product && !fs.existsSync(targetDir)) { await fsp.mkdir(targetDir, { recursive: true }); madeProduct = true; }
    const ext = extRaw;
    const finalVideo = path.join(targetDir, `${slug}${ext}`);
    const part = path.join(targetDir, `${slug}${ext}.xuong-part`);
    const sidecar = `${finalVideo}.kvai.json`;
    let bytes = 0;
    try {
      const out = fs.createWriteStream(part, { flags: 'wx' });
      req.on('data', (chunk) => { bytes += chunk.length; if (bytes > size || bytes > MAX_UPLOAD) out.destroy(new Error('Kích thước video nhận được không đúng.')); });
      await pipeline(req, out);
      if (bytes !== size) throw fail(400, 'Kích thước video nhận được không khớp.');
      let probe; try { probe = await probeVideo(part); } catch { probe = { video: false, audio: false, duration: 0 }; }
      if (!probe.video) throw fail(400, 'Tệp này không phải video đọc được.');
      if (!probe.audio) throw fail(400, 'Video không có tiếng nói nên không dựng được.');
      const sidecarData = { version: 1, phong_cach: style, ten_goc: originalName, ...(url.searchParams.get('cho_sua') === '1' ? { cho_sua: true } : {}) };
      await fsp.writeFile(`${sidecar}.tmp`, JSON.stringify(sidecarData) + '\n', { encoding: 'utf8', flag: 'wx' });
      await fsp.rename(`${sidecar}.tmp`, sidecar);
      await fsp.rename(part, finalVideo);
      let run = { chay: 'bat' };
      let startError = null;
      try { run = await start(); } catch (error) { startError = 'Đã nhận video nhưng máy dựng chưa khởi động được.'; runnerError = `Không khởi động được máy dựng: ${error.message}`; }
      const finalStat = await fsp.stat(finalVideo, { bigint: true });
      const rel = path.relative(inbox, finalVideo).split(path.sep).join('/');
      const id = crypto.createHash('sha1').update(`${rel}|${finalStat.size}|${finalStat.mtimeNs}`).digest('hex').slice(0, 12);
      const minutes = Math.round(Number(probe.duration || 0) / 60);
      const warning = Number(probe.duration || 0) > 300 ? `Video dài ${minutes} phút, dựng sẽ rất lâu. Nên cắt thành clip ngắn bằng cat-video-dai.bat trước.` : null;
      return { status: 200, body: { ok: true, id, slug, ten: originalName, canh_bao: warning ? [warning] : [], ...(startError ? { thong_diep: startError } : run.chay === 'thieu-cai-dat' ? { thong_diep: 'Đã nhận video nhưng phần dựng chưa được cài (dung-video/.venv).' } : run.chay === 'tat' ? { chay: 'tat' } : {}) } };
    } catch (e) {
      const accepted = fs.existsSync(finalVideo) && fs.existsSync(sidecar);
      if (!accepted) await Promise.all([fsp.rm(part, { force: true }), fsp.rm(sidecar, { force: true }), fsp.rm(`${sidecar}.tmp`, { force: true })]);
      if (madeProduct) await fsp.rmdir(targetDir).catch(() => {});
      throw e.status ? e : fail(400, e.message?.includes('Kích thước') ? e.message : 'Không nhận được video. Kiểm tra tệp rồi thử lại.');
    } finally { reservations.delete(slug); }
  }

  async function serveVideo(req, res, file) {
    try {
      const realBase = await fsp.realpath(output);
      const realFile = await fsp.realpath(file);
      if (!within(realBase, realFile)) throw fail(404, 'Không tìm thấy video.');
      const st = await fsp.stat(realFile);
      if (!st.isFile()) throw fail(404, 'Không tìm thấy video.');
      const range = req.headers.range;
      if (range) {
        const m = /^bytes=(\d*)-(\d*)$/.exec(range);
        if (!m || (!m[1] && !m[2])) { res.writeHead(416, { 'Content-Range': `bytes */${st.size}` }); return res.end(); }
        let start = m[1] ? Number(m[1]) : Math.max(0, st.size - Number(m[2]));
        let end = m[2] && m[1] ? Number(m[2]) : st.size - 1;
        if (start >= st.size || end < start) { res.writeHead(416, { 'Content-Range': `bytes */${st.size}` }); return res.end(); }
        end = Math.min(end, st.size - 1);
        res.writeHead(206, { 'Content-Type': 'video/mp4', 'Content-Range': `bytes ${start}-${end}/${st.size}`, 'Content-Length': end - start + 1, 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store' });
        return await pipeline(fs.createReadStream(realFile, { start, end }), res);
      }
      res.writeHead(200, { 'Content-Type': 'video/mp4', 'Content-Length': st.size, 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store' });
      return await pipeline(fs.createReadStream(realFile), res);
    } catch (e) { if (!res.headersSent) json(res, e.status || 404, { ok: false, output: e.message || 'Không tìm thấy video.' }); else res.destroy(); }
  }

  async function handle(req, res) {
    const url = new URL(req.url || '/', 'http://localhost');
    try {
      if (req.method === 'POST' && url.pathname === '/api/xuong/tai-len') {
        const result = await upload(req, url); return json(res, result.status, result.body);
      }
      if (req.method === 'GET' && url.pathname === '/api/xuong/viec') return json(res, 200, await getJobs());
      if (req.method === 'GET' && url.pathname === '/api/xuong/sua-chu') {
        const id = url.searchParams.get('id') || '';
        const job = (await getJobs()).viec.find((item) => item.id === id);
        if (!job?.slug || !isSafeSlug(job.slug)) throw fail(404, 'Không tìm thấy video cần sửa.');
        if (!job.sua_duoc) throw fail(409, 'Video đang được dựng. Đợi xong rồi sửa tiếp.');
        if (editorFlights.has(job.slug)) throw fail(409, 'Đang lưu, đợi vài giây rồi thử lại.');
        editorFlights.add(job.slug);
        try { return json(res, 200, await editText('xem', job.slug)); }
        finally { editorFlights.delete(job.slug); }
      }
      if (req.method === 'POST' && ['/api/xuong/sua-chu', '/api/xuong/dung-lai'].includes(url.pathname)) {
        if (process.env.DASHBOARD_KHONG_CHAY_KVAI === '1') throw fail(503, 'Máy dựng đang tắt theo cấu hình.');
        let length = 0; const chunks = [];
        for await (const chunk of req) { length += chunk.length; if (length > 1024 * 1024) throw fail(413, 'Nội dung gửi lên quá lớn.'); chunks.push(chunk); }
        let body; try { body = JSON.parse(Buffer.concat(chunks).toString('utf8')); } catch { throw fail(400, 'Yêu cầu không hợp lệ.'); }
        if (!body || typeof body !== 'object' || Array.isArray(body)) throw fail(400, 'Yêu cầu không hợp lệ.');
        const state = await getJobs(); const job = state.viec.find((item) => item.id === body.id);
        if (!job?.slug || !isSafeSlug(job.slug)) throw fail(404, 'Không tìm thấy video cần sửa.');
        if (editorFlights.has(job.slug)) throw fail(409, 'Đang lưu, đợi vài giây rồi thử lại.');
        editorFlights.add(job.slug);
        try {
          if (url.pathname.endsWith('/dung-lai')) {
            if (!job.dung_lai_duoc) throw fail(409, 'Video này chưa sẵn sàng để dựng lại.');
            await fsp.mkdir(path.join(storeDir, 'lenh'), { recursive: true });
            await fsp.writeFile(path.join(storeDir, 'lenh', `${crypto.randomBytes(10).toString('hex')}.json`), JSON.stringify({ version: 1, loai: 'dung-lai', id: job.id }) + '\n', { flag: 'wx' });
            return json(res, 200, { ok: true, ...(await start()) });
          }
          if (!job.sua_duoc) throw fail(409, 'Video đang được dựng. Đợi xong rồi sửa tiếp.');
          const result = await editText('luu', job.slug, { version: 1, phien_ban: body.phien_ban, doi: body.doi, so_dung: body.so_dung, dong_y_go: body.dong_y_go });
          if (result?.loai === 'can-xac-nhan' || result?.loai === 'da-doi') return json(res, 409, result);
          if (result?.loai === 'khong-hop-le') return json(res, 400, result);
          if (result?.ok && body.dung_lai === true && !job.dung_lai_duoc) {
            result.thong_diep = 'Đã lưu chữ. Video chưa sẵn sàng để dựng lại.';
          } else if (result?.ok && body.dung_lai === true) {
            await fsp.mkdir(path.join(storeDir, 'lenh'), { recursive: true });
            await fsp.writeFile(path.join(storeDir, 'lenh', `${crypto.randomBytes(10).toString('hex')}.json`), JSON.stringify({ version: 1, loai: 'dung-lai', id: job.id }) + '\n', { flag: 'wx' });
            try { const run = await start(); result.dang_dung_lai = run.chay === 'bat'; if (run.chay !== 'bat') result.thong_diep = 'Đã lưu chữ. Máy dựng chưa khởi động được.'; }
            catch { result.thong_diep = 'Đã lưu chữ. Máy dựng chưa khởi động được; hãy bấm Dựng lại.'; }
          }
          return json(res, 200, result);
        } finally { editorFlights.delete(job.slug); }
      }
      if (req.method === 'GET' && url.pathname === '/api/xuong/lua-chon') return json(res, 200, await choices());
      if (req.method === 'GET' && url.pathname === '/api/xuong/video') {
        const slug = url.searchParams.get('slug') || '';
        if (!isSafeSlug(slug)) throw fail(400, 'Mã video không hợp lệ.');
        const renderDir = path.join(output, slug);
        const rendered = await fsp.readdir(renderDir, { withFileTypes: true }).catch(() => []);
        const candidates = [path.join(output, slug, 'goi-dang', 'video-9x16.mp4'),
          path.join(renderDir, '.ban-truoc', 'du-lieu', `${slug}__${(await getJobs()).viec.find((x) => x.slug === slug)?.phong_cach || ''}.mp4`),
          ...rendered.filter((x) => x.isFile() && x.name.startsWith(`${slug}__`) && x.name.toLowerCase().endsWith('.mp4')).map((x) => path.join(renderDir, x.name))];
        const file = candidates.find((x) => fs.existsSync(x)); if (!file) throw fail(404, 'Chưa có video đã dựng.');
        return await serveVideo(req, res, file);
      }
      if (req.method === 'GET' && url.pathname === '/api/xuong/nguon') {
        const slug = url.searchParams.get('slug') || '';
        if (!isSafeSlug(slug)) throw fail(400, 'Mã video không hợp lệ.');
        const folder = path.join(output, slug); const file = path.join(folder, 'work', 'source.mp4');
        let realFolder, real;
        try { realFolder = await fsp.realpath(folder); real = await fsp.realpath(file); }
        catch { throw fail(404, 'Không tìm thấy video nguồn.'); }
        if (!within(realFolder, real)) throw fail(404, 'Không tìm thấy video nguồn.');
        return await serveVideo(req, res, real);
      }
      if (req.method === 'GET' && url.pathname === '/api/xuong/mau') {
        const style = url.searchParams.get('phong_cach') || '';
        if (!/^[a-z0-9-]{1,64}$/.test(style)) throw fail(400, 'Phong cách không hợp lệ.');
        const dirs = await fsp.readdir(output, { withFileTypes: true }).catch(() => []);
        const match = dirs.filter((x) => x.isDirectory() && x.name.startsWith('video-mau')).map((x) => path.join(output, x.name)).flatMap((d) => {
          try { return fs.readdirSync(d).filter((f) => f.endsWith(`__${style}.mp4`)).map((f) => path.join(d, f)); } catch { return []; }
        })[0];
        if (!match) throw fail(404, 'Chưa có video mẫu cho phong cách này.');
        return await serveVideo(req, res, match);
      }
      if (req.method === 'GET' && url.pathname === '/api/xuong/anh') {
        const slug = url.searchParams.get('slug') || '';
        if (!isSafeSlug(slug)) throw fail(400, 'Mã video không hợp lệ.');
        const file = path.join(output, slug, 'goi-dang', 'anh-bia.png');
        if (!fs.existsSync(file)) throw fail(404, 'Chưa có ảnh bìa.');
        const realBase = await fsp.realpath(output); const real = await fsp.realpath(file);
        if (!within(realBase, real)) throw fail(404, 'Không tìm thấy ảnh bìa.');
        res.writeHead(200, { 'Content-Type': 'image/png', 'Content-Length': (await fsp.stat(real)).size, 'Cache-Control': 'no-store' });
        return await pipeline(fs.createReadStream(real), res);
      }
      if (req.method === 'POST' && ['/api/xuong/chay', '/api/xuong/lai', '/api/xuong/dung', '/api/xuong/mo'].includes(url.pathname)) {
        const chunks = []; for await (const chunk of req) chunks.push(chunk);
        let body; try { body = JSON.parse(Buffer.concat(chunks).toString('utf8')); } catch { throw fail(400, 'Yêu cầu không hợp lệ.'); }
        if (!body || typeof body !== 'object' || Array.isArray(body)) throw fail(400, 'Yêu cầu không hợp lệ.');
        if (url.pathname.endsWith('/chay')) return json(res, 200, { ok: true, ...(await start()) });
        if (url.pathname.endsWith('/lai')) {
          const state = await getJobs(); const job = state.viec.find((x) => x.id === body.id);
          if (!job?.chay_lai_duoc) throw fail(409, 'Chỉ có thể chạy lại việc bị ngắt, lỗi hoặc cần xem.');
          await fsp.mkdir(path.join(storeDir, 'lenh'), { recursive: true });
          await fsp.writeFile(path.join(storeDir, 'lenh', `${crypto.randomBytes(10).toString('hex')}.json`), JSON.stringify({ version: 1, loai: 'chay-lai', id: job.id }) + '\n', { flag: 'wx' });
          return json(res, 200, { ok: true, ...(await start()) });
        }
        if (url.pathname.endsWith('/dung')) {
          const state = await getJobs(); const job = state.viec.find((x) => x.id === body.id);
          if (!job?.dung_duoc) {
            if (job?.tinh_trang?.startsWith('dang-')) throw fail(409, 'Việc này do cửa sổ chay-tu-dong.bat chạy, hãy đóng cửa sổ đó để dừng.');
            throw fail(409, 'Việc này không còn chạy.');
          }
          const beat = await readJson(path.join(storeDir, 'nhip.json'), null);
          try {
            if (stopRunner) await stopRunner(beat?.pid);
            else if (process.env.DASHBOARD_KHONG_CHAY_KVAI !== '1' && process.platform === 'win32') await execFileAsync('taskkill', ['/PID', String(beat.pid), '/T', '/F'], { windowsHide: true });
          } catch {
            // taskkill báo lỗi cả khi chỉ một ffmpeg con vừa tự thoát, nên xét máy dựng còn sống thật hay không.
            for (let i = 0; i < 30 && pidAlive(beat?.pid); i++) await new Promise((resolve) => setTimeout(resolve, 100));
            if (pidAlive(beat?.pid)) throw fail(500, 'Chưa dừng được máy dựng. Đợi vài giây rồi bấm Dừng lại.');
          }
          const oldChild = activeChild;
          if (oldChild && oldChild.exitCode === null) {
            await Promise.race([new Promise((resolve) => oldChild.once('exit', resolve)), new Promise((resolve) => setTimeout(resolve, 5000))]);
          }
          await start();
          return json(res, 200, { ok: true });
        }
        if (url.pathname.endsWith('/mo')) {
          const slug = body.slug; if (!isSafeSlug(slug)) throw fail(400, 'Mã video không hợp lệ.');
          const job = (await getJobs()).viec.find((x) => x.slug === slug);
          const choices = [path.join(output, slug, 'goi-dang', 'video-9x16.mp4'), ...(job?.phong_cach ? [path.join(output, slug, `${slug}__${job.phong_cach}.mp4`)] : [])];
          const file = choices.find((x) => fs.existsSync(x)); if (!file) throw fail(404, 'Chưa có tệp video để mở.');
          if (process.env.DASHBOARD_KHONG_MO_APP !== '1') {
            if (openFile) openFile(`/select,"${file}"`, { windowsVerbatimArguments: true });
            else if (process.platform === 'win32') spawn('explorer.exe', [`/select,"${file}"`], { detached: true, stdio: 'ignore', windowsHide: true, windowsVerbatimArguments: true }).unref();
          }
          return json(res, 200, { ok: true });
        }
      }
      return json(res, 404, { ok: false, output: 'Không tìm thấy tuyến.' });
    } catch (e) { return json(res, e.status || 500, { ok: false, output: e.message || 'Có lỗi khi xử lý yêu cầu.' }); }
  }
  return { root, kvaiRoot, inbox, output, storeDir, getJobs, choices, start, handle, serveVideo, reservations };
}

export async function handleXuongRequest(req, res, { service = createXuongService() } = {}) { return service.handle(req, res); }
