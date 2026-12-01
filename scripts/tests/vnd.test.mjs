import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { formatVnd } from '../lib/vnd.mjs';
import { buildSalePriceTexts } from '../export-cutlist.mjs';

const cases = [
  ['chuỗi số', '849000', '849.000đ'],
  ['đã định dạng', '849.000đ', '849.000đ'],
  ['hàng triệu', '1899000', '1.899.000đ'],
  ['dấu phẩy', '849,000', '849.000đ'],
  ['khoảng trắng và đơn vị', '849 000 đ', '849.000đ'],
  ['số', 849000, '849.000đ'],
  ['rỗng', '', ''],
  ['null', null, ''],
  ['văn bản', 'Liên hệ', 'Liên hệ']
];

const context = {};
vm.createContext(context);
vm.runInContext(
  fs.readFileSync(path.join(process.cwd(), 'dashboard', 'script-template.js'), 'utf8'),
  context
);

test('formatVnd và formatVND trong dashboard trả cùng kết quả cho các kiểu giá', () => {
  for (const [label, raw, expected] of cases) {
    assert.equal(formatVnd(raw), expected, `formatVnd: ${label}`);
    assert.equal(context.ScriptTemplate.formatVND(raw), expected, `formatVND: ${label}`);
  }
});

test('export-cutlist tạo badge và CTA với giá VND khi dữ liệu giá còn thô', () => {
  assert.deepEqual(buildSalePriceTexts({ price: '1899000', salePrice: '849000' }), {
    badge: 'FLASH SALE CHỈ 849.000đ • ĐẶT NGAY',
    cta: '849.000đ • ĐẶT NGAY'
  });
  assert.deepEqual(buildSalePriceTexts({ price: '849000' }), {
    badge: 'FLASH SALE CHỈ 849.000đ • ĐẶT NGAY',
    cta: '849.000đ • ĐẶT NGAY'
  });
});
