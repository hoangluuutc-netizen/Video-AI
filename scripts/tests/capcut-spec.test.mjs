import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { buildCampaignCapCutSpec } from '../lib/capcut-spec.mjs';
import { exportCampaignToCapCut } from '../export-capcut.mjs';

test('buildCampaignCapCutSpec giữ ảnh sản phẩm gốc, định dạng giá VND và vùng an toàn 9:16', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'capcut-spec-test-'));
  try {
    const prodDir = path.join(tmp, 'assets', 'products', 'sp-demo');
    const campDir = path.join(tmp, 'campaigns', 'cd-demo');
    const audioDir = path.join(campDir, 'media', 'audio');
    fs.mkdirSync(prodDir, { recursive: true });
    fs.mkdirSync(audioDir, { recursive: true });

    const pngPath = path.join(prodDir, 'cutout.png');
    fs.writeFileSync(pngPath, Buffer.from([0x89, 0x50, 0x4e, 0x47]));
    fs.writeFileSync(
      path.join(prodDir, 'product.json'),
      JSON.stringify({
        id: 'sp-demo',
        name: 'Vòi sen inox 304',
        price: 399000,
        salePrice: 299000,
        referenceImages: { transparent: 'assets/products/sp-demo/cutout.png' }
      })
    );

    const voicePath = path.join(audioDir, 'voiceover-full.wav');
    fs.writeFileSync(voicePath, Buffer.from('RIFF0000WAVE'));

    const campaignPath = path.join(campDir, 'campaign.json');
    fs.writeFileSync(
      campaignPath,
      JSON.stringify({
        id: 'cd-demo',
        title: 'Chiến dịch vòi sen',
        productId: 'sp-demo',
        hook: 'Siêu phẩm chỉ 299000',
        scenes: [
          { id: 's1', durationSec: 3, subtitle: 'Vòi sen tăng áp giá 299000' },
          { id: 's2', durationSec: 4, subtitle: 'Đặt ngay để nhận ưu đãi' }
        ]
      })
    );

    const spec = buildCampaignCapCutSpec({ campaignPath, root: tmp });
    assert.equal(spec.width, 1080);
    assert.equal(spec.height, 1920);
    assert.equal(spec.source_origin, 'campaign');
    assert.equal(spec.videos.length, 2);
    assert.equal(spec.videos[0].path, pngPath);
    assert.equal(spec.videos[0].kind, 'photo');
    assert.equal(spec.audios.length, 1);
    assert.equal(spec.audios[0].path, voicePath);

    // Giá được định dạng VND trên chữ hiển thị, dữ liệu product.json không đổi
    const allTexts = spec.texts.map((t) => t.text).join('\n');
    assert.match(allTexts, /299\.000/);
    assert.ok(spec.texts.every((t) => t.y_center_px >= 120 && t.y_center_px <= 1440));
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('exportCampaignToCapCut xuất bản nháp CapCut 10.0 qua lõi chung với 0 AI Credits', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'capcut-e2e-export-'));
  try {
    const campDir = path.join(tmp, 'campaigns', 'cd-e2e');
    const draftsDir = path.join(tmp, 'capcut-drafts');
    fs.mkdirSync(campDir, { recursive: true });
    const imgPath = path.join(campDir, 'frame.png');
    fs.writeFileSync(imgPath, Buffer.from([0x89, 0x50, 0x4e, 0x47]));

    const campaignPath = path.join(campDir, 'campaign.json');
    fs.writeFileSync(
      campaignPath,
      JSON.stringify({
        id: 'cd-e2e',
        title: 'Test CapCut Pro',
        productId: 'non-existent',
        scenes: [{ id: 's1', durationSec: 3, imagePath: imgPath, subtitle: 'Kiểm thử CapCut Pro' }]
      })
    );

    const res = exportCampaignToCapCut({
      campaignPath,
      draftsDir,
      register: true,
      root: process.cwd()
    });
    assert.equal(res.policy.ok, true);
    assert.equal(res.policy.credits_required, 0);
    assert.equal(res.registered, true);
    assert.ok(fs.existsSync(path.join(res.draft_dir, 'draft_content.json')));
    assert.ok(fs.existsSync(path.join(draftsDir, 'root_meta_info.json')));
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
