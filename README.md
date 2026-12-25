# Xưởng phim AI — bản thử nghiệm

## Studio web hiện tại

Đã tích hợp 5 skill sản xuất, adapter Gemini/OpenAI/ElevenLabs và QC. Xem [API-SETUP.md](API-SETUP.md) để biết key cần chuẩn bị, cách chạy Docker, tính năng đang hoạt động và giới hạn. Mở http://localhost:8000 sau `docker compose up -d --build`.

Phần bên dưới là hướng dẫn CLI Gemini đời đầu, không mô tả đầy đủ pipeline web mới. Để có phụ đề theo timestamp và cắt theo nội dung, dùng Studio web; lệnh `movie.py render` cũ vẫn chia phụ đề ước lượng.

Bản này dùng Gemini API để viết kịch bản, tạo ảnh và giọng; FFmpeg dựng MP4; sau đó quản lý xem trước, duyệt và gói đăng. Không có lệnh nào tự đăng lên tài khoản khi chưa tích hợp OAuth/API chính thức.

Tạo khóa Gemini API trong Google AI Studio, sao chép `.env.example` thành `.env` và thay `YOUR_API_KEY_HERE` bằng khóa của bạn. `.env` nằm trong `.gitignore`; không gửi khóa qua chat và không đưa file này lên Git.

## Chạy thử

```powershell
python movie.py init
python movie.py doctor
python movie.py check episodes/demo.json
python movie.py preview episodes/demo.json
python movie.py roi --cost 3000000 --rpm 10000 --views 300000
```

Mở `output/000/preview.html` để xem cấu trúc bản demo. Bản demo dùng tranh SVG mẫu để chạy không tốn tiền API. **Tập phim thật** là `episodes/001.json`, dựa trên đề cương `series_bible.md`. Mỗi tập cần có lời thoại riêng, ảnh riêng, và quyền sử dụng mọi tài sản.

Để AI viết bản nháp tập mới, đặt `GEMINI_API_KEY` trong môi trường. Cùng một khóa được dùng cho kịch bản, ảnh và giọng:

```powershell
python movie.py draft --series "Tiệm Ảnh Cuối Ngõ" --episode 2 --brief "An tìm người phụ nữ trong tấm ảnh số 2"
```

Lệnh này gọi API có tính phí. Nó chỉ tạo `episodes/002.json` cùng gợi ý ảnh; cần xem và sửa kịch bản, tạo ảnh/giọng bằng dịch vụ bạn chọn, rồi mới dựng. Lệnh từ chối ghi đè tập đã có.

Để tạo ảnh và giọng trực tiếp từ Gemini API, đặt `GEMINI_API_KEY`. Xem trước yêu cầu (không tốn tiền), rồi chạy từng cảnh để kiểm tra chất lượng và giá trước khi tăng số cảnh:

```powershell
python movie.py assets episodes/001.json --max-scenes 1 --dry-run
python movie.py assets episodes/001.json --max-scenes 1
python movie.py assets episodes/001.json --max-scenes 12
```

Lệnh bỏ qua file đã tạo nên có thể chạy tiếp sau lỗi. Model ảnh và TTS có thể đổi bằng `--image-model`, `--tts-model` tùy quyền truy cập API. Kiểm tra chi phí trong bảng sử dụng của nhà cung cấp sau mỗi tập; không chạy cả mùa trước khi biết chi phí thật. Model TTS trong code dùng giọng `Kore`; nghe tập mẫu rồi đổi giọng nếu tiếng Việt không đạt.

Để xuất MP4, tải FFmpeg từ trang chính thức rồi đặt `ffmpeg.exe` và `ffprobe.exe` trong `D:\Movie\tools`, hoặc cài chúng trong PATH. Lệnh dựng thêm chuyển động phóng nhẹ cho từng ảnh và tạo file phụ đề `.srt`. Với mỗi cảnh, cung cấp ảnh PNG/JPG và âm thanh WAV/MP3, sau đó chạy:

```powershell
python movie.py render episodes/001.json
python movie.py approve episodes/001.json
python movie.py package episodes/001.json
```

`approve` ghi SHA-256 của file MP4 và kịch bản đã xem. `package` sẽ từ chối nếu một trong hai bị sửa sau khi duyệt. Gói đăng ở `output/001/publish.json`; việc kết nối API YouTube, Meta và TikTok chỉ thực hiện sau khi có OAuth và quyền ứng dụng tương ứng. TikTok có thể cần bước đăng thủ công hoặc công cụ được chấp thuận.

## Định dạng kịch bản

`episodes/001.json` chứa `series`, `episode`, `title`, `description`, `scenes`. Mỗi cảnh có `caption`, `image`, `audio` và `image_prompt`. Đường dẫn tài sản tính từ thư mục chứa JSON. Tập 1 có 12 cảnh và khoảng 600 từ lời đọc; bản demo ba cảnh chỉ minh họa đường đi của dữ liệu.

## Dòng công việc khi triển khai thật

1. Viết đề cương mùa và kịch bản JSON bằng mô hình ngôn ngữ; kiểm tra mạch truyện, câu chữ và độ dài.
2. Tạo ảnh nhân vật/bối cảnh nhất quán bằng công cụ ảnh AI; tạo lời thoại bằng dịch vụ TTS được phép dùng thương mại.
3. Điền đường dẫn ảnh, âm thanh vào JSON; chạy `check`, `preview`, `render`.
4. Người phụ trách xem MP4, chạy `approve`; bộ đăng chỉ nhận file còn đúng hash đã duyệt.
5. Ghi kết quả đăng và doanh thu thực tế để tính lại hòa vốn hằng tuần.

Không nhập khóa API vào JSON hay mã nguồn. Lưu chúng bằng biến môi trường hoặc kho bí mật khi xây bộ đăng.

## Trang web Studio AI

Hướng dẫn hiện hành, bảng API key và phạm vi tính năng nằm trong [API-SETUP.md](API-SETUP.md). Pipeline web hiện hỗ trợ Gemini/OpenAI, giọng ElevenLabs hoặc Gemini kèm forced alignment, ảnh tham chiếu nhân vật, clip theo nội dung, SRT/VTT và QC trước duyệt. Chưa kết nối xuất bản mạng xã hội.
