import { inflateSync, crc32 } from 'node:zlib';

const PNG_SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

function opaque() {
  return 'opaque';
}

function unfilterRow(row, previous, filter, bytesPerPixel) {
  const decoded = Buffer.allocUnsafe(row.length);
  for (let i = 0; i < row.length; i += 1) {
    const left = i >= bytesPerPixel ? decoded[i - bytesPerPixel] : 0;
    const up = previous?.[i] || 0;
    const upperLeft = previous && i >= bytesPerPixel ? previous[i - bytesPerPixel] : 0;
    let predictor = 0;
    if (filter === 1) predictor = left;
    else if (filter === 2) predictor = up;
    else if (filter === 3) predictor = Math.floor((left + up) / 2);
    else if (filter === 4) {
      const p = left + up - upperLeft;
      const pa = Math.abs(p - left);
      const pb = Math.abs(p - up);
      const pc = Math.abs(p - upperLeft);
      predictor = pa <= pb && pa <= pc ? left : pb <= pc ? up : upperLeft;
    } else if (filter !== 0) return null;
    decoded[i] = (row[i] + predictor) & 0xff;
  }
  return decoded;
}

/** Detect alpha transparency on supported PNGs without adding an image dependency. */
export function detectPngTransparency(input) {
  try {
    const buffer = Buffer.isBuffer(input) ? input : Buffer.from(input);
    if (buffer.length < PNG_SIGNATURE.length || !buffer.subarray(0, 8).equals(PNG_SIGNATURE)) return 'not-png';

    let offset = 8;
    let ihdr = null;
    let sawIdat = false;
    let sawTransparency = false;
    let sawIend = false;
    const idat = [];
    while (offset < buffer.length) {
      if (offset + 12 > buffer.length) return opaque();
      const length = buffer.readUInt32BE(offset);
      const typeStart = offset + 4;
      const dataStart = offset + 8;
      const dataEnd = dataStart + length;
      const chunkEnd = dataEnd + 4;
      if (!Number.isSafeInteger(chunkEnd) || chunkEnd > buffer.length) return opaque();
      const type = buffer.toString('ascii', typeStart, dataStart);
      const data = buffer.subarray(dataStart, dataEnd);
      if (buffer.readUInt32BE(dataEnd) !== crc32(buffer.subarray(typeStart, dataEnd))) return opaque();

      if (type === 'IHDR') {
        if (ihdr || length !== 13) return opaque();
        ihdr = {
          width: data.readUInt32BE(0), height: data.readUInt32BE(4),
          bitDepth: data[8], colorType: data[9], interlace: data[12]
        };
        if (!ihdr.width || !ihdr.height || data[10] !== 0 || data[11] !== 0 || ihdr.interlace > 1) return opaque();
      } else if (type === 'tRNS' && !sawIdat) {
        if (!ihdr) return opaque();
        sawTransparency = true;
      } else if (type === 'IDAT') {
        if (!ihdr) return opaque();
        sawIdat = true;
        idat.push(data);
      } else if (type === 'IEND') {
        if (length !== 0) return opaque();
        sawIend = true;
        break;
      }
      offset = chunkEnd;
    }

    if (!ihdr || !sawIend) return opaque();
    if (sawTransparency) return 'transparent';
    const { width, height, bitDepth, colorType, interlace } = ihdr;
    if (colorType !== 4 && colorType !== 6) return opaque();
    if (bitDepth !== 8 && bitDepth !== 16) return opaque();
    if (interlace === 1) return 'transparent';
    if (!sawIdat) return opaque();

    const channels = colorType === 4 ? 2 : 4;
    const bytesPerSample = bitDepth / 8;
    const bytesPerPixel = channels * bytesPerSample;
    const rowBytes = width * bytesPerPixel;
    const expectedLength = (rowBytes + 1) * height;
    if (!Number.isSafeInteger(expectedLength) || expectedLength <= 0) return opaque();
    const decoded = inflateSync(Buffer.concat(idat), { maxOutputLength: expectedLength });
    if (decoded.length !== expectedLength) return opaque();

    let previous = null;
    const alphaChannel = channels - 1;
    const transparentThreshold = bitDepth === 8 ? 250 : 64250;
    for (let y = 0; y < height; y += 1) {
      const start = y * (rowBytes + 1);
      const row = unfilterRow(decoded.subarray(start + 1, start + 1 + rowBytes), previous, decoded[start], bytesPerPixel);
      if (!row) return opaque();
      if (y === 0 || y === height - 1) {
        for (let x = 0; x < width; x += 1) {
          const alphaOffset = (x * channels + alphaChannel) * bytesPerSample;
          const alpha = bitDepth === 8 ? row[alphaOffset] : row.readUInt16BE(alphaOffset);
          if (alpha < transparentThreshold) return 'transparent';
        }
      } else {
        for (const x of [0, width - 1]) {
          const alphaOffset = (x * channels + alphaChannel) * bytesPerSample;
          const alpha = bitDepth === 8 ? row[alphaOffset] : row.readUInt16BE(alphaOffset);
          if (alpha < transparentThreshold) return 'transparent';
        }
      }
      previous = row;
    }
    return 'opaque';
  } catch {
    return opaque();
  }
}
