---
name: voice-and-subtitles
description: Tạo giọng tiếng Việt và căn phụ đề theo timestamp âm thanh thực.
---

# voice-and-subtitles

Skill nội bộ Studio AI. Được quản lý trong dự án; không cài vào bộ skill toàn cục của Codex.

Nhận caption hoàn chỉnh và provider giọng. ElevenLabs dùng endpoint with-timestamps; Gemini tạo giọng rồi gửi file cùng lời đọc tới ElevenLabs forced-alignment. Không chia thời lượng theo số chữ để thay thế timestamp.

Với phim nhiều tập, đọc voice_profiles trong hồ sơ chung đã duyệt. Mỗi cảnh có đúng một speaker_id (narrator hoặc character_id); dùng voice ID và model đã lưu xuyên mọi tập. Không đọc nhãn tên người nói vào caption. Nếu muốn nhiều người trao đổi, tách thành các cảnh/lượt nói riêng. Không tự thay giọng khi lỗi quyền API.

providers.Providers.speech trả words cùng nguồn timestamp. studio_pipeline.cues_from_words kiểm tra thời gian hữu hạn, tăng dần, nằm trong thời lượng FFprobe. Gom theo câu, khoảng nghỉ và độ dài đọc được. Lưu alignment JSON cùng checksum audio. Nếu thiếu timestamp, dừng và giữ tài sản; không đánh dấu phụ đề khớp giọng.

Timeline cộng offset cảnh đã làm tròn theo frame. Xuất SRT và WebVTT cho bản dài. Khi cắt clip, trừ start_s và chặn cue tại ranh giới đoạn, xuất lại SRT/VTT riêng. Đổi file giọng cần căn lời lại. Trình xem sử dụng VTT; phụ đề chưa được đốt vào MP4.

Người duyệt phải nghe tiếng Việt, kiểm tra số, tên riêng và ngắt câu. Timestamp từ dịch vụ vẫn có sai số; đo thời lượng luồng không chứng minh khẩu hình khớp lời. Chỉ sử dụng voice có quyền dùng.

