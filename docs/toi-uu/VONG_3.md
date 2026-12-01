# Vòng 3 — rà soát & đề xuất (01/12/2026, Claude)

## Đề xuất (2)

### P6 — Remotion không đưa ảnh/clip AI CHƯA DUYỆT lên nền rõ nét — LOGIC/VISUAL · Codex (thiết kế: Claude)
- **Bằng chứng:**
  - `studio/src/ProductAdVideo.tsx:74-102`: nền cảnh (`videoSrc` / `keyframeSrc`) luôn phủ toàn màn hình, rõ nét, **không xét `qcStatus`**.
  - Chiến dịch mẫu: cảnh 1–4 có keyframe AI `qcStatus: pending`; cảnh 5–6 không có trạng thái. Render Remotion lúc này đưa thẳng ảnh AI chưa chấm lên video. Nếu AI vẽ sai sản phẩm thì video sai sản phẩm, trái mục tiêu tối cao.
  - Bản FFmpeg không dùng keyframe làm nền (chỉ ảnh SP thật + nhân vật, clip nền làm mờ) → hai đường dựng lệch chuẩn.
- **Thiết kế cố định:** nền chỉ **rõ nét** khi `qcStatus === 'approved'` hoặc `type === 'real-footage'` (cảnh quay thật). Còn lại **làm mờ mạnh** (`blur(40px) brightness(0.55)`, phóng 1.15 để giấu mép mờ), tương đương nền bokeh của FFmpeg. Sản phẩm thật vẫn hiện rõ ở thẻ sản phẩm (ảnh gốc).
- **Chỉ số:** số đường dựng có thể đưa ảnh AI chưa duyệt lên video rõ nét: 1 → 0.

### P7 — Giá trong chữ chiến dịch cũ định dạng VND lúc hiển thị — LOGIC · Codex
- **Bằng chứng:** chiến dịch mẫu lưu `ctaText: "Chỉ 849000 hôm nay — Đặt ngay!"` (tạo trước P4) → Remotion in nguyên "849000".
- **Hướng sửa:** trong `sync-studio.mjs`, số nào trong `hookText`/`ctaText`/`discountBadge` **trùng giá của chính sản phẩm** thì định dạng VND lúc hiển thị; số khác giữ nguyên; **không sửa `campaign.json`**.
- **Chỉ số:** chỗ giá thô có thể lên video Remotion: 1 → 0.

## Thứ tự

P6 → P7, lần lượt (Codex; Antigravity hết hạn mức tới ~03/12).

## Kết quả (đóng vòng)

- P6 → `0e1c8d6` (2 lượt: lượt 2 bổ sung thiết kế "footage phải thuộc đúng sản phẩm" — D3-2) · P7 → `e1b477d` (đạt lượt đầu; phạm vi mở rộng sang phụ đề FFmpeg/Remotion trước khi giao).
- Nghiệm thu bằng hình: 6 khung Remotion (pending/rejected/approved/footage tin cậy) + dựng FFmpeg 2 kiểu phụ đề trên bản sao.
