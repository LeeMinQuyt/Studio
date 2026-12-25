---
name: visual-production
description: Tạo và sửa hình ảnh cho Studio AI bằng ảnh tham chiếu nhân vật, giữ ngoại hình, trang phục và phong cách giữa các cảnh.
---

# Sản xuất hình ảnh

Bản nháp để xem xét, chưa cài hoặc tích hợp với worker.

## Mục đích và đầu vào

Nhận storyboard, tỷ lệ khung hình, hồ sơ nhân vật, ảnh tham chiếu có quyền sử dụng, phong cách và ngân sách tạo lại. Với sản phẩm, nhận ảnh sản phẩm thật khi độ chính xác hình dáng là yêu cầu.

## Quy trình

1. Tạo character_id và mô tả cố định về khuôn mặt, tuổi biểu kiến, tóc, đặc điểm nhận diện. Lưu trang phục theo từng phân cảnh để hỗ trợ thay đổi có chủ đích.
2. Chọn ảnh tham chiếu rõ mặt và toàn thân nếu cần. Khi chưa có ảnh, tạo một bộ tham chiếu ban đầu rồi chọn bản làm chuẩn trước khi tạo hàng loạt.
3. Gửi ảnh tham chiếu thực vào API hỗ trợ ảnh đầu vào hoặc chỉnh sửa. Lặp lại mô tả văn bản chỉ là biện pháp bổ trợ. Kiểm tra khả năng tham chiếu của model đã chọn trước khi chạy.
4. Tạo ảnh theo scene_id, giữ hồ sơ cố định và chỉ thay hành động, ánh sáng, góc máy theo storyboard. Duy trì hướng nhìn và vị trí nhân vật giữa các cảnh liên tiếp khi cần tính liên tục.
5. So sánh ảnh với bản chuẩn về khuôn mặt, tóc, trang phục, đạo cụ và phong cách. Kiểm tra tay, mắt, chữ ngoài ý muốn và chi tiết sản phẩm. Ghi rõ lỗi để chỉnh phần bị sai.
6. Ưu tiên sửa ảnh đã đạt phần lớn yêu cầu. Chỉ upscale khi độ phân giải đầu ra cần thiết. Tạo lại trong giới hạn thử lại và ngân sách đã cấu hình.

## Công cụ và đầu ra

Dùng API tạo/chỉnh ảnh hỗ trợ ảnh tham chiếu và mô hình thị giác để hỗ trợ đánh giá. Cần kiểm tra bằng mắt trên ảnh thực tế trước khi coi tiêu chí đã đạt.

Đầu ra gồm ảnh theo scene_id và visual_manifest.json với character_id, reference_asset_ids, prompt, provider, model, phiên bản cấu hình, đường dẫn ảnh, checksum, trạng thái đánh giá và lỗi cần sửa. Lưu nguồn và quyền sử dụng của ảnh đầu vào. Giữ tên trường image và image_prompt để adapter tương thích với Studio.

## Xử lý lỗi và nghiệm thu

File lỗi hoặc phản hồi API thiếu ảnh phải được báo thất bại và giữ lại các cảnh đã hoàn thành. Nếu API không hỗ trợ ảnh tham chiếu, báo hạn chế thay vì đánh dấu tính nhất quán đã đạt. Khi kết quả vẫn lệch sau số lần thử cho phép, đưa cảnh đó vào hàng chờ duyệt. Nghiệm thu dựa trên ảnh, không dựa riêng vào lời mô tả hoặc việc dùng cùng seed.
