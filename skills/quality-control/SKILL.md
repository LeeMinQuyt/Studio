---
name: quality-control
description: Kiểm tra kỹ thuật MP4, âm thanh và phụ đề trước khi cho duyệt.
---

# quality-control

Skill nội bộ Studio AI. Được quản lý trong dự án; không cài vào bộ skill toàn cục của Codex.

studio_pipeline.quality dùng FFprobe lấy resolution, FPS, audio/video duration. FFmpeg giải mã toàn file, blackdetect và volumedetect. Kiểm tra phụ đề nằm trong thời lượng và tốc độ chữ đọc. Áp dụng cả video chính và các clip.

Lỗi giải mã, thiếu âm thanh, im lặng hoàn toàn, sai kích thước/FPS hoặc thời lượng clip vượt giới hạn chặn duyệt. Vùng đen và phụ đề nhanh là cảnh báo xem thủ công. Độ lệch thời lượng luồng <=250 ms chỉ là kiểm tra kỹ thuật, không chứng minh đồng bộ lời/khẩu hình. Pipeline ảnh kể chuyện không có lip-sync.

Lưu failures/warnings/duration trong review_report.json. Xác nhận từng câu bằng nghe thực tế vẫn cần người dùng. Nếu checker lỗi thì job lỗi, không tự cho qua.

