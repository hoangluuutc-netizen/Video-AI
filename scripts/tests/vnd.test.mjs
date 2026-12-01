import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { formatPriceMentions, formatVnd } from '../lib/vnd.mjs';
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

test('formatPriceMentions chỉ định dạng đúng giá sản phẩm trong chữ hiển thị', () => {
  const prices = ['1899000', '849000'];
  assert.equal(formatPriceMentions('Chỉ 849000 hôm nay — Đặt ngay!', prices), 'Chỉ 849.000đ hôm nay — Đặt ngay!');
  assert.equal(formatPriceMentions('Giá gốc 1899000đ', prices), 'Giá gốc 1.899.000đ');
  assert.equal(formatPriceMentions('849.000đ', prices), '849.000đ');
  assert.equal(formatPriceMentions('849 000 VND', prices), '849.000đ');
  assert.equal(formatPriceMentions('Đừng mua nếu chưa xem 3 điều này!', prices), 'Đừng mua nếu chưa xem 3 điều này!');
  assert.equal(formatPriceMentions('Giảm 50% năm 2024', prices), 'Giảm 50% năm 2024');
  assert.equal(formatPriceMentions('Mã 123456', prices), 'Mã 123456');
  assert.equal(formatPriceMentions('Chỉ 500 hôm nay', ['500']), 'Chỉ 500 hôm nay');
  assert.equal(formatPriceMentions(null, prices), '');
  assert.equal(formatPriceMentions(undefined, prices), '');
  assert.equal(formatPriceMentions('', prices), '');
  const once = formatPriceMentions('Chỉ 849000 — giá gốc 1899000', prices);
  assert.equal(formatPriceMentions(once, prices), once);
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
