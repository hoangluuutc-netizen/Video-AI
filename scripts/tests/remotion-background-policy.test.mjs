import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import {
  backgroundTreatment,
  UNAPPROVED_BACKGROUND_FILTER,
  UNAPPROVED_BACKGROUND_SCALE,
} from '../../studio/src/backgroundPolicy.ts';
import { isFootageTrusted } from '../lib/footage.mjs';

const productAdVideo = await readFile(new URL('../../studio/src/ProductAdVideo.tsx', import.meta.url), 'utf8');

test('approved scenes keep a sharp background', () => {
  assert.equal(backgroundTreatment({ type: 'ai-lifestyle', qcStatus: 'approved' }), 'sharp');
});

test('real footage is sharp only when trusted, regardless of QC status', () => {
  assert.equal(backgroundTreatment({ type: 'real-footage' }), 'blurred');
  assert.equal(backgroundTreatment({ type: 'real-footage', footageTrusted: false }), 'blurred');
  assert.equal(backgroundTreatment({ type: 'real-footage', qcStatus: 'approved' }), 'blurred');
  assert.equal(backgroundTreatment({ type: 'real-footage', footageTrusted: true }), 'sharp');
});

test('pending, rejected, and missing QC status blur AI backgrounds', () => {
  for (const qcStatus of ['pending', 'rejected', undefined]) {
    assert.equal(backgroundTreatment({ type: 'ai-experience', qcStatus }), 'blurred');
  }
});

test('unapproved background treatment uses the locked filter and scale', () => {
  assert.equal(UNAPPROVED_BACKGROUND_FILTER, 'blur(40px) brightness(0.55)');
  assert.equal(UNAPPROVED_BACKGROUND_SCALE, 1.15);
});

test('ProductAdVideo applies the background policy and filter', () => {
  assert.match(productAdVideo, /backgroundTreatment\(scene\)/);
  assert.equal(productAdVideo.match(/filter: backgroundFilter/g)?.length, 2);
  assert.equal(productAdVideo.match(/transform: `scale\(\$\{backgroundScale\}\)`/g)?.length, 2);
  assert.match(productAdVideo, /UNAPPROVED_BACKGROUND_FILTER/);
});

test('footage is trusted only for the campaign product or explicit sample replacement opt-out', () => {
  const campaign = { productId: 'product-1' };
  assert.equal(isFootageTrusted(campaign, { productId: 'product-1' }), true);
  assert.equal(isFootageTrusted(campaign, { productId: '' }), false);
  assert.equal(isFootageTrusted(campaign, { productId: 'product-2' }), false);
  assert.equal(isFootageTrusted(campaign, undefined), false);
  assert.equal(isFootageTrusted({ ...campaign, replaceSampleWithOwnAssets: false }, undefined), true);
});
