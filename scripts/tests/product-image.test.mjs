import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { CUTOUT_IMAGE_KEYS, pickProductDisplayImage } from '../lib/product-image.mjs';

function withImages(fn) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'product-image-'));
  try {
    return fn(root, (relPath) => {
      const absPath = path.join(root, relPath);
      fs.mkdirSync(path.dirname(absPath), { recursive: true });
      fs.writeFileSync(absPath, 'test image');
      return absPath;
    });
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

test('ưu tiên ảnh tách nền theo thứ tự transparent, cutout, cutoutPng, front', () => {
  assert.deepEqual(CUTOUT_IMAGE_KEYS, ['transparent', 'cutout', 'cutoutPng']);
  withImages((root, makeImage) => {
    const transparentAbs = makeImage('transparent.png');
    const cutoutAbs = makeImage('cutout.png');
    makeImage('front.png');

    assert.deepEqual(pickProductDisplayImage({
      front: 'front.png',
      cutout: 'cutout.png',
      transparent: 'transparent.png'
    }, root), {
      key: 'transparent', relPath: 'transparent.png', absPath: transparentAbs, isCutout: true
    });
    assert.equal(pickProductDisplayImage({ cutout: 'cutout.png', front: 'front.png' }, root).key, 'cutout');
    assert.equal(pickProductDisplayImage({ cutoutPng: 'cutout.png', front: 'front.png' }, root).key, 'cutoutPng');
  });
});

test('bỏ qua khóa ưu tiên có đường dẫn nhưng thiếu tệp, rồi chọn khóa kế tiếp', () => {
  withImages((root, makeImage) => {
    const frontAbs = makeImage('front.png');
    assert.deepEqual(pickProductDisplayImage({
      transparent: 'missing.png',
      cutout: '',
      cutoutPng: 42,
      front: 'front.png'
    }, root), {
      key: 'front', relPath: 'front.png', absPath: frontAbs, isCutout: false
    });
  });
});

test('sau các khóa ưu tiên, xét khóa còn lại theo thứ tự đối tượng và không lặp khóa', () => {
  withImages((root, makeImage) => {
    const secondAbs = makeImage('second.png');
    assert.deepEqual(pickProductDisplayImage({
      front: 'missing-front.png',
      second: 'second.png',
      first: 'missing-first.png'
    }, root), {
      key: 'second', relPath: 'second.png', absPath: secondAbs, isCutout: false
    });
  });
});

test('trả null khi không có ảnh và giữ nguyên đường dẫn tuyệt đối', () => {
  withImages((root, makeImage) => {
    assert.equal(pickProductDisplayImage({ transparent: 'missing.png', front: '' }, root), null);
    assert.equal(pickProductDisplayImage(null, root), null);
    const absPath = makeImage('absolute.png');
    assert.deepEqual(pickProductDisplayImage({ front: absPath }, root), {
      key: 'front', relPath: absPath, absPath, isCutout: false
    });
  });
});
