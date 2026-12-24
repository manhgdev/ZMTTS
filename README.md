# ZMTTS — Bộ tổng hợp giọng nói AI đa ngôn ngữ (CPU & GPU)

Engine text-to-speech **đa ngôn ngữ (30 ngôn ngữ)** hoạt động **hoàn toàn offline**, chạy mượt trên **cả CPU lẫn GPU**,
đi kèm kho giọng offline và bản thu theo từng ngôn ngữ. Biến file văn bản, phụ đề, hay bất kỳ đoạn text nào
thành audio chất lượng phát hành — trên chính máy của bạn, không giới hạn ký tự, không phí theo lượt.

### 🎧 Nghe thử toàn bộ kho giọng: **https://manhgdev.github.io/ZMTTS/**

### 📦 Dùng thật: module **Giọng Đọc AI** trong app **ZM Tool**

Nghe thử ở trang trên là miễn phí. Muốn dùng để làm việc thì mua module trong app: chọn giọng
nào tải giọng đó (~64 MB), đọc không giới hạn ký tự, chạy offline trên máy bạn, và có sẵn HTTP
API để nối vào script hay công cụ khác.

---

## Vì sao dùng ZMTTS

| | |
|---|---|
| 🎭 **Kho giọng · 30 ngôn ngữ** | Nam, nữ, MC, bình luận viên, kể chuyện, nhân vật — không phải đi thu âm hay train |
| ⚡ **Chạy tốt trên cả CPU & GPU** | CPU thường đã đạt nhanh gấp 16× thời gian thực; có GPU (CUDA/DirectML/CoreML) càng tăng tốc mạnh hơn |
| 🔒 **100% offline** | Text không rời khỏi máy. Đọc hợp đồng, bệnh án, tài liệu nội bộ mà không lo rò rỉ |
| 💸 **Chi phí biên bằng 0** | Đọc cuốn sách 500.000 ký tự cũng miễn phí. Dịch vụ cloud tính tiền từng ký tự |
| 📦 **Cài đặt gọn** | `pip install onnxruntime numpy num2words` — hết. Không cần espeak-ng, không cần build C++ |
| 🇻🇳 **Xử lý tiếng Việt đúng** | Tự tách âm tiết (âm đầu / vần / thanh điệu), đọc đúng số, sẵn 17.839 từ nước ngoài đã phiên âm |
| 🎚 **Điều khiển được** | Tốc độ 0.7–1.5×, độ biến thiên ngữ điệu, khoảng nghỉ giữa câu |

### Hiệu năng đo thật

Đo trên **AMD Ryzen 7 6800HS** (laptop, CPU-only, onnxruntime 1.28):

| Chỉ số | Kết quả |
|---|---|
| Real-time factor (RTF) | **0.060** |
| Tốc độ tổng hợp | **16.5× nhanh hơn thời gian thực** |
| Thông lượng | **~242 ký tự / giây** |
| Nạp model lần đầu | ~4 giây (sau đó giữ trong RAM) |
| RAM mỗi giọng | ~63 MB |
| Chất lượng đầu ra | 22.050 Hz, mono, 16-bit |

> Nghĩa là: một chương truyện 20 phút audio mất **~75 giây** để render. Cả cuốn sách nói
> 10 tiếng mất chưa tới **40 phút** — trên laptop, trong lúc bạn làm việc khác.

---

## Các luồng sử dụng

### 1. Đọc file văn bản → audio

Kéo file `.txt` vào là ra `.wav`. Dùng cho truyện dài, sách nói, tài liệu, bài giảng.

**Yêu cầu nghiệp vụ đi kèm:** tự chia chương theo tiêu đề, render từng chương ra file riêng,
có checkpoint để dừng giữa chừng rồi chạy tiếp, gắn thẻ ID3 (tên sách / chương / tác giả)
khi xuất MP3, và sinh sẵn file playlist.

### 2. Lồng tiếng từ phụ đề `.srt` / `.vtt` → audio khớp timeline

Đây là luồng khó nhất và cũng giá trị nhất. Mỗi dòng phụ đề có mốc bắt đầu — kết thúc, nên
audio sinh ra **phải vừa đúng khung thời gian đó**, nếu không tiếng sẽ trôi khỏi hình.

Cách xử lý:

1. Đọc từng dòng sub, tổng hợp thử ở tốc độ 1.0×
2. So thời lượng audio với độ dài khung → **tự điều chỉnh `length_scale`** cho vừa
3. Nếu co lại vẫn không kịp (câu quá dài so với khung) → cảnh báo dòng đó để người dùng rút gọn lời
4. Chèn khoảng lặng đúng bằng quãng nghỉ giữa các dòng
5. Ghép thành một track liền mạch, ghép vào video bằng `ffmpeg`

**Ứng dụng:** lồng tiếng phim/clip nước ngoài đã có Việt sub, làm bản tiếng Việt cho video
đào tạo, thuyết minh phim tài liệu.

### 3. Kịch bản nhiều nhân vật

Đánh dấu người nói ngay trong text, engine tự đổi giọng theo từng dòng:

```
[Tào Tháo] Ta thà phụ người trong thiên hạ.
[Gia Cát Lượng] Mưu sự tại nhân, thành sự tại thiên.
[Người dẫn] Hai người nhìn nhau hồi lâu.
```

Dùng cho truyện có hội thoại, audio drama, podcast phỏng vấn dựng sẵn.
**Lưu ý kỹ thuật:** cần cache nhiều model cùng lúc (63 MB × số giọng) hoặc nạp theo LRU
để không thổi bay RAM.

### 4. Video ngắn — TikTok, YouTube, Reels

Ưu tiên vòng lặp nhanh: gõ script → nghe thử **một câu** ngay → chỉnh giọng/tốc độ →
render cả bài ra MP3. Không phải chờ render toàn bộ mới biết giọng có hợp không.

### 5. Bản tin tự động / podcast từ RSS

Hẹn giờ: lấy tin → chuẩn hoá text → đọc bằng giọng MC → xuất MP3 + feed podcast.
Vận hành không cần người, chạy được trên VPS rẻ tiền vì không đòi GPU.

### 6. Tổng đài IVR, thông báo công cộng

Render sẵn câu thoại cố định ("Nhấn phím 1 để gặp tổng đài viên"), xuất định dạng
tổng đài cần (8 kHz mono, µ-law). Câu động (số dư, tên khách) gọi qua API lúc chạy.

### 7. Trợ năng và học tập

Đọc tài liệu cho người khiếm thị, người lớn tuổi; biến giáo trình thành bài nghe;
đọc truyện cho trẻ. Vì offline nên dùng được ở nơi mạng yếu và không tốn phí theo trang.

---

## Luồng tích hợp cho ứng dụng bên ngoài

Bốn cửa ngõ, đi từ dễ tới linh hoạt:

### A. CLI — cho script và automation

```bash
ZMTTS say "Xin chào các bạn" --voice "Gia Cát Lượng" --out chao.wav
ZMTTS read truyen.txt --voice "Ngọc Huyền Best" --speed 1.1 --format mp3
ZMTTS srt phim.srt --voice "Nam Minh 1" --fit-timeline --out phim-vi.wav
ZMTTS batch ./kich-ban/ --voice "MC Lại Văn Sâm" --out-dir ./audio/
ZMTTS voices --lang vi          # liệt kê giọng đang có
```

### B. Python SDK — nhúng thẳng vào ứng dụng

```python
from ZMTTS import Engine

engine = Engine(voice="Thảo Chi")          # nạp một lần, tái sử dụng
engine.say("Xin chào.", "chao.wav", speed=1.1)

# Xử lý phụ đề, tự co giãn cho khớp mốc thời gian
engine.dub_subtitles("phim.srt", "phim-vi.wav", fit_timeline=True)

# Lấy PCM thô để tự xử lý tiếp
samples, sample_rate = engine.synth("Một câu ngắn.")
```

### C. HTTP API cục bộ — **tương thích OpenAI**

Đây là điểm mấu chốt để app khác tích hợp mà **không phải viết lại code**. Mọi công cụ
đã hỗ trợ OpenAI TTS chỉ cần trỏ `base_url` về máy bạn là chạy:

```http
POST http://localhost:8080/v1/audio/speech
Content-Type: application/json

{
  "model": "ZMTTS-vi",
  "voice": "Ngọc Huyền Best",
  "input": "Nội dung cần đọc.",
  "speed": 1.0,
  "response_format": "mp3"
}
```

Các endpoint đi kèm:

| Endpoint | Công dụng |
|---|---|
| `GET /v1/voices` | Danh sách giọng đang có + link mẫu nghe thử |
| `POST /v1/audio/speech` | Tổng hợp một đoạn, trả file audio |
| `POST /v1/jobs` | Việc dài (cả cuốn sách) → trả `job_id`, chạy nền |
| `GET /v1/jobs/{id}` | Tiến độ, phần trăm, link tải |
| `POST /v1/subtitles/dub` | Nhận `.srt`, trả audio đã khớp timeline |

### D. Thư mục theo dõi — cho người không lập trình

Thả file `.txt` hay `.srt` vào thư mục `input/`, vài giây sau có audio trong `output/`.
Phù hợp cho cộng tác viên nội dung không muốn đụng tới dòng lệnh.

---

## Định dạng đầu vào / đầu ra

**Vào:** `.txt` · `.srt` · `.vtt` · Markdown · chuỗi thẳng qua API
**Ra:** `.wav` (22.05 kHz) · `.mp3` · `.ogg` · PCM thô · kèm file mốc thời gian từng câu

---

## Trạng thái dự án

Repo này chứa **thư viện nghe thử giọng**. Engine và app đã có, phát hành dưới dạng
module **Giọng Đọc AI** trong app **ZM Tool**.

| Hạng mục | Trạng thái |
|---|---|
| Engine tổng hợp đa ngôn ngữ (ONNX, CPU & GPU) | ✅ Đang chạy |
| Kho giọng offline thuộc 30 ngôn ngữ | ✅ Đang chạy |
| Web nghe thử + lọc theo ngôn ngữ | ✅ Đang chạy |
| **App desktop — module trong ZM Tool** | ✅ Đang chạy |
| **Tải giọng theo nhu cầu** (~64 MB/giọng) | ✅ Đang chạy |
| **HTTP API tương thích OpenAI** | ✅ Đang chạy |
| Đọc file `.txt` hàng loạt | 🔨 Đang làm |
| Lồng tiếng `.srt` khớp timeline | 🔨 Đang làm |
| Kịch bản nhiều nhân vật | 📋 Kế hoạch |
| Xuất MP3 kèm thẻ ID3 | 📋 Kế hoạch |

### Hạn chế đã biết (đang xử lý)

- ~~Từ ngoài từ điển bị bỏ qua im lặng~~ — **đã sửa 08/08/2026**. Âm tiết không tách được
  nay được đánh vần thay, và danh sách những từ đó hiện lên cho người dùng (trong app, và qua
  header `X-TTS-Unknown-Words` của API). Trước đây chữ biến mất khỏi audio mà không ai biết —
  với sách nói dài vài tiếng thì tai người không thể phát hiện.
- ~~Nạp model mất ~4 giây mỗi lần~~ — **đã sửa**. Tiến trình nền giữ ấm 2 model: lần đọc đầu
  ~4 giây, từ lần thứ hai còn 0,1–0,3 giây.
- **Chưa có streaming** — phải render xong cả câu mới phát được, chưa hợp với hội thoại thời gian thực.
- **Ngắt nghỉ mới ở mức câu** — dấu phẩy và dấu chấm phẩy chưa tạo quãng nghỉ riêng.

---

## Kho giọng

Mỗi giọng có một tên gốc `name` dùng chung cho mọi ngôn ngữ giao diện. Khi nhập giọng, công cụ chuẩn hóa Unicode NFC và khoảng trắng, giữ nguyên dấu, chữ hoa, tên riêng và các ký hiệu. Tên tiếng Anh và tiếng Việt đều hiển thị nguyên văn. Dùng `id` để chọn và lưu giọng, dùng `language` để lọc ngôn ngữ nói. Không cần thêm bản dịch tên vào ứng dụng.

Kho offline có 30 ngôn ngữ. [Bảng thống kê theo ngôn ngữ](data/languages.json) được tính lại khi tạo danh mục. Kho gốc gồm 1.542 giọng. Các bản nhập từ ElevenLabs có định danh riêng cho từng cặp giọng và ngôn ngữ.

**Tiếng Việt** gồm giọng đọc phổ thông, MC dẫn chương trình, bình luận viên bóng đá và
quân sự, giọng kể truyện, giọng nhân vật (Tào Tháo, Gia Cát Lượng, Hàn Tín, Châu Tinh Trì,
Thái giám Công Công…), giọng triết lý, giọng trung niên, giọng trending và nhiều sắc thái cảm xúc.

Mỗi giọng có sẵn một đoạn demo kèm kịch bản. Nghe thử tất cả — có bộ lọc theo ngôn ngữ — tại
**[manhgdev.github.io/ZMTTS](https://manhgdev.github.io/ZMTTS/)**.

---

## Yêu cầu hệ thống

- Windows / Linux / macOS
- Python 3.9 trở lên
- CPU x86-64 hoặc ARM64 (chạy tốt không cần GPU; hỗ trợ tăng tốc GPU nếu có)
- RAM: 2 GB (một giọng) · 4 GB trở lên nếu dùng nhiều giọng cùng lúc
- Ổ cứng: ~63 MB mỗi giọng

```bash
pip install onnxruntime numpy num2words
```

---

## Trang nghe thử

Thư mục web trong repo này là trang tĩnh chạy trên GitHub Pages.

```
index.html               trang chính
assets/style.css         giao diện
assets/app.js            lọc, tìm kiếm, trình phát
data/languages.json      mã, tên và số giọng từng ngôn ngữ
data/voices.json         danh sách rút gọn cho tìm kiếm toàn kho
data/voices/<mã>.json    thông tin đầy đủ từng ngôn ngữ
audio/*.mp3              file nghe thử (mono 64 kbps, ~18 MB tổng)
tools/build_manifest.py  script sinh lại audio + voices.json
```

Thêm giọng mới: bỏ vào `voices/<Ngôn ngữ>/<Tên giọng>/` (kèm file `.wav` demo và `.txt`
kịch bản nếu muốn), rồi chạy (cần `ffmpeg` trong PATH):

```bash
python tools/build_manifest.py
git add -A && git commit -m "feat: thêm giọng mới" && git push
```

Ngôn ngữ mới sẽ **tự xuất hiện** trong menu lọc, không cần sửa code.

Chạy thử ở máy: `python -m http.server 8000` rồi mở `http://localhost:8000`
(đừng mở thẳng `index.html` bằng `file://` — trình duyệt sẽ chặn đọc `voices.json`).

> Các file model `.onnx` (~63 MB/giọng, tổng ~3 GB) **không** nằm trong repo này.


### Mã ngôn ngữ trong kho giọng

Trường `language` trong `data/voices.json` lưu mã ngôn ngữ của mẫu âm thanh, ví dụ `vi`, `en`, `zh` hoặc `fil`. Ứng dụng đọc kho giọng cần lọc theo mã và tra tên tiếng Việt bằng `catalog.languageNames[voice.language]` trong cùng file. Website hiển thị mã nếu thiếu tên.

Khi thêm ngôn ngữ, khai báo mã và tên tiếng Việt duy nhất trong `data/languages.json` trước khi tạo kho. Tên phải khớp tên thư mục nguồn. Công cụ nhập Saydi dùng tên này để tạo ID và đường dẫn MP3, vì vậy hãy giữ nguyên các tên đã dùng.

### Dùng kho giọng trong ZM AI Tool và ZM AI Beta

Đọc `data/languages.json` nếu chỉ cần danh sách ngôn ngữ. Khi đã biết mã, tải trực tiếp `data/voices/<mã>.json` (ví dụ `data/voices/vi.json`) để lấy mảng `voices` đầy đủ. Màn hình tìm kiếm toàn kho dùng [danh sách rút gọn](https://raw.githubusercontent.com/manhgdev/ZMTTS/main/data/voices.json), chỉ tải chi tiết theo mã khi cần kịch bản. Không ghép hai danh sách vì chúng dùng chung ID.

Ghép `audio` với `https://raw.githubusercontent.com/manhgdev/ZMTTS/main/` để nghe hoặc tải mẫu. Dùng `id` làm khóa lưu giọng.

- `language` là mã chính dùng để lọc. Engine quyết định ngôn ngữ tổng hợp được hỗ trợ.
- `source` là `zmtts`, `zmai` hoặc `saydi`. Giọng Saydi có thêm `saydiId`, `gender`, `age`, `accent`, `locale`, `category`, `useCase` và `description`. Các trường thiếu hoặc null nghĩa là chưa rõ.
- `script` là lời thoại xem trước, có thể trống hoặc rút gọn. Kiểm tra với audio trước khi dùng cho engine cần bản chép lời chính xác.
- Trong file chi tiết, mọi giọng có cùng bộ trường. Dùng `source === "saydi"` để lấy riêng giọng Saydi. Trường không có thông tin mang giá trị `null`.
- Chạy `python3 tools/import_saydi_voices.py` để cập nhật Saydi hoặc thêm `--use-cache` để dùng lại `.cache/saydi_voices.json`. Cache chỉ lưu trên máy, không cần đưa lên GitHub. Cả hai công cụ cập nhật đồng thời danh sách rút gọn, các file chi tiết và số lượng từng ngôn ngữ. Khi phát hành, đưa toàn bộ `data/` và `assets/app.js` lên cùng phiên bản.

## Danh mục ElevenLabs

Web hiển thị chung một mục **zmAI**. Mặc định **Tất cả** gộp các giọng tiếng Việt từ cả hai nguồn. Chọn **ZMTTS** hoặc **ElevenLabs** để lọc nguồn. Khi đọc dữ liệu, web gắn `engine: "zmai"` và giữ `source` để phân biệt cách sử dụng. Các tệp JSON gốc vẫn tách riêng. Trang mở tiếng Việt trước, tải từng ngôn ngữ khi chọn, tìm theo tên hoặc ID trong ngôn ngữ đang xem và tự hiện thêm 48 giọng mỗi khi cuộn gần cuối danh sách. Có thể bấm **Xem thêm** nếu trình duyệt không hỗ trợ tự cuộn. Nút **Sao chép ID** trả về ID gốc dùng với ElevenLabs. Mã ngôn ngữ biểu thị nhóm trong cache, không xác nhận giọng bản ngữ hay giọng còn khả dụng.

Bản nhập đầu tiên có 8.158 ID duy nhất, 13.802 cặp giọng và ngôn ngữ trên 55 ngôn ngữ, gồm 1.031 bản ghi tiếng Việt. Nguồn chỉ có ID và tên. Danh mục xuất bản chỉ giữ giọng có audio. Trong từng ngôn ngữ, nếu trùng URL hoặc trùng tên đầy đủ sau khi chuẩn hóa khoảng trắng và chữ hoa, công cụ giữ bản hợp lệ đầu tiên. Web ưu tiên MP3 nội bộ sau khi nhập và chỉ dùng URL bên ngoài cho mục chưa chuyển sang offline. Xem số bản có URL hiện tại trong trường `previewCount` của `data/elevenlabs/voices.json`. URL có thể thay đổi hoặc hết hiệu lực. Để nhập lại từ thư mục chứa các phản hồi JSON công khai của `shared-voices`, thêm `--responses đường_dẫn_thư_mục` vào lệnh nhập bên dưới. Danh mục nguồn phục vụ tra cứu. Chỉ dữ liệu đã chuẩn bị trong `data/voices/` được sử dụng cho native TTS.

### Kho native dùng chung

Bản thu được phép clone và phân phối lại dùng ID `elevenlabs--<mã ngôn ngữ>--<providerId>`. Trường `source` lưu nguồn gốc. Hai ứng dụng dùng tiền tố `zmt:` khi chọn giọng. MP3 nằm trong `audio/`. Các bản mới có SHA-256, thời lượng đo bằng ffprobe, văn bản chép tự động và `scriptSource`. Nội dung chép tự động có thể sai, đặc biệt với giọng nói nhanh, tên riêng hoặc bản đa ngôn ngữ. Xem lại lời trước khi dùng cho nội dung cần độ chính xác cao.

Đặt `ZMTTS_DIR` thành đường dẫn tuyệt đối tới thư mục chứa `audio/` và `data/` để dùng kho tại máy. Beta cũng đọc đường dẫn một dòng tại `data/tts/zmai/catalog-root`, còn ZM AI Tool đọc `backend/data/voices/zmtss-root`. Khi dùng kho local, ứng dụng cần có sẵn các model và runtime để tổng hợp không cần mạng. Nếu không cấu hình thư mục local, ứng dụng tải từ GitHub theo nhu cầu.

Chuẩn bị dữ liệu bằng FFmpeg, ffprobe, Python có `httpx`, và trên Apple Silicon dùng `mlx-whisper` với thư mục model Whisper Large v3 Turbo đã có sẵn. Các lệnh dưới đây chạy ở khâu tạo kho, không cần Python trong runtime Rust. Chỉ chọn các bản đã được phép sử dụng. Bỏ phần `--languages vi en` để xử lý cả 10 ngôn ngữ native.

```sh
python3 tools/prepare_elevenlabs.py --languages vi en
python3 tools/transcribe_elevenlabs.py "$WHISPER_MODEL" --languages vi en
python3 tools/refine_elevenlabs.py "$WHISPER_MODEL" --languages vi en
python3 tools/check_native_languages.py "$WHISPER_MODEL" --languages vi en
python3 tools/publish_native.py --languages vi en
python3 -m unittest tools.test_voice_catalog tools.test_elevenlabs tools.test_native_catalog
```

Các bước lưu tiến độ trong `.cache/native/`. Kiểm tra danh sách bị loại trong `.cache/native/review.json`. Lệnh `publish_native.py` chỉ tạo dữ liệu tại máy. Nó không đẩy dữ liệu lên GitHub.

### Trạng thái trên trình duyệt

Trang lưu nguồn, ngôn ngữ, tìm kiếm, sắp xếp, vị trí cuộn, số thẻ, giọng đã chọn, thời điểm phát, tốc độ và âm lượng theo từng tab trong `sessionStorage`. Khi mở lại trang, `localStorage` cung cấp trạng thái gần nhất. F5 sẽ thử phát tiếp nếu trước đó đang nghe. Nếu trình duyệt chặn tự phát, bấm phát để tiếp tục. Các trang JSON được giữ trong bộ nhớ và kiểm tra lại với máy chủ khi tải lại trang. Không lưu khóa API hoặc audio vào bộ nhớ này.

### Đọc dữ liệu

| Tệp | Nội dung |
|---|---|
| `data/elevenlabs/voices.json` | Tổng số ID duy nhất, bản ghi, ngôn ngữ và bản ghi có URL nghe thử |
| `data/elevenlabs/languages.json` | Mảng `code`, `name`, `count` để tạo bộ lọc |
| `data/elevenlabs/voices/vi.json` | Đối tượng có mảng `voices` tiếng Việt. Thay `vi` bằng mã lấy từ danh sách ngôn ngữ |

```json
{
  "id": "elevenlabs--wTJvwlFAK7sKSnLggHpF",
  "name": "Bin - Playful, Friendly & Expressive",
  "language": "vi",
  "source": "elevenlabs",
  "providerId": "wTJvwlFAK7sKSnLggHpF",
  "audio": null,
  "duration": null,
  "script": null,
  "gender": null,
  "accent": null,
  "category": null,
  "description": null
}
```

Dùng cặp `providerId` và `language` làm khóa khi ghép nhiều file. Cùng một ID có thể có tên khác nhau tùy ngôn ngữ. Giá trị chưa biết là `null`. Trường `audio` dùng URL HTTPS của bản nghe thử trực tuyến, còn `duration` tính bằng giây.

### Nhập và cập nhật

Dùng Python 3.10 trở lên. Mỗi file nguồn `<mã>.json` chứa mảng các đối tượng có `id` và `name`. Chạy từ thư mục gốc ZMTTS với bộ cache đầy đủ.

```sh
python3 tools/import_elevenlabs.py ../voiel-hcap-tts-api/voices_cache
python3 -m unittest tools.test_voice_catalog tools.test_elevenlabs
```

Lệnh nhập đọc cache và giữ metadata đã có theo từng cặp ID và ngôn ngữ. Để kiểm tra trước khi xuất, thêm `--checks file.jsonl` với mỗi dòng là một cặp `["sha256-của-URL", "ok"]`. Các trạng thái `404`, `410` và `format` loại bản lỗi. Thiếu kết quả hoặc gặp lỗi tạm thời sẽ dừng ghi. Nếu không truyền tệp kiểm tra, công cụ chỉ lọc theo URL và bản trùng. Nếu cache thiếu một ngôn ngữ đã có, công cụ dừng trước khi ghi. Dùng `--output` trỏ tới một thư mục trống riêng khi thử dữ liệu con. Bản ghi trùng hệt trong một ngôn ngữ được gộp. Hai tên khác nhau cho cùng ID trong cùng ngôn ngữ sẽ báo lỗi để kiểm tra nguồn.

Nếu có quyền truy cập [API danh mục ElevenLabs](https://elevenlabs.io/docs/api-reference/voices/voice-library/get-shared), đặt `ELEVENLABS_API_KEY` trong môi trường của công cụ nhập và chạy một trong hai lệnh sau. Không đưa khóa vào website hoặc JSON.

```sh
python3 tools/import_elevenlabs.py ../voiel-hcap-tts-api/voices_cache --sync vi en
python3 tools/import_elevenlabs.py ../voiel-hcap-tts-api/voices_cache --sync all
```

Với `--sync all`, công cụ duyệt một lần toàn bộ thư viện theo trang 100 giọng, tự chờ khi API giới hạn tốc độ, chỉ bổ sung metadata cho ID có sẵn và chọn URL nghe thử khớp ngôn ngữ. Nếu API báo lỗi, quá trình dừng trước khi ghi danh mục. Website không gọi API bằng khóa và không tự tạo audio tính phí.
