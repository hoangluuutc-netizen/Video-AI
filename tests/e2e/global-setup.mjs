import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const sandboxRoot = path.join(repoRoot, '.e2e-tmp', 'data');
const markerPath = path.join(sandboxRoot, '.__codex-e2e-sandbox.json');
const imageExtensions = new Set(['.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.tif', '.tiff']);
const disposableMediaExtensions = new Set([
  '.mp4', '.mov', '.m4v', '.webm', '.wav', '.mp3', '.m4a', '.aac', '.flac', '.ogg'
]);

function isInside(root, target) {
  const relative = path.relative(root, target);
  return relative !== '' && relative !== '..' && !relative.startsWith(`..${path.sep}`) && !path.isAbsolute(relative);
}

function shouldCopy(sourcePath) {
  const relative = path.relative(repoRoot, sourcePath).replace(/\\/g, '/');
  const parts = relative.split('/');
  const lower = relative.toLowerCase();

  if (lower === 'assets/brand-kit/ai-config.json') return false;
  if (parts[0] === 'assets' && parts.some((part) => ['private', 'voice-cache', 'ai-cache'].includes(part.toLowerCase()))) {
    return false;
  }

  const inProductOrCharacterAssets =
    parts[0] === 'assets' && ['products', 'characters'].includes((parts[1] || '').toLowerCase());
  if (inProductOrCharacterAssets) {
    const extension = path.extname(sourcePath).toLowerCase();
    if (imageExtensions.has(extension) || (parts[1].toLowerCase() === 'characters' && disposableMediaExtensions.has(extension))) {
      return false;
    }
  }

  return true;
}

function copyDirectory(name) {
  const source = path.join(repoRoot, name);
  const target = path.join(sandboxRoot, name);
  fs.cpSync(source, target, { recursive: true, filter: shouldCopy });
}

function walkJsonFiles(directory) {
  if (!fs.existsSync(directory)) return [];
  const result = [];
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const fullPath = path.join(directory, entry.name);
    if (entry.isDirectory()) result.push(...walkJsonFiles(fullPath));
    else if (entry.isFile() && entry.name.toLowerCase().endsWith('.json')) result.push(fullPath);
  }
  return result;
}

function imageReferences(value, output = []) {
  if (typeof value === 'string') {
    const normalized = value.replace(/\\/g, '/').replace(/^\.\//, '').replace(/^\//, '');
    if (normalized.startsWith('assets/') && imageExtensions.has(path.extname(normalized).toLowerCase())) {
      output.push(normalized);
    }
  } else if (Array.isArray(value)) {
    for (const item of value) imageReferences(item, output);
  } else if (value && typeof value === 'object') {
    for (const item of Object.values(value)) imageReferences(item, output);
  }
  return output;
}

function createSyntheticImage(targetPath) {
  fs.mkdirSync(path.dirname(targetPath), { recursive: true });
  execFileSync(
    'ffmpeg',
    [
      '-hide_banner', '-loglevel', 'error', '-y',
      '-f', 'lavfi', '-i', 'color=c=0x334155:s=720x1280',
      '-frames:v', '1', targetPath
    ],
    { stdio: 'ignore', windowsHide: true }
  );
}

function prepareOriginalImagePlaceholders() {
  const references = new Set();
  for (const category of ['products', 'characters']) {
    for (const filePath of walkJsonFiles(path.join(sandboxRoot, 'assets', category))) {
      const metadata = JSON.parse(fs.readFileSync(filePath, 'utf8'));
      for (const reference of imageReferences(metadata)) references.add(reference);
    }
  }

  for (const relativePath of references) {
    const target = path.resolve(sandboxRoot, ...relativePath.split('/'));
    if (!isInside(sandboxRoot, target)) throw new Error(`Đường dẫn ảnh mẫu vượt khỏi bản sao E2E: ${relativePath}`);
    if (!fs.existsSync(target)) createSyntheticImage(target);
  }
}

function prepareCampaignKeyframePlaceholders() {
  for (const filePath of walkJsonFiles(path.join(sandboxRoot, 'campaigns'))) {
    const campaign = JSON.parse(fs.readFileSync(filePath, 'utf8'));
    const campaignDir = path.dirname(filePath);
    const refs = new Set();
    for (const relativePath of imageReferences(campaign)) {
      if (relativePath.startsWith('assets/')) continue;
      refs.add(relativePath);
    }
    const collect = (value) => {
      if (typeof value === 'string' && /^media\//i.test(value.replace(/\\/g, '/')) && imageExtensions.has(path.extname(value).toLowerCase())) {
        refs.add(value.replace(/\\/g, '/'));
      } else if (Array.isArray(value)) {
        for (const item of value) collect(item);
      } else if (value && typeof value === 'object') {
        for (const item of Object.values(value)) collect(item);
      }
    };
    collect(campaign);
    for (const reference of refs) {
      const target = path.resolve(campaignDir, ...reference.split('/'));
      if (!isInside(sandboxRoot, target)) throw new Error(`Đường dẫn ảnh chiến dịch vượt khỏi bản sao E2E: ${reference}`);
      if (!fs.existsSync(target)) createSyntheticImage(target);
    }
  }
}

function writeFreeAiConfig() {
  const configPath = path.join(sandboxRoot, 'assets', 'brand-kit', 'ai-config.json');
  fs.mkdirSync(path.dirname(configPath), { recursive: true });
  fs.writeFileSync(
    configPath,
    `${JSON.stringify({
      llmModel: 'local-ecommerce-director',
      imageModel: 'ffmpeg-real-composite',
      videoModel: 'ffmpeg-bokeh-cinema',
      ttsModel: 'google-vi-natural',
      ttsVoice: 'Kore',
      renderEngine: 'ffmpeg-anchored-real',
      maxCostUsdPerVideo: 0,
      hasGeminiKey: false,
      hasFalKey: false,
      hasVbeeKey: false,
      hasFptKey: false
    }, null, 2)}\n`,
    'utf8'
  );
}

export default async function globalSetup() {
  if (fs.existsSync(sandboxRoot)) {
    if (!fs.existsSync(markerPath)) {
      throw new Error(`Bản sao E2E tồn tại nhưng không có dấu nhận diện; từ chối xóa: ${sandboxRoot}`);
    }
    fs.rmSync(sandboxRoot, { recursive: true, force: true });
  }

  fs.mkdirSync(sandboxRoot, { recursive: true });
  fs.writeFileSync(markerPath, JSON.stringify({ createdAt: new Date().toISOString() }) + '\n', 'utf8');

  try {
    for (const folder of ['dashboard', 'scripts', 'templates', 'assets', 'campaigns']) copyDirectory(folder);
    prepareOriginalImagePlaceholders();
    prepareCampaignKeyframePlaceholders();
    writeFreeAiConfig();
  } catch (error) {
    fs.rmSync(sandboxRoot, { recursive: true, force: true });
    throw error;
  }

  console.log('Bản sao E2E đã sẵn sàng trong .e2e-tmp/data (không dùng .env, khóa API hoặc ảnh/giọng gốc).');

  return async () => {
    if (fs.existsSync(sandboxRoot) && fs.existsSync(markerPath)) {
      fs.rmSync(sandboxRoot, { recursive: true, force: true });
    }
  };
}
