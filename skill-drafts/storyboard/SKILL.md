---
name: storyboard
description: Lập storyboard cho Studio AI và chọn điểm cắt video dài thành đoạn ngắn theo nội dung, câu nói và nhịp kể.
---

# Storyboard cho Studio AI

Bản nháp để xem xét. File nằm ngoài thư mục cài skill và chưa được tích hợp vào worker.

## Mục đích và đầu vào

Nhận ý tưởng, thể loại, khán giả, thời lượng, nền tảng đích và giới hạn chi phí. Khi làm phần tiếp theo, đọc bản tóm tắt tập trước và hồ sơ nhân vật. Khi cắt video có sẵn, cần bản lời đọc với timestamp và thông tin cảnh.

## Quy trình

1. Lập các ý chính với mở đầu, diễn biến và kết ý. Mỗi cảnh phải bổ sung thông tin hoặc cảm xúc có chủ đích.
2. Gán scene_id ổn định, lời đọc, nhân vật, hành động, bối cảnh, góc máy và chuyển động máy. Chọn động tác phù hợp với khả năng công cụ ảnh hoặc video đã cấu hình.
3. Đánh dấu beat_id cho mỗi đơn vị nội dung có thể kể độc lập. Mỗi clip đề xuất cần đủ ngữ cảnh và một điểm kết có nghĩa.
4. Trước khi có giọng, dùng thời lượng ước lượng để lập kế hoạch. Sau khi có âm thanh, dùng timestamp thực của câu và khoảng nghỉ để đặt điểm cắt.
5. Chọn khoảng liên tục từ đầu câu đến cuối câu, ưu tiên ranh giới cảnh. Nếu vượt thời lượng đích, chọn ít ý hơn hoặc biên tập lại lời kể theo yêu cầu. Giữ nguyên thứ tự khi thứ tự quyết định ý nghĩa.
6. Xem và nghe clip sau cắt để kiểm tra đầu câu, đuôi câu, lời nói bị cụt và tham chiếu thiếu ngữ cảnh. Tạo lại timestamp nếu sửa âm thanh.

## Công cụ và đầu ra

Dùng mô hình văn bản hỗ trợ JSON có schema để lập kế hoạch. FFprobe đo thời lượng, công cụ căn lời theo âm thanh cung cấp timestamp, FFmpeg thực hiện cắt.

Đề xuất đầu ra storyboard.json gồm scenes với scene_id, beat_id, caption, image_prompt, character_ids, camera, estimated_duration_s. cut_plan.json gồm clip_id, source_asset_id, start_s, end_s, scene_ids, title và selection_reason. Mốc cắt cuối cùng phải nằm trong thời lượng đo được.

Studio hiện dùng caption, image_prompt, image và audio. Giữ các trường này khi bổ sung dữ liệu, chuyển kế hoạch cắt sang adapter trước khi worker sử dụng. Worker hiện cắt theo mốc 60 giây nên cần nâng cấp để đọc cut_plan.json.

## Xử lý lỗi và nghiệm thu

JSON sai schema cần sửa trước khi tạo tài sản. Thiếu timestamp thì ghi trạng thái cần căn lời, tránh trình bày mốc ước lượng như mốc đã xác minh. Nếu câu chuyện không có đoạn độc lập đáp ứng giới hạn, báo lý do để biên tập lại. Nghiệm thu khi mỗi clip nghe trọn câu, hiểu được độc lập và đáp ứng thời lượng đích đã chọn.
