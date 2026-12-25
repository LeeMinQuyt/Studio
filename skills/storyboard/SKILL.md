---
name: storyboard
description: Lập storyboard và chọn đoạn ngắn theo nội dung cho Studio AI.
---

# storyboard

Skill nội bộ Studio AI. Được quản lý trong dự án; không cài vào bộ skill toàn cục của Codex.

Lập nội dung nguyên bản theo ý tưởng, đối tượng và định dạng được chọn. Mỗi cảnh có lời kể hoàn chỉnh, thêm thông tin hoặc cảm xúc rõ ràng. Gán beat_id cho nhịp kể có mở và kết ý, character_ids theo hồ sơ nhân vật. scene_id do chương trình cấp, không dùng tên nhân vật làm đường dẫn.

Đầu ra storyboard JSON: title, description, characters[{character_id, appearance}], scenes[{caption, image_prompt, beat_id, character_ids}]. Không quá 20 cảnh và 4 nhân vật. Hồ sơ ngoại hình phải rõ tóc, khuôn mặt, tuổi biểu kiến, trang phục và phong cách.

Với phim nhiều tập, ưu tiên hồ sơ cố định và đề cương tập đang tạo, đọc tóm tắt các tập đã duyệt. Giữ character_id và ngoại hình; thêm speaker_id cho từng cảnh, summary tóm tắt diễn biến thực của tập. Không viết lại sự kiện đã kết thúc hoặc thêm vai nói ngoài hồ sơ. Thời lượng mỗi tập theo mục tiêu người dùng chọn (1–10 phút); cần viết đủ lời đọc, không kéo giãn âm thanh để đạt số phút.

Sau khi tạo giọng, đọc timeline đo thực. Chọn clip là khoảng cảnh liên tục, không quá 60 giây, hiểu được độc lập. Trả clips[{scene_ids, title, selection_reason}]. Giữ nguyên thứ tự, không cắt giữa câu hoặc bỏ ngữ cảnh quan trọng. Không tìm được clip phù hợp thì trả clips rỗng; không thay bằng chia đều thời gian.

studio_pipeline.validate_story kiểm tra dữ liệu trước tạo tài sản; content_cuts kiểm tra ranh giới và thời lượng trước FFmpeg. Kế hoạch nằm trong cut_plan.json. Duyệt bằng cách nghe đoạn mở/kết và kiểm tra nội dung độc lập.

