# 🤖 Asynchronous CLI LLM Client (Gemini & Local LLMs)

Dự án này là một ứng dụng giao tiếp với LLM qua giao diện dòng lệnh (CLI), được xây dựng dựa trên nền tảng **bất đồng bộ (asynchronous)** của Python (`asyncio` và `httpx`). Chương trình hỗ trợ cả Cloud Gemini API chính thức và các mô hình Local LLM cục bộ (thông qua Ollama, LM Studio, vLLM).

---

## 🌟 Tính năng chính

- **Bất đồng bộ toàn phần (Async Full-Stack)**: Event Loop điều phối mạng phi chặn, giúp tối ưu hóa CPU về gần mức 0% trong lúc đợi I/O mạng.
- **Side Thread Input**: Sử dụng `asyncio.to_thread` cho luồng nhập bàn phím, đảm bảo CLI không bị đóng băng khi có tác vụ mạng song song.
- **Hỗ trợ đa chế độ**:
  - **Cloud Mode**: Kết nối tới mô hình Gemini của Google (ví dụ `gemini-2.5-flash`).
  - **Local Mode**: Tương thích hoàn toàn với chuẩn OpenAI API để chạy với Ollama/LM Studio cục bộ.
  - **Mock Mode**: Tự động dự phòng phản hồi giả lập khi không có mạng hoặc chưa cấu hình API key.
- **Đo lường chi tiết (Turn Stats)**: Tính toán số lượng tokens (qua `tiktoken`), đối soát lượng token thực tế trả về từ API và ước tính chi phí (USD) tức thời.
- **Lịch sử trò chuyện**: Tự động nạp/lưu và quản lý ngữ cảnh hội thoại (`ChatHistory`) dạng in-memory và lưu file JSON cục bộ.

---

## 📁 Cấu trúc thư mục dự án

```text
llm/
├── .env.example                  # File cấu hình môi trường mẫu
├── README.md                     # Tài liệu hướng dẫn sử dụng chi tiết (file này)
├── pyproject.toml                # Cấu hình ruff, black, mypy
├── requirements.txt              # Danh sách thư viện phụ thuộc
├── main.py                       # Điểm chạy ứng dụng chính (Entry Point)
├── benchmark.py                  # Kịch bản đo lường hiệu năng
├── tests/                        # Thư mục chứa các unit tests
│   └── test_agent.py             # Bộ kiểm thử đơn vị
├── vault/docs/phase1/            # Tài liệu kiến trúc dự án
│   ├── md/                       # Các tài liệu giải thích chi tiết
│   └── diagram/                  # Bộ sơ đồ SVG & Excalidraw mô tả kiến trúc
└── src/
    ├── agent/
    │   ├── executor/             # Chứa logic vòng lặp chính và bootstrapping
    │   └── memory/               # Quản lý bộ nhớ ngữ cảnh ChatHistory
    ├── models/                   # Lớp kết nối API Cloud & Local LLM
    └── utils/                    # Các tiện ích bổ trợ (in ấn, đếm token, cost)
```

---

## 🛠️ Hướng dẫn cài đặt & Chạy ứng dụng

### 1. Chuẩn bị môi trường ảo Python
Khuyến nghị sử dụng Python 3.11+.

```bash
# Tạo môi trường ảo
python3 -m venv .venv

# Kích hoạt môi trường ảo
source .venv/bin/activate  # Trên Linux/macOS
.venv\Scripts\activate     # Trên Windows

# Cài đặt các thư viện phụ thuộc
pip install -r requirements.txt
```

### 2. Cấu hình biến môi trường
Sao chép file cấu hình mẫu và điền các thông số của bạn:

```bash
cp .env.example .env
```

* **Nếu dùng Cloud Gemini**: Hãy đặt `USE_LOCAL_LLM=false` và nhập `GEMINI_API_KEY`.
* **Nếu dùng Local LLM (Ollama)**: Đảm bảo Ollama đang chạy trên máy của bạn (`ollama run llama3.2:3b`), đặt `USE_LOCAL_LLM=true` và đảm bảo đường dẫn `LOCAL_API_BASE` chính xác.

### 3. Chạy ứng dụng chính
Khởi động chương trình chat tương tác qua CLI:

```bash
python3 main.py
```

### 4. Chạy Unit Tests
Kiểm tra tính ổn định của mã nguồn thông qua bộ test có sẵn:

```bash
python3 -m unittest discover tests
```

### 5. Chạy Benchmark
Đo lường độ trễ token đầu tiên, tính chính xác của bộ đếm token, độ tin cậy của ngữ cảnh và chống rò rỉ khóa bảo mật:

```bash
python3 benchmark.py
```

---

## 📊 Bộ sơ đồ kiến trúc & Quy trình vận hành

Hệ thống đi kèm bộ **9 sơ đồ chi tiết** lưu tại `vault/docs/phase1/diagram/event_loop_threading/` giúp bạn hình dung toàn bộ luồng xử lý:

1. **`event-loop-cycle.svg`**: Vòng lặp 3 bước cốt lõi điều phối Task/I/O.
2. **`coroutine-lifecycle.svg`**: Trạng thái và tài nguyên tiêu thụ của Coroutine qua từng giai đoạn.
3. **`await-points-map.svg`**: Vị trí các điểm treo coroutine nhường CPU trong mã nguồn.
4. **`blocking-vs-nonblocking.svg`**: Cách thức `asyncio.to_thread` giải cứu Main Thread khỏi bị đóng băng.
5. **`thread-pool-architecture.svg`**: Cơ chế hoạt động của ThreadPool quản lý Side Threads.
6. **`sse-chunk-reception.svg`**: Quy trình 9 bước truyền tải chunk từ socket mạng lên tầng ứng dụng.
7. **`chat-turn-timeline.svg`**: Trục thời gian (timeline) chi tiết từ lúc nhập prompt đến khi lưu lịch sử.
8. **`resource-consumption.svg`**: So sánh mức tiêu thụ tài nguyên thực tế.
9. **`event-loop-shutdown.svg`**: Quy trình giải phóng bộ nhớ và kết thúc tiến trình an toàn.
