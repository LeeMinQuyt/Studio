# Studio AI — API và cách chạy

## Ảnh quảng bá và bộ phim nhiều tập

Trang chủ có ba chế độ: **Tạo video**, **Ảnh quảng bá**, **Phim nhiều tập**.

**Ảnh quảng bá:** chọn PNG/JPEG tối đa 10 MB, tối đa 24 megapixel; nhập tên sản phẩm và yêu cầu, chọn phong cách cùng tỷ lệ vuông/dọc/ngang. Ảnh được kiểm tra, chuyển PNG và lưu tại máy trước; khi bấm tạo, ảnh sẽ được gửi tới AI nội dung/ảnh đã chọn. Thành phẩm xuất PNG 1080×1080, 1080×1920 hoặc 1920×1080, có thể thêm viền để giữ toàn bộ sản phẩm. So sánh ảnh gốc và kết quả trong Studio rồi duyệt/tải về. Không cần ElevenLabs cho chế độ này. Bản này chưa có lớp chữ/giá/logo chỉnh sửa riêng; phải kiểm tra nhãn, hình dáng và công dụng trước khi dùng quảng cáo.

**Phim nhiều tập:** chọn 2–24 tập, thời lượng mục tiêu 1–10 phút/tập. Có thể chỉ định giọng người kể và tối đa 4 giọng nhân vật. Dùng voice ID của ElevenLabs hoặc tên giọng Gemini tùy provider. Để trống giọng nhân vật sẽ dùng cùng giọng người kể; để trống người kể sẽ lấy cấu hình `.env`. Chưa có trình nghe thử/kiểm tra quyền voice ID trong giao diện.

Nút **Tạo hồ sơ bộ phim** tạo đề cương các tập, nhân vật và ảnh chuẩn. Duyệt hồ sơ rồi bấm **Tạo tập 1**. Duyệt tập trước để mở nút tạo tập tiếp theo. Mỗi tập là job riêng có phí; không tự tạo cả bộ cùng lúc. Tập lỗi có nút **Tạo lại tập (có phí)**, giữ lần tạo trước để đối chiếu.

Studio lưu `series-bible.json`, ảnh chuẩn và checksum, bảng character_id → voice, cùng model đã chọn. Các tập sao chép đúng ảnh chuẩn, không tạo lại ảnh chuẩn mỗi tập; mỗi cảnh chỉ có một speaker_id và dùng giọng đã gán. Kịch bản tập sau nhận tóm tắt diễn biến thực của các tập đã duyệt. Hồ sơ/ảnh chuẩn hoặc storyboard tập trước đổi sau duyệt sẽ chặn tạo tiếp. Muốn đổi dàn nhân vật/giọng/model, hiện cần tạo bộ phim mới; chưa có trình sửa hồ sơ đã duyệt.

Thời lượng là mục tiêu theo lời đọc, không kéo giãn giọng để ép đủ phút. Studio ghi cảnh báo nếu lệch hơn 20%. Ảnh tham chiếu và voice ID cố định giúp nhất quán nhưng không bảo đảm mọi chi tiết/diễn cảm hoàn toàn giống nhau; vẫn cần duyệt. Bộ phim hiện là ảnh kể chuyện có giọng và phụ đề, chưa có diễn xuất chuyển động.

Phiên bản này tích hợp 5 skill sản xuất cùng phần quản lý provider và QC trong thư mục `skills/`. Đây là hướng dẫn được sử dụng bởi Studio, kèm mã thực thi trong `providers.py`, `studio_pipeline.py`, `worker.py`; không phải cài 7 plugin hay 7 model riêng.

## Key cần chuẩn bị

| Cấu hình | Công dụng | Khi cần |
| --- | --- | --- |
| `GEMINI_API_KEY` | Kịch bản, ảnh tham chiếu/cảnh, rà hình, giọng Gemini | Khi chọn Gemini ở ít nhất một công đoạn |
| `OPENAI_API_KEY` | Kịch bản/rà hình qua Responses; ảnh và chỉnh ảnh tham chiếu qua Images | Khi chọn OpenAI cho nội dung hoặc hình |
| `ELEVENLABS_API_KEY` | Giọng có timestamp hoặc forced alignment cho giọng Gemini | Cần cho cả hai lựa chọn giọng trong phiên bản này |
| `ELEVENLABS_VOICE_ID` | Chọn giọng trong tài khoản ElevenLabs; đây là mã giọng, không phải key | Khi chọn giọng ElevenLabs |

Có thể thay toàn bộ Gemini bằng **OpenAI cho nội dung/ảnh + ElevenLabs cho giọng**. Không cần Gemini key trong cấu hình đó. Có thể dùng **Gemini nội dung/ảnh + ElevenLabs giọng** để bắt đầu. FFmpeg/FFprobe được cài sẵn trong Docker, không cần key.

- Tạo Gemini key: https://aistudio.google.com/apikey
- Tạo OpenAI key: https://platform.openai.com/api-keys
- Quản lý ElevenLabs key: https://elevenlabs.io/app/settings/api-keys
- Lấy voice ID của giọng bạn có quyền dùng trong thư viện ElevenLabs; endpoint danh sách giọng: https://elevenlabs.io/docs/api-reference/voices/search

API có hạn mức và thanh toán riêng. Quyền model/giọng phụ thuộc tài khoản. OpenAI API được tính phí riêng với ChatGPT. Model mặc định là lựa chọn triển khai, chưa phải kết quả so sánh chất lượng tiếng Việt hoặc giá cho tài khoản của bạn. Có thể thay model qua `.env`; giữ model hỗ trợ đúng endpoint và tham chiếu ảnh.

## Thiết lập

1. Tạo `D:\Movie\.env` theo `.env.example`; nếu đã có thì chỉ bổ sung dòng còn thiếu, không ghi đè key cũ.
2. Điền các key cần dùng, không gửi key vào chat hoặc nhập vào frontend.
3. Tại `D:\Movie`, chạy `docker compose up -d --build --force-recreate`.
4. Mở http://localhost:8000, kiểm tra kết nối (chỉ báo đã có cấu hình, chưa kiểm tra quyền API), chọn AI nội dung/ảnh/giọng rồi nhập nội dung và tạo video.

Ví dụ cấu hình thay Gemini hoàn toàn:

```dotenv
OPENAI_API_KEY=YOUR_OPENAI_KEY
ELEVENLABS_API_KEY=YOUR_ELEVENLABS_KEY
ELEVENLABS_VOICE_ID=YOUR_VOICE_ID
```

Giao diện mặc định vẫn chọn Gemini; hãy đổi cả hai ô nội dung và ảnh sang OpenAI nếu dùng cấu hình này. Sau thay `.env`, cần tạo lại container; tải lại trang đơn thuần không nạp key mới.

## Luồng đã tích hợp

1. Storyboard theo nội dung, chia nhịp kể, hồ sơ tối đa 4 nhân vật, tối đa 20 cảnh.
2. Rà văn bản trước khi tạo tài sản. Trường hợp cần sửa sẽ dừng.
3. Tạo ảnh chuẩn nhân vật và gửi ảnh thật vào API tạo từng cảnh. So ảnh cảnh với ảnh chuẩn bằng AI thị giác, lưu cảnh báo.
4. ElevenLabs tạo giọng kèm timestamp, hoặc Gemini tạo giọng rồi ElevenLabs căn lời trên file âm thanh thực.
5. FFmpeg dựng 30 FPS: video ngắn 720×1280, video dài 1280×720. Đây là video ảnh kể chuyện có giọng, chưa có cảnh chuyển động Veo/Kling hoặc lip-sync.
6. Với bản dài, AI chọn các nhóm cảnh liên tục có ý trọn vẹn; code kiểm tra mốc và giới hạn 60 giây. Không có đoạn phù hợp thì báo, không chia bừa theo thời gian. Đoạn dọc giữ toàn khung ngang bằng viền, chưa tự theo dõi mặt để crop.
7. Xuất SRT/VTT riêng cho bản chính và từng đoạn, có phụ đề trong trình xem. MP4 chưa đốt phụ đề.
8. QC giải mã video, kiểm tra kích thước/FPS, audio, thời lượng, timestamp và cảnh đen. Lỗi kỹ thuật chặn nút duyệt. Cảnh tối có thể có chủ đích nên được ghi cảnh báo.
9. Người dùng xem video, đoạn ngắn, ảnh mẫu và báo cáo rồi duyệt. Lưu checksum của video, phụ đề, clip, storyboard và báo cáo.

Ảnh chuẩn video độc lập được duyệt cùng thành phẩm. Chế độ bộ phim có hồ sơ/ảnh chuẩn dùng chung được duyệt trước tạo các tập; chưa có thư viện nhân vật chung giữa các bộ phim hoặc màn sửa/tạo lại từng cảnh. Timestamp vẫn cần nghe kiểm tra tiếng Việt. Đánh giá nội dung không chứng nhận sạch bản quyền hay được kiếm tiền; chưa có Content ID, đối chiếu toàn Internet hoặc rà chính sách nền tảng tự động tại ngày đăng.

## Chi phí, lỗi và dữ liệu

- Một job chạy tại một thời điểm, tối đa 100 yêu cầu logic/job hoặc tập. Đây là giới hạn số yêu cầu, **không phải trần tiền**. Kiểm tra hạn mức chi tiêu tại từng nhà cung cấp trước khi chạy thật.
- Timeout 300 giây; chỉ tự thử lại HTTP 429 tối đa 2 lần. Không tự phát lại timeout/5xx vì yêu cầu có thể đã được tính phí.
- `data/work/<job-id>/api-ledger.jsonl` ghi call_id, model, trạng thái, request_id và usage khi API trả. Một call_id có bản ghi bắt đầu và kết thúc; không cộng chúng thành hai lượt.
- Chi phí tiền chưa đối soát là `null`, không phải 0. Chưa có giá cấu hình theo model, dashboard chi phí tháng hay lợi nhuận thực. Không hứa ngân sách 3 triệu đủ cho mọi cấu hình.
- Job dở khi khởi động lại được đánh dấu gián đoạn, tài sản giữ nguyên. Chưa có resume từng công đoạn; bấm tạo lại là dự án mới có thể tính phí lại.
- `data/` và `.env` bị loại khỏi Git/build context. Container chỉ công bố cổng `127.0.0.1:8000`; không mở ứng dụng chưa có đăng nhập ra Internet.

## Bốn skill bổ sung

| Skill | Đợt này | Phần còn lại |
| --- | --- | --- |
| ai-provider-integration | Tích hợp adapter, key, timeout, retry 429, job nền, nhật ký usage | Veo/Kling, webhook, hàng đợi bền vững, đối soát tiền |
| quality-control | Tích hợp QC cho video chính và clip, chặn lỗi trước duyệt | Đánh giá thẩm mỹ, khẩu hình, kiểm tra lời nói độc lập |
| social-publishing | Chưa kích hoạt | Cần đăng ký ứng dụng, OAuth/quyền nền tảng; thêm idempotency, trạng thái, retry trước khi đăng thật |
| analytics-and-cost-tracking | Có nhật ký gọi API làm nền | Lượt xem/RPM/doanh thu cần quyền đọc tài khoản và dữ liệu thực; làm dashboard sau |

Nên có cả bốn nhóm trách nhiệm, nhưng không cần bốn model. Chưa cần chuẩn bị key đăng mạng xã hội trong đợt này. OAuth YouTube/TikTok/Meta là bước riêng; việc có key không tự bảo đảm ứng dụng được phép đăng.

## Kiểm thử

`python -m pytest -q` kiểm tra adapter bằng phản hồi giả lập, timestamp, cắt nội dung, key thiếu và duyệt. Kiểm thử media trong Docker dùng FFmpeg thật, ảnh màu và âm thanh nhiễu không phải nhạc/lời nói, API giả lập. Nó xác nhận dựng/cắt/QC nhưng không chứng minh chất lượng AI hay quyền model trên tài khoản thật.

```powershell
docker compose cp test_studio.py studio:/tmp/test_studio.py
docker compose exec -T -e PYTHONPATH=/app studio python /tmp/test_studio.py -v
```

Tài liệu API đã tham chiếu:
- https://developers.openai.com/api/docs/quickstart
- https://developers.openai.com/api/docs/guides/image-generation
- https://aistudio.google.com/docs/image-generation
- https://elevenlabs.io/docs/api-reference/text-to-speech/convert-with-timestamps
- https://elevenlabs.io/docs/api-reference/forced-alignment/create
- https://elevenlabs.io/docs/overview/models
