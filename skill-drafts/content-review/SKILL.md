---
name: content-review
description: Rà kịch bản và tài sản Studio AI, đánh dấu rủi ro nội dung, quyền sử dụng, lặp lại và yêu cầu khai báo AI trước bước duyệt của người dùng.
---

# Rà soát nội dung

Bản nháp để xem xét, chưa cài hoặc tích hợp với worker.

## Đầu vào và phạm vi

Nhận kịch bản, lời thoại, metadata, phụ đề, tài sản hình và âm thanh, nguồn/giấy phép, nền tảng đích và kho video trước của dự án. Đánh giá rủi ro dựa trên dữ liệu có thể kiểm chứng và nêu phạm vi đã kiểm tra.

## Quy trình

1. Kiểm tra văn bản trước khi tạo tài sản tốn phí. Rà lời nói thù ghét, bạo lực, nội dung tình dục và ngữ cảnh liên quan đến người thật. Ghi đoạn cụ thể cùng lý do.
2. Kiểm tra ảnh và video thành phẩm bằng dịch vụ kiểm duyệt đa phương thức hoặc thị giác phù hợp. Nếu chỉ lấy mẫu khung hình, ghi rõ bước lấy mẫu và giới hạn bao phủ. Đánh giá âm thanh qua bản chép lời và kiểm tra âm thanh trực tiếp khi cần.
3. Rà nguồn tài sản, giấy phép, quyền dùng giọng và hình người thật. Với nhạc, lưu bằng chứng quyền sử dụng trên các nền tảng định đăng. Tài sản thiếu nguồn phải được đánh dấu cần xác minh.
4. So lời kể, bố cục câu chuyện và các tài sản với kho nội bộ để tìm phần lặp có ý nghĩa. Phân biệt phần nhận diện kênh dùng lại với nội dung tập. Ghi cặp nội dung tương đồng cho người duyệt xem.
5. Kiểm tra yêu cầu khai báo AI và chính sách nền tảng từ tài liệu chính thức hiện hành. Lưu URL và ngày truy cập. Khi chưa xác minh được, ghi kết quả chưa đủ dữ liệu.
6. Tạo báo cáo với scene_id hoặc timecode, loại vấn đề, bằng chứng, mức độ chắc chắn và phương án sửa. Chuyển những mục cần phán đoán sang người duyệt. Kiểm tra lại phần thay đổi sau sửa.

## Công cụ và đầu ra

API kiểm duyệt văn bản/hình, mô hình thị giác, ASR, công cụ so sánh với kho nội bộ, bảng nguồn tài sản và tài liệu nền tảng. Chỉ gửi tới dịch vụ đã được cấu hình và được phép dùng cho dữ liệu đó.

Đầu ra review_report.json gồm findings, checked_assets, unverified_assets, policy_sources, disclosure_recommendations và review_status. Mỗi finding có evidence, location, recommended_action. Không tự động đánh dấu toàn video an toàn khi một công cụ hoặc bước rà soát thất bại.

## Xử lý lỗi và giới hạn

Kiểm tra nguồn và dấu hiệu tương đồng chỉ hỗ trợ đánh giá rủi ro bản quyền. Content ID có điều kiện truy cập riêng. Báo cáo không chứng nhận quyền sở hữu hoặc đảm bảo được kiếm tiền. So sánh kho nội bộ không bao phủ toàn Internet.

Nếu dịch vụ lỗi, lưu bước cần thử lại và giữ kết quả đã có. Tái sử dụng kết quả chỉ khi checksum tài sản và phiên bản chính sách phù hợp. Khi người dùng duyệt, ghi bản nội dung cụ thể cùng các cảnh báo họ đã xem.
