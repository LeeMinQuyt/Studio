---
name: ai-provider-integration
description: Vận hành adapter API Studio AI, kiểm tra key và ghi lượt gọi có giới hạn.
---

# ai-provider-integration

Skill nội bộ Studio AI. Được quản lý trong dự án; không cài vào bộ skill toàn cục của Codex.

providers.py chứa adapter Gemini text/image/voice, OpenAI text/image, ElevenLabs TTS/alignment. Key chỉ đọc ở máy chủ qua biến môi trường/.env. Không ghi key vào JSON dự án hoặc trả về trình duyệt.

Chỉ nối host định sẵn. Timeout 300 giây/yêu cầu; chỉ retry HTTP 429 tối đa 2 lần. Timeout/5xx có thể đã bị tính phí nên không tự gọi lại. Chạy một job mỗi Studio, giới hạn 100 yêu cầu logic/job hoặc tập. api-ledger.jsonl ghi bắt đầu, kết thúc/lỗi, usage và request_id. cost_usd=null khi chưa đối soát; không coi null là 0.

Chế độ ảnh sản phẩm chỉ cần provider nội dung và ảnh. Bộ phim lưu snapshot model và bảng giọng trong hồ sơ chung; key luôn lấy từ môi trường hiện hành, không lưu key trong hồ sơ. Tập mới phải dùng lại cấu hình đã duyệt, không âm thầm đổi model/giọng khi `.env` thay đổi.

Các job chạy nền bằng worker process; khởi động lại đánh dấu job dở là bị gián đoạn, không tự chi lại tiền. Chưa có hàng đợi bền vững, webhook, Veo hay Kling. Muốn bổ sung provider video cần adapter submit/poll/cancel, kiểm tra quyền tài khoản và chi phí, cùng kiểm thử hợp đồng API. Không đánh dấu một nhà cung cấp đã hoạt động chỉ vì có tên trong UI.

