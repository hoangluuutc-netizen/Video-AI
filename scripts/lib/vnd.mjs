/** Format a product price for display without changing the stored product data. */
export function formatVnd(raw) {
  if (raw === null || raw === undefined) return '';
  const str = String(raw).trim();
  if (!str) return '';

  // Treat dots, commas, and whitespace as grouping separators, matching prices
  // users commonly enter (for example, "849,000" or "849 000 đ").
  if (!/^[\d.,\s]+(?:đ|₫|vn[dđ])?$/i.test(str)) return str;
  const digits = str.replace(/\D/g, '');
  if (!digits) return str;

  const amount = Number(digits);
  if (!Number.isSafeInteger(amount)) return str;
  return `${amount.toLocaleString('en-US').replace(/,/g, '.')}đ`;
}
