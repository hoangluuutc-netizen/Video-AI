import test from 'node:test';
import assert from 'node:assert/strict';
import { deflateSync, crc32 } from 'node:zlib';
import { detectPngTransparency } from '../lib/png-alpha.mjs';

const signature = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

function chunk(type, data) {
  const typeBuffer = Buffer.from(type, 'ascii');
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length);
  const checksum = Buffer.alloc(4);
  checksum.writeUInt32BE(crc32(Buffer.concat([typeBuffer, data])));
  return Buffer.concat([length, typeBuffer, data, checksum]);
}

function paeth(left, up, upperLeft) {
  const p = left + up - upperLeft;
  const pa = Math.abs(p - left);
  const pb = Math.abs(p - up);
  const pc = Math.abs(p - upperLeft);
  return pa <= pb && pa <= pc ? left : pb <= pc ? up : upperLeft;
}

function encodeRow(raw, previous, filter, bpp) {
  const encoded = Buffer.alloc(raw.length);
  for (let i = 0; i < raw.length; i += 1) {
    const left = i >= bpp ? raw[i - bpp] : 0;
    const up = previous?.[i] || 0;
    const upperLeft = previous && i >= bpp ? previous[i - bpp] : 0;
    const predictor = filter === 1 ? left
      : filter === 2 ? up
        : filter === 3 ? Math.floor((left + up) / 2)
          : filter === 4 ? paeth(left, up, upperLeft) : 0;
    encoded[i] = (raw[i] - predictor + 256) & 0xff;
  }
  return Buffer.concat([Buffer.from([filter]), encoded]);
}

function makePng({ width, rows, colorType = 6, bitDepth = 8, filters, interlace = 0, trns = false }) {
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(rows.length, 4);
  header[8] = bitDepth;
  header[9] = colorType;
  header[12] = interlace;
  const channels = colorType === 6 ? 4 : colorType === 4 ? 2 : 3;
  const bpp = channels * bitDepth / 8;
  const encodedRows = [];
  let previous = null;
  rows.forEach((row, index) => {
    encodedRows.push(encodeRow(row, previous, filters?.[index] || 0, bpp));
    previous = row;
  });
  const chunks = [chunk('IHDR', header)];
  if (trns) chunks.push(chunk('tRNS', Buffer.from([0, 0])));
  chunks.push(chunk('IDAT', deflateSync(Buffer.concat(encodedRows))), chunk('IEND', Buffer.alloc(0)));
  return Buffer.concat([signature, ...chunks]);
}

function rgbaRow(pixels, bitDepth = 8) {
  const row = Buffer.alloc(pixels.length * 4 * bitDepth / 8);
  pixels.forEach(([r, g, b, a], index) => {
    const offset = index * 4 * bitDepth / 8;
    if (bitDepth === 8) row.set([r, g, b, a], offset);
    else [r, g, b, a].forEach((value, channel) => row.writeUInt16BE(value, offset + channel * 2));
  });
  return row;
}

test('RGBA transparent border and opaque RGBA/RGB images are detected', () => {
  assert.equal(detectPngTransparency(makePng({ width: 2, rows: [
    rgbaRow([[1, 2, 3, 0], [1, 2, 3, 255]]),
    rgbaRow([[1, 2, 3, 255], [1, 2, 3, 255]])
  ] })), 'transparent');
  assert.equal(detectPngTransparency(makePng({ width: 2, rows: [
    rgbaRow([[1, 2, 3, 255], [1, 2, 3, 255]])
  ] })), 'opaque');
  assert.equal(detectPngTransparency(makePng({ width: 1, rows: [Buffer.from([1, 2, 3])], colorType: 2 })), 'opaque');
});

test('tRNS, 16-bit alpha and Adam7 alpha channel are treated as transparent', () => {
  assert.equal(detectPngTransparency(makePng({ width: 1, rows: [Buffer.from([1, 2, 3])], colorType: 2, trns: true })), 'transparent');
  assert.equal(detectPngTransparency(makePng({ width: 1, rows: [rgbaRow([[1, 2, 3, 0]], 16)], bitDepth: 16 })), 'transparent');
  assert.equal(detectPngTransparency(makePng({ width: 1, rows: [rgbaRow([[1, 2, 3, 255]])], interlace: 1 })), 'transparent');
});

test('Sub, Up and Paeth filtering are reversed before checking border alpha', () => {
  const opaqueRow = rgbaRow([[1, 2, 3, 255], [4, 5, 6, 255], [7, 8, 9, 255]]);
  const transparentRow = rgbaRow([[1, 2, 3, 0], [4, 5, 6, 255], [7, 8, 9, 255]]);
  const image = makePng({
    width: 3,
    rows: [opaqueRow, opaqueRow, transparentRow],
    filters: [1, 2, 4]
  });
  assert.equal(detectPngTransparency(image), 'transparent');
});

test('non-PNG and truncated or corrupted PNG data never throw', () => {
  assert.equal(detectPngTransparency(Buffer.from('not an image')), 'not-png');
  assert.equal(detectPngTransparency(Buffer.from([0x89, 0x50, 0x4e])), 'not-png');
  const valid = makePng({ width: 1, rows: [rgbaRow([[1, 2, 3, 255]])] });
  assert.equal(detectPngTransparency(valid.subarray(0, valid.length - 3)), 'opaque');
  const corrupted = Buffer.from(valid);
  corrupted[corrupted.length - 5] ^= 0xff;
  assert.equal(detectPngTransparency(corrupted), 'opaque');
});
