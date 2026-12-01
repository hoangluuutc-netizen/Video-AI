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

/** Format mentions of this product's price in display copy, without rewriting other numbers. */
export function formatPriceMentions(text, prices = []) {
  if (text === null || text === undefined || text === '') return '';

  const priceDigits = new Set(
    (Array.isArray(prices) ? prices : [])
      .filter((price) => price !== null && price !== undefined && String(price).trim() !== '')
      .map((price) => String(price).replace(/\D/g, ''))
      .filter((digits) => digits.length >= 4)
  );
  if (!priceDigits.size) return String(text);

  // Match digit groups with optional . , or single-space separators and an optional VND suffix.
  const mentionPattern = /(?<![\p{L}\d])\d+(?:[., ]\d+)*(?:\s*(?:đ|₫|vnd|vnđ))?(?![\p{L}\d])/giu;
  return String(text).replace(mentionPattern, (mention) => {
    const digits = mention.replace(/\D/g, '');
    return priceDigits.has(digits) ? formatVnd(digits) : mention;
  });
}
