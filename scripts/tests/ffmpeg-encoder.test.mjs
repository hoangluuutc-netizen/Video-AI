import test from 'node:test';
import assert from 'node:assert/strict';
import { detectVideoEncoder, hasFfmpegFilter, QSV_ARGS, VIDEOTOOLBOX_ARGS } from '../lib/ffmpeg-encoder.mjs';

test('ép libx264 qua prefer', () => {
  const enc = detectVideoEncoder({ prefer: 'libx264' });
  assert.equal(enc.name, 'libx264');
  assert.ok(enc.args.includes('libx264'));
});

test('ffmpeg không tồn tại → fallback libx264', () => {
  const enc = detectVideoEncoder({ ffmpeg: 'khong-co-ffmpeg' });
  assert.equal(enc.name, 'libx264');
});

test('hasFfmpegFilter kiểm tra bộ lọc trên ffmpeg thật', () => {
  assert.equal(hasFfmpegFilter('khong-co-ffmpeg', { ffmpeg: 'khong-co-ffmpeg' }), false);
  assert.equal(hasFfmpegFilter('scale'), true);
});

test('darwin thử VideoToolbox trước và Windows giữ QSV', () => {
  const attempts = [];
  const mac = detectVideoEncoder({ platform: 'darwin', probeEncoder: (name) => { attempts.push(name); return name === 'h264_videotoolbox'; } });
  assert.deepEqual(attempts, ['h264_videotoolbox']);
  assert.equal(mac.name, 'h264_videotoolbox');
  assert.deepEqual(mac.args, VIDEOTOOLBOX_ARGS);
  const winAttempts = [];
  const win = detectVideoEncoder({ platform: 'win32', probeEncoder: (name) => { winAttempts.push(name); return name === 'h264_qsv'; } });
  assert.deepEqual(winAttempts, ['h264_qsv']);
  assert.equal(win.name, 'h264_qsv');
  assert.deepEqual(win.args, QSV_ARGS);
});
