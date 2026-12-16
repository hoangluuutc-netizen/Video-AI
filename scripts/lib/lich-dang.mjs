import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { spawn } from 'node:child_process';
import { pipeline } from 'node:stream/promises';

const SLUG = /^[a-z0-9][a-z0-9-]*$/;
const CHANNELS = new Set(['tiktok', 'facebook']);
const STATUSES = new Set(['chua-duyet', 'da-duyet', 'da-hen', 'da-dang', 'bo-qua']);
const PAGES = Object.freeze({
  tiktok: 'https://www.tiktok.com/tiktokstudio/upload',
  facebook: 'https://business.facebook.com/latest/reels_composer',
  facebook_lich: 'https://business.facebook.com/latest/content_calendar'
});

function failure(status, message) {
  const error = new Error(message);
  error.status = status;
  return error;
}
function hash(data) { return crypto.createHash('sha256').update(data).digest('hex'); }
function readJson(file) { return JSON.parse(fs.readFileSync(file, 'utf8')); }
function validSlug(slug) { return typeof slug === 'string' && SLUG.test(slug) && !slug.startsWith('_'); }
function fileFingerprint(file, withHash = true) {
  const stat = fs.statSync(file);
  return { kich_thuoc: stat.size, mtime: stat.mtimeMs, ...(withHash ? { sha256: hash(fs.readFileSync(file)) } : {}) };
}
function cleanText(value) { return String(value ?? '').replace(/\s+/g, ' ').trim(); }
function channelLabel(channel) { return channel === 'tiktok' ? 'TikTok' : 'Facebook'; }

function strictDateTime(value) {
  if (typeof value !== 'string') throw failure(400, 'Giờ đăng không hợp lệ.');
  let date;
  const local = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value);
  if (local) {
    const [, yy, mm, dd, hh, mi] = local.map(Number);
    date = new Date(Date.UTC(yy, mm - 1, dd, hh - 7, mi));
    const vn = new Date(date.getTime() + 7 * 60 * 60 * 1000);
    if (vn.getUTCFullYear() !== yy || vn.getUTCMonth() !== mm - 1 || vn.getUTCDate() !== dd || vn.getUTCHours() !== hh || vn.getUTCMinutes() !== mi) {
      throw failure(400, 'Ngày hoặc giờ đăng không hợp lệ.');
    }
  } else if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:Z|[+-]\d{2}:\d{2})$/.test(value)) {
    date = new Date(value);
    if (!Number.isFinite(date.getTime())) throw failure(400, 'Ngày hoặc giờ đăng không hợp lệ.');
    const canonical = date.toISOString().replace(/\.\d{3}Z$/, 'Z');
    const inputNoFraction = value.replace(/\.\d{1,3}(?=Z|[+-])/, '');
    if (canonical !== inputNoFraction.replace(/\+00:00$/, 'Z')) {
      // ISO offsets may be written in local wall time; Date.parse still validates the calendar components.
      const parts = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})/.exec(value);
      if (!parts) throw failure(400, 'Ngày hoặc giờ đăng không hợp lệ.');
      const [, y, m, d, h, min, s] = parts.map(Number);
      const wall = new Date(Date.UTC(y, m - 1, d, h, min, s));
      if (wall.getUTCFullYear() !== y || wall.getUTCMonth() !== m - 1 || wall.getUTCDate() !== d || wall.getUTCHours() !== h || wall.getUTCMinutes() !== min || wall.getUTCSeconds() !== s) {
        throw failure(400, 'Ngày hoặc giờ đăng không hợp lệ.');
      }
    }
  } else throw failure(400, 'Giờ đăng cần YYYY-MM-DDTHH:mm theo giờ Việt Nam hoặc ISO có múi giờ.');
  const vn = new Date(date.getTime() + 7 * 60 * 60 * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  return `${vn.getUTCFullYear()}-${pad(vn.getUTCMonth() + 1)}-${pad(vn.getUTCDate())}T${pad(vn.getUTCHours())}:${pad(vn.getUTCMinutes())}:${pad(vn.getUTCSeconds())}+07:00`;
}

function extractReport(text, channel) {
  const sections = new Map();
  let section = '';
  for (const line of String(text || '').split(/\r?\n/)) {
    const heading = /^##\s+(.+?)\s*$/.exec(line);
    if (heading) { section = heading[1].normalize('NFC').toLowerCase(); sections.set(section, sections.get(section) || []); }
    else if (section) sections.get(section).push(line.trim());
  }
  const inSection = (name) => [...sections].find(([key]) => key.includes(name))?.[1] || [];
  const scoped = (line) => {
    const end = /[—–-]\s*(TikTok|Facebook)\s*$/i.exec(line);
    return !end || end[1].toLowerCase() === channel;
  };
  const blocked = [];
  const warnings = [];
  for (const line of inSection('từ ngữ quảng cáo')) {
    if (!scoped(line)) continue;
    const match = /^-\s*(CHẶN|CẢNH BÁO):\s*[“"']([^”"']+)[”"']/i.exec(line);
    if (!match) continue;
    const word = cleanText(match[2]);
    (match[1].toUpperCase() === 'CHẶN' ? blocked : warnings).push(word);
  }
  const numbers = [];
  for (const line of inSection('số và giá')) {
    const bullet = /^-\s+(.+)$/.exec(line);
    if (!bullet) continue;
    if (/không phát hiện/i.test(line)) continue;
    let value = cleanText(bullet[1].replace(/^\d{2}:\d{2}:\d{2}[,.]\d+\s*[—–-]\s*/, '').replace(/\s*\(phụ đề\)\s*$/i, ''));
    if (!value) continue;
    const scoped = /^(TikTok|Facebook):\s*/i.exec(value);
    if (scoped && scoped[1].toLowerCase() !== channel) continue;
    if (scoped) value = cleanText(value.slice(scoped[0].length));
    if (value && !numbers.includes(value)) numbers.push(value);
  }
  const failures = inSection('tự kiểm').filter((line) => /^[-*]\s*TRƯỢT:/i.test(line)).map((line) => cleanText(line.replace(/^[-*]\s*TRƯỢT:\s*/, '')));
  const machine = inSection('tự kiểm').find((line) => /^[-*]\s*Chữ đăng bài:\s*máy tự cắt/i.test(line));
  const uniqueNumbers = [...new Set(numbers)].filter((value, _index, list) => !list.some((other) => other !== value && ` ${other} `.includes(` ${value} `)));
  return { blocked: [...new Set(blocked)].sort(), warnings: [...new Set(warnings)], numbers: uniqueNumbers.slice(0, 5), failures, machineCaption: Boolean(machine) };
}

function confirmations(report, channel) {
  const list = [
    { ma: 'da_xem', cau: 'Tôi đã xem hết video và đọc lại chữ đăng bài.' },
    { ma: 'rieng_tu', cau: 'Hình không lộ số thẻ, giấy tờ, địa chỉ hay mặt người chưa đồng ý.' }
  ];
  if (report.numbers.length) list.push({ ma: 'so_gia', cau: `Số và giá đúng tại ngày đăng: ${report.numbers.join('; ')}.` });
  if (report.warnings.length) list.push({ ma: 'giay_to', cau: `Tôi có giấy tờ cho: ${report.warnings.map((x) => `“${x}”`).join(', ')}.` });
  if (report.failures.length) list.push({ ma: 'tu_kiem', cau: `Tôi đã xem lại mục máy tự kiểm không đạt: ${report.failures.join('; ')}.` });
  return list;
}

export function createLichDangService({ root = process.cwd(), now = () => new Date() } = {}) {
  const outputRoot = path.resolve(root, 'dung-video', 'thanh-pham');
  const ledgerPath = path.join(outputRoot, '_lich-dang', 'lich.json');
  let ledgerError = null;

  function loadLedger() {
    ledgerError = null;
    if (!fs.existsSync(ledgerPath)) return { version: 1, bai: {} };
    try {
      const data = readJson(ledgerPath);
      if (data?.version !== 1 || !data.bai || typeof data.bai !== 'object' || Array.isArray(data.bai)) throw new Error('invalid');
      for (const row of Object.values(data.bai)) if (!row || !STATUSES.has(row.trang_thai) || !Array.isArray(row.lich_su)) throw new Error('invalid');
      return data;
    } catch {
      ledgerError = 'Sổ lịch đăng hỏng hoặc không đúng dạng.';
      return { version: 1, bai: {} };
    }
  }
  function assertWritable(data) { if (ledgerError) throw failure(409, 'Sổ lịch đăng hỏng; không thể ghi để tránh ghi đè dữ liệu.'); }
  function saveLedger(data) {
    fs.mkdirSync(path.dirname(ledgerPath), { recursive: true });
    const temp = path.join(path.dirname(ledgerPath), `.lich-${process.pid}-${crypto.randomBytes(5).toString('hex')}.tmp`);
    try {
      fs.writeFileSync(temp, `${JSON.stringify(data, null, 2)}\n`, 'utf8');
      if (fs.existsSync(ledgerPath)) fs.copyFileSync(ledgerPath, `${ledgerPath}.bak`);
      fs.renameSync(temp, ledgerPath);
    } catch (error) {
      try { fs.unlinkSync(temp); } catch {}
      throw error;
    }
  }
  function key(slug, channel) { return `${slug}|${channel}`; }
  function validate(slug, channel) {
    if (!validSlug(slug)) throw failure(400, 'Mã bài không hợp lệ.');
    if (!CHANNELS.has(channel)) throw failure(400, 'Kênh không hợp lệ.');
  }
  function packageFor(slug) {
    const dir = path.join(outputRoot, slug);
    if (!fs.existsSync(dir)) return null;
    try {
      const rootReal = fs.realpathSync(outputRoot);
      const dirReal = fs.realpathSync(dir);
      if (!dirReal.startsWith(rootReal + path.sep)) return null;
      const pack = path.join(dirReal, 'goi-dang');
      const video = path.join(pack, 'video-9x16.mp4');
      const report = path.join(pack, 'kiem-tra.md');
      if (!fs.existsSync(video) || !fs.statSync(video).isFile() || !fs.existsSync(report) || !fs.statSync(report).isFile()) return null;
      for (const file of [pack, video, report]) if (!fs.realpathSync(file).startsWith(dirReal + path.sep)) return null;
      return { dir: dirReal, pack, video, report };
    } catch { return null; }
  }
  function listing() {
    if (!fs.existsSync(outputRoot)) return [];
    let entries;
    try { entries = fs.readdirSync(outputRoot, { withFileTypes: true }); } catch { return []; }
    return entries.filter((entry) => entry.isDirectory() && !entry.name.startsWith('_') && validSlug(entry.name))
      .map((entry) => ({ slug: entry.name, package: packageFor(entry.name) }))
      .filter((entry) => entry.package)
      .sort((a, b) => fs.statSync(b.package.dir).mtimeMs - fs.statSync(a.package.dir).mtimeMs);
  }
  function fingerprints(pack, channel, previous, forceHash = false) {
    const videoFiles = {};
    const oldVideo = previous?.duyet?.van_tay?.video || {};
    for (const [ratio, filename] of [['9x16', 'video-9x16.mp4'], ['4x5', 'video-4x5.mp4']]) {
      const file = path.join(pack, filename);
      if (!fs.existsSync(file) || !fs.statSync(file).isFile()) continue;
      const old = oldVideo[ratio];
      const stat = fs.statSync(file);
      const unchangedMetadata = old && old.kich_thuoc === stat.size && old.mtime === stat.mtimeMs;
      const fp = fileFingerprint(file, forceHash || Boolean(old && !unchangedMetadata));
      if (unchangedMetadata && !forceHash) fp.sha256 = old.sha256;
      videoFiles[ratio] = fp;
    }
    const captionPath = path.join(pack, `caption-${channel}.txt`);
    const captionHash = fs.existsSync(captionPath) && fs.statSync(captionPath).isFile() ? hash(fs.readFileSync(captionPath)) : null;
    const report = extractReport(fs.readFileSync(path.join(pack, 'kiem-tra.md'), 'utf8'), channel);
    const version = hash(JSON.stringify({ videos: Object.fromEntries(Object.entries(videoFiles).map(([k, v]) => [k, [v.kich_thuoc, v.mtime]])), captionHash, blocked: report.blocked })).slice(0, 20);
    return { videoFiles, captionHash, report, version, captionPath };
  }
  function effectiveRecord(record, current) {
    if (!record) return { trang_thai: 'chua-duyet', ly_do: null, gio_dang: null, link: null, duyet: null };
    if (!['da-duyet', 'da-hen', 'da-dang'].includes(record.trang_thai)) return { ...record, ly_do: null };
    if (!record.duyet?.van_tay) {
      if (record.trang_thai === 'da-dang') return { ...record, ly_do: null };
      if (record.trang_thai === 'da-hen') return { ...record, ly_do: 'Bản đã hẹn trên nền tảng là bản cũ.' };
      return { ...record, trang_thai: 'chua-duyet', ly_do: 'Video hoặc chữ đã đổi sau khi duyệt.' };
    }
    const saved = record.duyet.van_tay;
    const previousNames = Object.keys(saved.video || {}).sort();
    const currentNames = Object.keys(current.videoFiles).sort();
    const unchanged = JSON.stringify(previousNames) === JSON.stringify(currentNames) && Object.entries(current.videoFiles).every(([name, fp]) => {
      const old = saved.video?.[name];
      return Boolean(old && old.kich_thuoc === fp.kich_thuoc && old.sha256 === fp.sha256);
    }) && saved.caption_sha256 === current.captionHash && JSON.stringify(saved.chan || []) === JSON.stringify(current.report.blocked);
    if (unchanged || record.trang_thai === 'da-dang') return { ...record, ly_do: null };
    if (record.trang_thai === 'da-hen') return { ...record, ly_do: 'Bản đã hẹn trên nền tảng là bản cũ.' };
    return { ...record, trang_thai: 'chua-duyet', ly_do: 'Video hoặc chữ đã đổi sau khi duyệt.' };
  }
  function nameMap() {
    const file = path.join(outputRoot, '_tu-dong', 'so-viec.json');
    try {
      const data = readJson(file);
      return new Map((Array.isArray(data.viec) ? data.viec : []).filter((x) => validSlug(x.slug) && typeof x.nguon === 'string').map((x) => [x.slug, x.nguon]));
    } catch { return new Map(); }
  }
  function get() {
    const ledger = loadLedger();
    const names = nameMap();
    const packages = listing();
    const rows = [];
    for (const { slug, package: pack } of packages) {
      const channels = {};
      for (const channel of CHANNELS) {
        const state = ledger.bai[key(slug, channel)];
        const current = fingerprints(pack.pack, channel, state);
        const active = effectiveRecord(state, current);
        const caption = current.captionPath && current.captionHash ? fs.readFileSync(current.captionPath, 'utf8').trim() : '';
        const blockers = current.report.blocked;
        channels[channel] = {
          trang_thai: active.trang_thai,
          ly_do: active.ly_do,
          gio_dang: active.gio_dang ?? null,
          link: active.link ?? null,
          phien_ban: current.version,
          can_xac_nhan: confirmations(current.report, channel),
          chan: blockers,
          ly_do_chan: active.duyet?.ly_do_chan ?? null,
          canh_bao: [...current.report.warnings.map((x) => `Cần giấy tờ chứng minh: “${x}”.`), ...(active.ly_do ? [active.ly_do] : [])],
          _caption: caption,
          _report: current.report,
          _record: active,
          _fingerprints: current
        };
      }
      const videoStat = fs.statSync(path.join(pack.pack, 'video-9x16.mp4'));
      rows.push({ slug, ten: names.get(slug) || slug, tao_luc: videoStat.mtime.toISOString(), _mtime: videoStat.mtimeMs, co_anh_bia: fs.existsSync(path.join(pack.pack, 'anh-bia.png')), co_4x5: Boolean(channels.facebook._fingerprints.videoFiles['4x5']), chu_may_cat: channels.tiktok._report.machineCaption, kenh: channels });
    }
    rows.sort((a, b) => b._mtime - a._mtime);
    const bySlug = new Map(rows.map((x) => [x.slug, x]));
    const schedule = [];
    for (const [recordKey, record] of Object.entries(ledger.bai)) {
      const [slug, channel] = recordKey.split('|');
      if (!validSlug(slug) || !CHANNELS.has(channel) || !record.gio_dang || record.trang_thai === 'bo-qua') continue;
      const row = bySlug.get(slug);
      if (!row && !['da-hen', 'da-dang'].includes(record.trang_thai)) continue;
      const active = row ? row.kenh[channel]._record : record;
      if (active.trang_thai === 'bo-qua' || !active.gio_dang) continue;
      schedule.push({ slug, ten: row?.ten || slug, kenh: channel, trang_thai: active.trang_thai, gio_dang: active.gio_dang, mat_goi: !row, qua_gio: active.trang_thai !== 'da-dang' && Date.parse(active.gio_dang) < now().getTime(), trung_gio: false, canh_bao: active.ly_do ? [active.ly_do] : [] });
    }
    schedule.sort((a, b) => Date.parse(a.gio_dang) - Date.parse(b.gio_dang));
    for (const item of schedule) {
      const far = (Date.parse(item.gio_dang) - now().getTime()) / 86400000;
      if (item.kenh === 'tiktok' && far > 10) item.canh_bao.push('TikTok thường chỉ cho hẹn trước khoảng 10 ngày.');
      if (item.kenh === 'facebook' && far > 29) item.canh_bao.push('Facebook chỉ cho hẹn trước tối đa 29 ngày.');
      if (item.trang_thai !== 'da-dang' && schedule.some((other) => other !== item && other.kenh === item.kenh && other.trang_thai !== 'da-dang' && Math.abs(Date.parse(other.gio_dang) - Date.parse(item.gio_dang)) < 3600000)) item.trung_gio = true;
    }
    const latest = (channel) => {
      const newest = schedule.filter((x) => x.kenh === channel).sort((a, b) => Date.parse(b.gio_dang) - Date.parse(a.gio_dang))[0];
      return newest ? new Date(Date.parse(newest.gio_dang) + 7 * 3600000).toISOString().slice(11, 16) : null;
    };
    const result = {
      ok: true,
      bai: rows.map(({ slug, ten, tao_luc, co_anh_bia, co_4x5, chu_may_cat, kenh }) => ({ slug, ten, tao_luc, co_anh_bia, co_4x5, chu_may_cat, kenh: Object.fromEntries(Object.entries(kenh).map(([channel, value]) => [channel, Object.fromEntries(Object.entries(value).filter(([k]) => !k.startsWith('_')))])) })),
      lich: schedule,
      gio_gan_nhat: { tiktok: latest('tiktok'), facebook: latest('facebook') },
      trang: { ...PAGES },
      loi: ledgerError
    };
    return result;
  }
  function getInternal(slug, channel, forWrite = false) {
    const ledger = loadLedger();
    if (forWrite) assertWritable(ledger);
    validate(slug, channel);
    const record = ledger.bai[key(slug, channel)];
    const pack = packageFor(slug);
    if (!pack) {
      if (record && ['da-hen', 'da-dang'].includes(record.trang_thai)) return { ledger, record, pack: null, active: record };
      throw failure(404, 'Không tìm thấy gói đăng.');
    }
    const current = fingerprints(pack.pack, channel, record);
    return { ledger, record, pack, current, active: effectiveRecord(record, current) };
  }
  function commit(ledger, slug, channel, next, from) {
    const k = key(slug, channel);
    const old = ledger.bai[k];
    const history = old?.lich_su || [];
    if (from !== next.trang_thai) history.push({ luc: now().toISOString(), tu: from, den: next.trang_thai });
    next.lich_su = history.slice(-20);
    ledger.bai[k] = next;
    saveLedger(ledger);
    return next;
  }
  function publicChannel(slug, channel) {
    const row = get().bai.find((item) => item.slug === slug);
    if (row) return row.kenh[channel];
    const active = loadLedger().bai[key(slug, channel)] || { trang_thai: 'chua-duyet' };
    return {
      trang_thai: active.trang_thai, ly_do: active.ly_do ?? null, gio_dang: active.gio_dang ?? null, link: active.link ?? null,
      phien_ban: null, can_xac_nhan: [], chan: [], ly_do_chan: active.duyet?.ly_do_chan ?? null,
      canh_bao: active.ly_do ? [active.ly_do] : []
    };
  }
  function duyet(input) {
    const { slug, kenh, phien_ban: version, xac_nhan = [], ly_do_chan } = input || {};
    const ctx = getInternal(slug, kenh, true);
    assertWritable(ctx.ledger);
    if (!ctx.pack) throw failure(404, 'Không tìm thấy gói đăng.');
    if (ctx.current.version !== version) throw failure(409, 'Video hoặc chữ vừa đổi, hãy xem lại.');
    if (!ctx.current.captionHash || !fs.readFileSync(ctx.current.captionPath, 'utf8').trim()) throw failure(409, `Chưa có chữ đăng bài cho ${channelLabel(kenh)}.`);
    const required = confirmations(ctx.current.report, kenh);
    const accepted = new Set(Array.isArray(xac_nhan) ? xac_nhan.filter((x) => typeof x === 'string') : []);
    const missing = required.filter((x) => !accepted.has(x.ma));
    if (missing.length) throw failure(400, `Cần xác nhận: ${missing.map((x) => x.cau).join(' ')}`);
    let reason = null;
    if (ctx.current.report.blocked.length) {
      reason = typeof ly_do_chan === 'string' ? ly_do_chan.trim().replace(/\s+/g, ' ') : '';
      if (reason.length < 15) throw failure(409, `Có cụm quảng cáo bị chặn: ${ctx.current.report.blocked.map((x) => `“${x}”`).join(', ')}. Sửa video/chữ, hoặc ghi rõ giấy tờ chứng minh.`);
      if (reason.length > 500) throw failure(400, 'Lý do giấy tờ tối đa 500 ký tự.');
    }
    const from = ctx.active.trang_thai;
    const changedSchedule = from === 'da-hen' && Boolean(ctx.active.ly_do);
    if (from !== 'chua-duyet' && !changedSchedule) throw failure(409, 'Chỉ bài chưa duyệt hoặc bài đã đổi sau khi hẹn mới có thể duyệt.');
    const record = {
      ...(ctx.record || {}), trang_thai: 'da-duyet', gio_dang: ctx.record?.gio_dang ?? null, link: ctx.record?.link ?? null,
      duyet: { luc: now().toISOString(), xac_nhan: required.map((x) => x.ma), ly_do_chan: reason, van_tay: { video: fingerprints(ctx.pack.pack, kenh, ctx.record, true).videoFiles, caption_sha256: ctx.current.captionHash, chan: ctx.current.report.blocked } }
    };
    commit(ctx.ledger, slug, kenh, record, from);
    return publicChannel(slug, kenh);
  }
  function datGio({ slug, kenh, gio_dang }) {
    const ctx = getInternal(slug, kenh, true);
    const status = ctx.active.trang_thai;
    if (['da-dang', 'bo-qua'].includes(status)) throw failure(409, 'Không thể sửa giờ ở trạng thái này.');
    if (status === 'da-hen' && (gio_dang === null || gio_dang === undefined || gio_dang === '')) throw failure(409, 'Bài đã hẹn phải giữ giờ đăng; hãy đổi trạng thái trước.');
    if (gio_dang === null || gio_dang === '') {
      if (gio_dang !== null) throw failure(400, 'Giờ đăng phải là chuỗi hoặc để trống.');
    }
    const normalized = gio_dang == null ? null : strictDateTime(gio_dang);
    const from = status;
    const next = { ...(ctx.record || {}), trang_thai: status, gio_dang: normalized, link: ctx.record?.link ?? null, duyet: ctx.record?.duyet ?? null };
    commit(ctx.ledger, slug, kenh, next, from);
    return publicChannel(slug, kenh);
  }
  function validateLink(channel, value) {
    if (value == null || value === '') return null;
    let url;
    try { url = new URL(value); } catch { throw failure(400, 'Liên kết trang không hợp lệ.'); }
    const host = url.hostname.toLowerCase();
    const valid = url.protocol === 'https:' && (channel === 'tiktok' ? (host === 'tiktok.com' || host.endsWith('.tiktok.com')) : (host === 'facebook.com' || host.endsWith('.facebook.com') || host === 'fb.watch' || host.endsWith('.fb.watch')));
    if (!valid) throw failure(400, 'Link chưa đúng. Hãy dán link bài đăng trên TikTok hoặc Facebook, bắt đầu bằng https://.');
    return url.href;
  }
  const transitions = {
    'chua-duyet': new Set(['bo-qua']), 'da-duyet': new Set(['da-hen', 'da-dang', 'chua-duyet', 'bo-qua']),
    'da-hen': new Set(['da-dang', 'da-duyet']), 'da-dang': new Set(['da-duyet']), 'bo-qua': new Set(['chua-duyet'])
  };
  const statusLabel = (status) => ({ 'chua-duyet': 'Chưa duyệt', 'da-duyet': 'Đã duyệt', 'da-hen': 'Đã hẹn giờ', 'da-dang': 'Đã đăng', 'bo-qua': 'Bỏ qua' })[status] || 'trạng thái này';
  function chuyenTrangThai({ slug, kenh, trang_thai, gio_dang, link }) {
    const ctx = getInternal(slug, kenh, true);
    if (!STATUSES.has(trang_thai)) throw failure(400, 'Mã trạng thái không hợp lệ.');
    const from = ctx.active.trang_thai;
    if (!transitions[from]?.has(trang_thai)) throw failure(409, `Không thể chuyển từ ${statusLabel(from)} sang ${statusLabel(trang_thai)}.`);
    let time = ctx.record?.gio_dang ?? null;
    if (trang_thai === 'da-hen') {
      if (gio_dang !== undefined) time = strictDateTime(gio_dang);
      if (!time) throw failure(400, 'Hãy chọn giờ đăng trước khi đánh dấu đã hẹn.');
    } else if (gio_dang !== undefined) time = gio_dang === null ? null : strictDateTime(gio_dang);
    const next = { ...(ctx.record || {}), trang_thai, gio_dang: time, link: link === undefined ? (ctx.record?.link ?? null) : validateLink(kenh, link), duyet: ctx.record?.duyet ?? null };
    commit(ctx.ledger, slug, kenh, next, from);
    return publicChannel(slug, kenh);
  }
  function xacDinhMo({ slug, kenh, tep }) {
    const ctx = getInternal(slug, kenh);
    if (!['da-duyet', 'da-hen'].includes(ctx.active.trang_thai)) throw failure(409, 'Chỉ bài đã duyệt hoặc đã hẹn mới được mở để đăng.');
    if (ctx.active.trang_thai === 'da-hen' && ctx.active.ly_do) throw failure(409, 'Video hoặc chữ đã đổi sau khi duyệt. Hãy duyệt lại trước khi đăng.');
    if (!['9x16', '4x5'].includes(tep) || (kenh === 'tiktok' && tep !== '9x16')) throw failure(400, 'Tỉ lệ video không hợp lệ cho kênh này.');
    if (!ctx.pack) throw failure(404, 'Không tìm thấy gói đăng.');
    const videoPath = path.join(ctx.pack.pack, `video-${tep}.mp4`);
    if (!fs.existsSync(videoPath) || !fs.statSync(videoPath).isFile()) throw failure(404, 'Chưa có video với tỉ lệ này.');
    const captionPath = path.join(ctx.pack.pack, `caption-${kenh}.txt`);
    const caption = fs.existsSync(captionPath) ? fs.readFileSync(captionPath, 'utf8') : '';
    return { url: PAGES[kenh], caption, tep, videoPath };
  }
  return { get, duyet, datGio, chuyenTrangThai, normalizeGio: strictDateTime, validateLink, xacDinhMo, outputRoot, ledgerPath };
}

function sendJson(res, status, payload) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  res.end(JSON.stringify(payload));
}
function streamFile(file, options, res) {
  return pipeline(fs.createReadStream(file, options), res);
}

export async function handleLichDangRequest(req, res, { root = process.cwd(), service = createLichDangService({ root }), readBody, send = sendJson, openFile } = {}) {
  const url = new URL(req.url || '/', 'http://localhost');
  const isApi = url.pathname === '/api/lich-dang' || url.pathname.startsWith('/api/lich-dang/');
  if (!isApi) return false;
  try {
    if (req.method === 'GET' && url.pathname === '/api/lich-dang') return send(res, 200, service.get());
    if (req.method === 'GET' && url.pathname === '/api/lich-dang/video') {
      const slug = url.searchParams.get('slug') || '';
      const tep = url.searchParams.get('tep') || '';
      if (!validSlug(slug) || !['9x16', '4x5'].includes(tep)) return send(res, 400, { ok: false, output: 'Yêu cầu không hợp lệ.' });
      const pack = path.join(service.outputRoot, slug, 'goi-dang');
      const file = path.join(pack, `video-${tep}.mp4`);
      if (!fs.existsSync(file) || !fs.statSync(file).isFile()) return send(res, 404, { ok: false, output: 'Chưa có video.' });
      const outputReal = fs.realpathSync(service.outputRoot);
      const packReal = fs.realpathSync(pack);
      if (!packReal.startsWith(outputReal + path.sep) || !fs.realpathSync(file).startsWith(packReal + path.sep)) return send(res, 404, { ok: false, output: 'Chưa có video.' });
      const stat = fs.statSync(file);
      const range = req.headers?.range;
      res.setHeader?.('Cache-Control', 'no-store');
      res.setHeader?.('Accept-Ranges', 'bytes');
      res.setHeader?.('Content-Type', 'video/mp4');
      if (range) {
        const match = /^bytes=(\d*)-(\d*)$/.exec(range);
        if (!match || (!match[1] && !match[2])) {
          res.writeHead(416, { 'Content-Range': `bytes */${stat.size}`, 'Cache-Control': 'no-store' }); return res.end();
        }
        let start, end;
        if (!match[1]) { const suffix = Number(match[2]); start = Math.max(0, stat.size - suffix); end = stat.size - 1; }
        else { start = Number(match[1]); end = match[2] ? Number(match[2]) : stat.size - 1; }
        if (start >= stat.size || end < start) { res.writeHead(416, { 'Content-Range': `bytes */${stat.size}`, 'Cache-Control': 'no-store' }); return res.end(); }
        end = Math.min(end, stat.size - 1);
        res.writeHead(206, { 'Content-Range': `bytes ${start}-${end}/${stat.size}`, 'Content-Length': end - start + 1, 'Cache-Control': 'no-store', 'Accept-Ranges': 'bytes', 'Content-Type': 'video/mp4' });
        return await streamFile(file, { start, end }, res);
      }
      res.writeHead(200, { 'Content-Length': stat.size, 'Cache-Control': 'no-store', 'Accept-Ranges': 'bytes', 'Content-Type': 'video/mp4' });
      return await streamFile(file, undefined, res);
    }
    if (req.method !== 'POST' || !['/api/lich-dang/duyet', '/api/lich-dang/gio', '/api/lich-dang/trang-thai', '/api/lich-dang/mo'].includes(url.pathname)) return send(res, 404, { ok: false, output: 'Không tìm thấy tuyến.' });
    let body;
    try { body = await readBody(req); } catch { throw failure(400, 'Yêu cầu không hợp lệ.'); }
    if (!body || typeof body !== 'object' || Array.isArray(body)) throw failure(400, 'Yêu cầu không hợp lệ.');
    if (url.pathname.endsWith('/duyet')) return send(res, 200, { ok: true, ...service.duyet(body) });
    if (url.pathname.endsWith('/gio')) return send(res, 200, { ok: true, ...service.datGio(body) });
    if (url.pathname.endsWith('/trang-thai')) return send(res, 200, { ok: true, ...service.chuyenTrangThai(body) });
    const opened = service.xacDinhMo(body);
    if (process.env.DASHBOARD_KHONG_MO_APP !== '1') {
      const pathArg = `/select,"${opened.videoPath}"`;
      if (openFile) openFile(pathArg);
      else spawn('explorer.exe', [pathArg], { windowsVerbatimArguments: true, detached: true, stdio: 'ignore' }).unref();
    }
    const item = service.get().bai.find((row) => row.slug === body.slug);
    return send(res, 200, { ok: true, ...(item?.kenh?.[body.kenh] || {}), url: opened.url, caption: opened.caption, tep: opened.tep });
  } catch (error) {
    if (res.destroyed || res.headersSent) return;
    return send(res, error.status || 500, { ok: false, output: error.message });
  }
}

export const LICH_DANG_PAGES = PAGES;
