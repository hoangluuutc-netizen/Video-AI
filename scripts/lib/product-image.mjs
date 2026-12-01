import fs from 'node:fs';
import path from 'node:path';

export const CUTOUT_IMAGE_KEYS = Object.freeze(['transparent', 'cutout', 'cutoutPng']);

export function pickProductDisplayImage(referenceImages = {}, root = process.cwd()) {
  if (!referenceImages || typeof referenceImages !== 'object' || Array.isArray(referenceImages)) {
    return null;
  }

  const preferredKeys = [...CUTOUT_IMAGE_KEYS, 'front'];
  const keys = [...preferredKeys, ...Object.keys(referenceImages).filter((key) => !preferredKeys.includes(key))];
  const seen = new Set();

  for (const key of keys) {
    if (seen.has(key)) continue;
    seen.add(key);

    const relPath = referenceImages[key];
    if (typeof relPath !== 'string' || relPath.length === 0) continue;
    const absPath = path.isAbsolute(relPath) ? relPath : path.resolve(root, relPath);
    if (!fs.existsSync(absPath)) continue;

    return {
      key,
      relPath,
      absPath,
      isCutout: CUTOUT_IMAGE_KEYS.includes(key)
    };
  }

  return null;
}
