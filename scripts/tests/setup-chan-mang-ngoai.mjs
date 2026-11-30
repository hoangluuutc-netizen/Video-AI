// Nạp trước mọi unit test (npm test): chặn fetch ra ngoài máy → test không bao giờ gọi API tính tiền
// (Gemini/Veo/Fal/Vbee…). Cho phép 127.0.0.1/localhost cho các máy chủ giả trong test.
// Lý do: vision-qc từng tự lấy GEMINI_API_KEY trong .env khi test truyền apiKey '' → mỗi lần chạy test gọi Gemini thật.
const realFetch = globalThis.fetch;
const LOOPBACK = new Set(['127.0.0.1', 'localhost', '[::1]', '::1']);

globalThis.fetch = async (input, init) => {
  const url = new URL(typeof input === 'string' ? input : input?.url ?? String(input));
  if (LOOPBACK.has(url.hostname)) return realFetch(input, init);
  throw new Error(`Unit test không được gọi mạng ngoài (${url.origin}) — dùng máy chủ giả trên 127.0.0.1.`);
};
