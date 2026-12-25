---
name: video-editing
description: Dựng video Studio AI bằng FFmpeg, xuất bản dài và clip ngắn theo kế hoạch nội dung, kiểm tra hình, âm thanh và phụ đề.
---

# Dựng và kiểm tra video

Bản nháp để xem xét, chưa cài hoặc tích hợp với worker.

## Đầu vào

Nhận tài sản hình và âm thanh đã chọn, timeline cảnh, timestamp phụ đề, cut_plan, khung hình đích và lựa chọn phụ đề rời hoặc đốt vào video. Tham số xuất lấy từ yêu cầu hiện tại của người dùng và nền tảng.

## Quy trình

1. FFprobe kiểm tra file, codec, độ phân giải, FPS và thời lượng. Giữ tỷ lệ hình khi đổi khung, kiểm tra vị trí nhân vật và chữ trong vùng hiển thị.
2. Ghép cảnh theo âm thanh thực và thời lượng chuyển cảnh. Áp dụng camera motion đã chọn. Kiểm soát chuyển cảnh để lời đọc và phụ đề giữ cùng timeline.
3. Xuất bản đầy đủ vào file tạm. Kiểm tra giải mã trước khi thay bản kết quả đang dùng.
4. Xuất clip theo cut_plan có timestamp đã xác minh. Re-encode khi cần cắt chính xác. Kiểm tra việc crop hoặc reframe bản ngang sang dọc bằng hình xem trước.
5. Đo âm lượng, thời lượng, FPS và codec đầu ra. Chạy blackdetect để tìm đoạn đen, rồi đối chiếu với cảnh tối hoặc fade có chủ đích. So độ dài track và nghe các ranh giới cảnh để phát hiện lệch.
6. Kiểm tra phụ đề của từng bản xuất, gồm điểm bắt đầu, kết thúc, vùng chữ và khả năng đọc. Timestamp lời nói không tự chứng minh lip-sync của nhân vật, nếu có cần kiểm tra thêm trên video.
7. Đưa video, clip, thumbnail nếu được yêu cầu và báo cáo kỹ thuật vào màn hình duyệt. Gắn quyết định duyệt với checksum của video, phụ đề và metadata dùng để xuất bản.

## Công cụ và đầu ra

FFmpeg và FFprobe chạy trên máy hoặc container. Nhạc chỉ dùng từ tài sản người dùng cung cấp có quyền sử dụng hoặc nhạc nguyên bản qua công cụ được phép. Khi cần sáng tác nhạc nguyên bản trong phiên agent, ưu tiên Sound nếu có. Giữ quyền sử dụng phù hợp cho mọi nền tảng xuất bản.

Đầu ra gồm master.mp4, clips, phụ đề, render_manifest.json và quality_report.json. Báo cáo nêu từng phép kiểm tra, giá trị đo, trạng thái đạt/lỗi/cần xem và timecode liên quan.

## Xử lý lỗi

Giữ file nguồn và kết quả đã đạt khi render thất bại. Thử lại bước lỗi có giới hạn, giữ log và mã thoát. Hủy trạng thái duyệt khi bản được duyệt thay đổi. Tránh lấy thời lượng track bằng nhau làm bằng chứng duy nhất rằng âm thanh đã khớp hình.
