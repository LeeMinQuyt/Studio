---
name: video-editing
description: Dựng hình và lời đọc, cắt theo cut_plan, xuất video và phụ đề để duyệt.
---

# video-editing

Skill nội bộ Studio AI. Được quản lý trong dự án; không cài vào bộ skill toàn cục của Codex.

Nhận ảnh PNG, giọng từng cảnh, timestamp, cut_plan. FFprobe đo giọng; dựng cảnh 30 FPS theo số frame nguyên, padding âm thanh ngắn cuối cảnh. Bản ngắn 720x1280; bản dài 1280x720. Giữ toàn bộ bố cục bằng letterbox.

Ghép cảnh bằng FFmpeg; chọn khoảng cắt từ timeline đo thực và kế hoạch nội dung đã kiểm tra. Xuất đoạn dọc cùng phụ đề riêng có mốc bắt đầu bằng 0. Không sử dụng segment_time để tự chia đều video. Không thêm nhạc trong quy trình hiện tại.

studio_pipeline.command dừng khi FFmpeg lỗi hoặc timeout. quality kiểm tra giải mã, khung hình, FPS, âm thanh, subtitle timing và vùng đen. Lỗi kỹ thuật chặn duyệt. Cảnh tối là cảnh báo cần người xem quyết định.

Bản hiện tại là video ảnh kể chuyện có lời đọc, chưa tích hợp Veo/Kling hay lip-sync. Xem lại sản phẩm và các clip trước khi duyệt. Approval lưu checksum cho video, phụ đề, báo cáo và clip; thay tài sản phải duyệt lại.

