---
name: content-review
description: Rà kịch bản, hình và rủi ro nguồn tài sản trước bước duyệt video của người dùng.
---

# content-review

Skill nội bộ Studio AI. Được quản lý trong dự án; không cài vào bộ skill toàn cục của Codex.

Trước tạo ảnh/giọng, rà văn bản để phát hiện nội dung cần sửa. Trả blocked boolean và findings cụ thể, không dùng kết luận chung thiếu bằng chứng. Sau tạo hình, rà từng cảnh bằng mô hình thị giác, ghi scene_id, vấn đề ngoại hình hoặc nội dung nhạy cảm và mức cần sửa.

review_report.json chứa kết quả văn bản, hình, QC, tài sản đã kiểm tra và phần chưa xác minh. Công cụ lỗi không được chuyển thành kết quả an toàn. Người dùng xem video, ảnh tham chiếu, cảnh báo rồi duyệt bản cụ thể.

Không chứng nhận sạch bản quyền. Chưa có Content ID, tìm tương đồng trên Internet, kiểm tra quyền gói API/giọng, hoặc so trùng kho nội bộ. Chính sách nền tảng tại ngày đăng phải được xác minh riêng. Âm thanh thực cần người dùng nghe đối chiếu; rà lời kể không thay kiểm duyệt toàn âm thanh.

Gợi ý khai báo hình ảnh/giọng AI trong metadata. Chưa tự đăng hoặc hứa được kiếm tiền. Theo dõi nguồn AI, model, prompt và checksum để hỗ trợ kiểm tra; giấy phép phải được người dùng xác minh.

