import test from 'node:test';
import assert from 'node:assert/strict';
import { countVariantCodes, parseCsvRecords } from '../lib/csv-records.mjs';

test('CSV variants count records when fields contain commas, quotes and line breaks', () => {
  const csv = '\uFEFFten,tep,ti_le,ma,hook,van_ban\r\n'
    + 'ad-a,a.mp4,9x16,A,"hook, with comma","two lines\nwith ""quotes"""\r\n'
    + 'ad-a2,b.mp4,4x5,A,hook,body\r\n'
    + 'ad-b,c.mp4,9x16,B,hook,body\r\n';
  assert.equal(parseCsvRecords(csv).length, 4);
  assert.equal(countVariantCodes(csv), 2);
});
