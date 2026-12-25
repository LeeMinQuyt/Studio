---
name: visual-production
description: Tạo cảnh với ảnh tham chiếu nhân vật và so sánh ngoại hình giữa các cảnh.
---

# visual-production

Skill nội bộ Studio AI. Được quản lý trong dự án; không cài vào bộ skill toàn cục của Codex.

Nhận storyboard, character_id, ngoại hình cố định và tỷ lệ ảnh. Tạo một reference PNG cho mỗi nhân vật, lưu trong dự án. Mỗi cảnh gửi đúng ảnh tham chiếu vào API chỉnh/tạo ảnh, cùng mô tả ngoại hình; không coi prompt lặp hay seed là bằng chứng nhất quán.

Giữ mặt, tóc, trang phục và phong cách; chỉ đổi hành động, vị trí, góc máy khi kịch bản yêu cầu. Với ảnh không đạt, nêu lỗi cụ thể theo scene_id. So tham chiếu (các ảnh đầu) với cảnh (ảnh cuối), trả findings và needs_revision. Không tự tuyên bố tất cả ảnh đã đạt.

providers.Providers.image hỗ trợ Gemini image input hoặc OpenAI images/edits. visual_manifest.json ghi model, provider, prompt, checksum và reference_files. visual-review.json lưu đánh giá thị giác từng cảnh. API thiếu ảnh hoặc trả file sai thì dừng; không tự tạo lại mất phí. Video độc lập duyệt ảnh chuẩn cùng thành phẩm. Bộ phim nhiều tập dùng `series-bible.json` và ảnh chuẩn được duyệt trước tập 1; mỗi tập sao chép đúng ảnh chuẩn đã kiểm tra checksum, không tạo lại nhận diện mới.

Ảnh quảng bá nhận ảnh sản phẩm tải lên, giữ hình dáng/nhãn/logo, chỉ đổi bối cảnh và ánh sáng theo yêu cầu. So ảnh gốc với kết quả và đưa sai lệch vào báo cáo. Không tự thêm công dụng, chứng nhận hoặc giá. Người dùng phải kiểm tra sản phẩm thực tế trước duyệt.

Ảnh tham chiếu giảm sai lệch nhưng không bảo đảm nhận diện hoàn hảo. Không chấp nhận quyền thương mại chỉ vì ảnh được tạo bởi AI.

