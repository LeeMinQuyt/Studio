---
name: voice-and-subtitles
description: Tạo giọng kể, xử lý âm lượng và đồng bộ phụ đề Studio AI với lời nói thực tế bằng timestamp từ âm thanh.
---

# Giọng đọc và phụ đề

Bản nháp để xem xét, chưa cài hoặc tích hợp với worker.

## Đầu vào và mục đích

Nhận lời đọc theo scene_id, ngôn ngữ, người nói, giọng được chọn và phát âm tên riêng. Mục tiêu là giữ giọng ổn định và tạo phụ đề khớp bản âm thanh cuối.

## Quy trình

1. Chuẩn hóa số, đơn vị và tên riêng theo cách đọc mong muốn. Giữ bản lời đọc được dùng cho TTS để đối chiếu.
2. Tạo giọng theo cảnh với voice_id và cấu hình ổn định. Lưu bản gốc, đo thời lượng, nghe kiểm tra lỗi phát âm, chữ bị bỏ và khoảng lặng bất thường.
3. Đối chiếu bản chép lời từ âm thanh với kịch bản. Sửa giọng khi lỗi làm đổi nghĩa. Sau đó mới căn lời, hoặc căn lại khi âm thanh thay đổi.
4. Dùng forced alignment cho âm thanh và lời đọc đã xác minh. Có thể dùng ASR trả timestamp khi chưa có transcript chính xác. Chọn công cụ hỗ trợ ngôn ngữ yêu cầu.
5. Nhóm từ thành phụ đề theo cụm nghĩa và khoảng nghỉ. Điều chỉnh số dòng, độ dài và tốc độ đọc theo màn hình đích. Tránh tách tên riêng và cụm từ phụ thuộc nhau.
6. Cộng offset thực của từng cảnh và chuyển cảnh để tạo timeline toàn video. Khi cắt clip, cắt theo phần giao của cue với clip và trừ thời điểm bắt đầu clip.
7. Cân âm lượng bằng phép đo, hạn chế clipping. Khử nhiễu khi nguồn thực sự có nhiễu. Nghe lại bản xuất và kiểm tra phụ đề ở đầu, cuối, chỗ nói nhanh và ranh giới cảnh.

## Công cụ và đầu ra

API TTS, ASR hoặc forced alignment, FFmpeg với bộ lọc âm thanh và FFprobe. Đầu ra gồm audio theo scene_id, word_timestamps.json, subtitles.srt hoặc subtitles.vtt, và báo cáo kiểm tra. Mỗi timestamp có đơn vị giây cùng source_audio_checksum.

## Xử lý lỗi và nghiệm thu

Timestamp phải tăng đúng thứ tự và nằm trong âm thanh. Nếu câu bị lệch hoặc ASR nhận sai tên riêng, sửa transcript rồi căn lại. Cue chồng lấn chỉ được giữ khi có chủ đích hiển thị lời nói đồng thời. Nếu căn lời không khả dụng, gắn nhãn bản phụ đề ước lượng và chuyển sang duyệt thủ công.

Studio hiện chia thời gian theo số từ. Nâng cấp phải thay bằng timestamp từ âm thanh trước khi tuyên bố phụ đề đã đồng bộ. Giữ trường audio hiện có và lưu phụ đề với bản âm thanh tương ứng.
