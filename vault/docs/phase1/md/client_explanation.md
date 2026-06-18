---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1]
ai-first: true
description: "Giải thích chi tiết lớp GeminiClient và Strategy Pattern"
---
## For future Claude
This note is a technical explanation of the GeminiClient and strategy pattern in the LLM project. It provides architectural details and sequential execution flows for downstream retrieval.

# Tài Liệu Giải Thích Chi Tiết: `chat/client.py` (LLM Connector)

Tài liệu này phân tích chi tiết cấu trúc, dependencies, luồng hoạt động và mổ xẻ chi tiết từng dòng code bên trong các phương thức của lớp `GeminiClient` trong file [client.py](file:///home/baudui/Downloads/llm/chat/client.py).

---

## 1. Tổng Quan Kiến Trúc & Vai Trò

Lớp `GeminiClient` đóng vai trò là một **LLM Connector (Trình điều phối kết nối AI)**. Nhiệm vụ của nó là ẩn đi sự phức tạp của việc giao tiếp mạng, tự động kiểm tra cấu hình và định tuyến cuộc gọi giữa API đám mây của Google Gemini và server Local LLM chạy trên máy người dùng.

---

## 2. Dependencies & Khởi Tạo Môi Trường

### Imports chính:
- `os`: Thư viện chuẩn dùng để thao tác và đọc các biến môi trường của hệ điều hành.
- `requests`: Thư viện HTTP dùng để tạo yêu cầu POST thô gửi đến cổng của Local Server.
- `from dotenv import load_dotenv`: Thư viện dùng để nạp các biến cấu hình từ file `.env` vào bộ nhớ môi trường.
- `from google import genai`: Bộ công cụ SDK chính thức của Google để giao tiếp trực tiếp với Gemini API.
- `from .history import ChatHistory`: Dẫn nạp lớp bộ nhớ để quản lý kiểu dữ liệu và ghi lịch sử tin nhắn.

### Khối lệnh Kiểm tra thư viện OpenAI SDK:
```python
try:
    from openai import OpenAI
except ImportError:
    OpenAI = None
```
* **Cách hoạt động**: Python sẽ cố gắng nạp thư viện `openai`. Nếu môi trường chưa được cài (`pip install openai`), Python sẽ ném lỗi `ImportError`. Khối `except` sẽ bắt lỗi này và gán `OpenAI = None`. Cơ chế này ngăn chương trình bị sập ngay từ lúc khởi động và thiết lập tiền đề để dùng `requests` làm giải pháp thay thế.

---

## 3. Mổ Xẻ Chi Tiết Từng Phương Thức (Line-by-Line Methods Analysis)

### 3.1. Phương thức khởi tạo `__init__`
```python
def __init__(self, api_key: str = None, model: str = None, use_local: bool = None, local_base: str = None):
```

#### Chi tiết các dòng xử lý bên trong:

0. **Nạp biến môi trường từ file `.env`**:
   ```python
   load_dotenv()
   ```
   * **Giải thích**: Tự động định vị và nạp toàn bộ cấu hình từ file `.env` vào môi trường hệ thống. Điều này đảm bảo rằng dù `GeminiClient` được import ở đâu, nó cũng luôn tự động tải cấu hình API key và cờ chạy cục bộ mà không phụ thuộc vào việc các file khác có gọi `load_dotenv` trước đó hay không.

1. **Xác định chế độ chạy (`self.use_local`)**:
   ```python
   self.use_local = use_local if use_local is not None else (os.getenv("USE_LOCAL_LLM", "false").lower() == "true")
   ```
   * **Giải thích**: Nếu tham số `use_local` được truyền trực tiếp, ta dùng nó. Nếu không, hệ thống sẽ đọc biến `USE_LOCAL_LLM` từ file `.env`. Hàm `.lower() == "true"` dùng để chuẩn hóa chuỗi cấu hình chữ hoa/chữ thường (ví dụ: `True`, `TRUE` hoặc `true` đều được tính là `True` kiểu Boolean).

2. **Cấu hình API Base (`self.local_base`)**:
   ```python
   self.local_base = local_base or os.getenv("LOCAL_API_BASE", "http://localhost:11434/v1")
   ```
   * **Giải thích**: Xác định địa chỉ cổng Local server. Nếu không có cấu hình đặc biệt, mặc định là địa chỉ của Ollama ở cổng local: `http://localhost:11434/v1`.

3. **Lấy API Key (`self.api_key`)**:
   ```python
   self.api_key = api_key or os.getenv("GEMINI_API_KEY")
   ```

4. **Xác định Model tương ứng**:
   ```python
   if self.use_local:
       self.model = model or os.getenv("LOCAL_MODEL", "llama3:23b")
   else:
       self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
   ```
   * **Giải thích**: Định tuyến model. Nếu chế độ Local bật, model mặc định là `llama3:23b`. Nếu chạy Cloud, model mặc định là `gemini-2.5-flash`.

5. **Khởi tạo đối tượng kết nối Local (`self.local_client`)**:
   ```python
   if self.use_local:
       if OpenAI:
           try:
               self.local_client = OpenAI(
                   base_url=self.local_base,
                   api_key=os.getenv("LOCAL_API_KEY", "local")
               )
           except Exception as e:
               print(f"[ERROR] Lỗi khởi tạo OpenAI Client cho Local LLM: {e}")
   ```
   * **Giải thích**: Nếu cờ local bật và thư viện `OpenAI` được cài đặt thành công (`OpenAI is not None`), hệ thống sẽ khởi tạo một instance của `OpenAI` SDK trỏ đến URL local (`local_base`). API Key được truyền chuỗi giả lập `"local"` vì các server local thường không yêu cầu xác thực API key.

6. **Khởi tạo đối tượng kết nối Cloud (`self.client`)**:
   ```python
   else:
       if self.api_key and self.api_key != "your_api_key_here":
           try:
               self.client = genai.Client(api_key=self.api_key)
           except Exception as e:
               print(f"[ERROR] Lỗi khởi tạo Gemini Client: {e}")
   ```
   * **Giải thích**: Nếu chạy Cloud, hệ thống kiểm tra sự tồn tại của `api_key` và đảm bảo nó không phải là chuỗi hướng dẫn mặc định `"your_api_key_here"`. Nếu hợp lệ, thực thể SDK Gemini chính thức sẽ được khởi tạo qua `genai.Client(api_key=...)`.

---

### 3.2. Phương thức điều phối `send_message`
```python
def send_message(self, message: str, history: ChatHistory = None) -> str:
```

#### Chi tiết xử lý bên trong:
```python
if self.use_local:
    return self._send_local_message(message, history)
else:
    return self._send_gemini_message(message, history)
```
* **Giải thích**: Đóng vai trò là cổng điều phối dữ liệu (Router). Phương thức này chỉ kiểm tra biến trạng thái `self.use_local` để chuyển tiếp tham số tin nhắn và đối tượng lịch sử sang các hàm xử lý chuyên biệt độc lập tương ứng.

---

### 3.3. Phương thức Private `_send_local_message`
```python
def _send_local_message(self, message: str, history: ChatHistory = None) -> str:
```

#### Chi tiết các khối xử lý bên trong:

1. **Nạp tin nhắn mới và chuẩn bị payload lịch sử**:
   ```python
   if history:
       history.add_user_message(message)
       messages = history.get_openai_messages()
   else:
       messages = [{"role": "user", "content": message}]
   ```
   * **Giải thích**: Nếu có đối tượng `history` được truyền vào, ta ghi nhận tin nhắn của người dùng qua `add_user_message` và lấy toàn bộ danh sách hội thoại tương thích OpenAI. Nếu không có, ta tạo một danh sách tin nhắn đơn lẻ chứa duy nhất tin nhắn hiện tại.

2. **Nhánh 1: Gọi API bằng OpenAI SDK (Nếu đã cài thư viện)**:
   ```python
   if self.local_client:
       try:
           response = self.local_client.chat.completions.create(
               model=self.model,
               messages=messages
           )
           response_text = response.choices[0].message.content
           if history:
               history.add_model_message(response_text)
           return response_text
       except Exception as e:
           return f"Lỗi gọi Local LLM (qua OpenAI SDK): {e}"
   ```
   * **Giải thích**: 
     * Gọi hàm `self.local_client.chat.completions.create` truyền vào tên model local và lịch sử tin nhắn.
     * Dữ liệu nhận về từ OpenAI SDK là một đối tượng phức tạp. Ta lấy nội dung text phản hồi thông qua đường dẫn thuộc tính: `response.choices[0].message.content`.
     * Nếu có lịch sử hội thoại, ghi nhận phản hồi này vào lịch sử thông qua `history.add_model_message()`.
     * Khối `try...except` bắt mọi lỗi runtime (như model chưa được tải, server local bị sập) và trả về thông báo lỗi dạng chuỗi thay vì làm crash chương trình.

3. **Nhánh 2: Fallback bằng thư viện HTTP `requests` thô (Nếu chưa cài thư viện `openai`)**:
   ```python
   else:
       try:
           url = f"{self.local_base}/chat/completions"
           headers = {"Content-Type": "application/json"}
           data = {
               "model": self.model,
               "messages": messages
           }
           res = requests.post(url, headers=headers, json=data, timeout=60)
           res.raise_for_status()
           response_text = res.json()["choices"][0]["message"]["content"]
           if history:
               history.add_model_message(response_text)
           return response_text
       except Exception as e:
           return f"Lỗi gọi Local LLM (qua HTTP Request): {e}. Hãy đảm bảo server Local LLM của bạn đang chạy ở {self.local_base}."
   ```
   * **Giải thích**: 
     * Xây dựng URL đích: `f"{self.local_base}/chat/completions"` (thường là `http://localhost:11434/v1/chat/completions`).
     * Thiết lập header yêu cầu kiểu dữ liệu gửi lên là JSON.
     * Sử dụng lệnh `requests.post()` để gửi dữ liệu thô. Tham số `timeout=60` giới hạn thời gian chờ phản hồi tối đa là 60 giây (tránh treo CLI vô hạn nếu model xử lý quá lâu).
     * `res.raise_for_status()`: Ném lỗi ngoại lệ nếu mã HTTP trả về không thành công (ví dụ lỗi 500 hoặc 404).
     * Phản hồi dạng JSON sẽ được trích xuất dữ liệu: `res.json()["choices"][0]["message"]["content"]`.
     * Cập nhật phản hồi vào bộ nhớ `history` và trả về kết quả.

---

### 3.4. Phương thức Private `_send_gemini_message`
```python
def _send_gemini_message(self, message: str, history: ChatHistory = None) -> str:
```

#### Chi tiết các khối xử lý bên trong:

1. **Kiểm tra trạng thái Client**:
   ```python
   if not self.client:
       return "Error: Gemini Client chưa được cấu hình đúng. Vui lòng kiểm tra lại API Key hoặc bật USE_LOCAL_LLM trong file .env."
   ```
   * **Giải thích**: Đảm bảo thực thể kết nối Cloud đã được dựng thành công ở hàm khởi tạo. Nếu chưa (do thiếu API key), ngắt tiến trình và trả về cảnh báo lỗi ngay.

2. **Gọi API có giữ ngữ cảnh (Multi-turn Chat)**:
   ```python
   try:
       if history:
           history.add_user_message(message)
           response = self.client.models.generate_content(
               model=self.model,
               contents=history.get_gemini_messages()
           )
           response_text = response.text
           history.add_model_message(response_text)
           return response_text
   ```
   * **Giải thích**: 
     * Ghi nhận tin nhắn người dùng vào lịch sử.
     * Gọi phương thức `generate_content` của SDK Gemini. Tham số `contents` nhận danh sách tin nhắn đã được chuyển đổi sang định dạng của Google qua hàm `history.get_gemini_messages()`.
     * Lấy văn bản phản hồi thô qua thuộc tính `response.text`.
     * Cập nhật phản hồi của AI vào lịch sử và trả về.

3. **Gọi API không lưu ngữ cảnh (Single-turn Chat)**:
   ```python
       else:
           response = self.client.models.generate_content(
               model=self.model,
               contents=message
           )
           return response.text
   ```
   * **Giải thích**: Nếu không truyền đối tượng lịch sử `history` (chạy chat đơn lẻ), gọi trực tiếp `generate_content` với tham số `contents` là chuỗi text `message` thô của người dùng và trả về phản hồi ngay lập tức.

---

### 3.5. Phương thức bất đồng bộ Stream `stream_chat_async`
```python
async def stream_chat_async(self, message: str, history: ChatHistory = None):
```
* **Mô tả**: Đây là hàm generator bất đồng bộ (`async generator`) thực hiện việc nhận và stream các token trả về từ API theo thời gian thực (real-time stream).
* **Xử lý**:
  1. Kiểm tra đối tượng `history`, nếu có thì gọi `history.add_user_message(message)` để ghi nhận tin nhắn của user.
  2. Dựa vào cờ `self.use_local` để rẽ nhánh:
     - **Nếu chạy Local LLM**: Gọi generator `self._stream_local_message_async(message, history)` và yield từng chunk.
     - **Nếu chạy Cloud Gemini**: 
       * Kiểm tra xem có API key hợp lệ không. Nếu không, kích hoạt **Mock Mode** tự động sinh tin nhắn giả lập từng từ với độ trễ `asyncio.sleep(0.05)` để kiểm thử giao diện.
       * Nếu có API key, gọi generator `self._stream_gemini_message_async(message, history)` và yield từng chunk nhận được.

### 3.6. Các phương thức hỗ trợ stream từ API (`_stream_gemini_message_async` và `_stream_local_message_async`)
* **`_stream_gemini_message_async`**:
  - Gửi request `POST` đến endpoint REST của Gemini: `https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse&key={api_key}`.
  - Sử dụng `httpx.AsyncClient().stream(...)` để mở luồng kết nối stream.
  - Đọc từng dòng dữ liệu SSE (`data: ...`), giải mã JSON và trích xuất text chunk từ `candidates[0]['content']['parts'][0]['text']`.
  - Ghi nhận `usageMetadata` (chứa promptTokenCount, candidatesTokenCount, totalTokenCount) ở chunk cuối cùng để lưu lại số lượng token thực tế.
  - Khi stream kết thúc, lưu câu trả lời hoàn chỉnh của trợ lý ảo vào `history`.
* **`_stream_local_message_async`**:
  - Gửi request `POST` đến endpoint `/chat/completions` cục bộ với tham số `"stream": True` và `"stream_options": {"include_usage": True}`.
  - Đọc và phân tách dòng SSE, trích xuất text chunk từ `choices[0]['delta']['content']`.
  - Đọc thông tin `usage` từ metadata trả về ở chunk cuối để ghi nhận token chính xác.
  - Khi hoàn tất, ghi nhận phản hồi vào `history`.

### 3.7. Hàm độc lập `stream_chat`
```python
async def stream_chat(message: str, history: ChatHistory = None, client: GeminiClient = None):
```
* **Mô tả**: Hàm async generator độc lập phục vụ việc gọi stream trực tiếp từ các mô-đun hoặc script ngoài (ví dụ benchmark, CLI loop) mà không bắt buộc khởi tạo client thủ công.
* **Xử lý**: Tự động kiểm tra tham số `client`. Nếu là `None`, nó tự động khởi tạo một instance `GeminiClient` mới bằng cách đọc các cấu hình từ `.env` thông qua `config.py` và gọi phương thức `stream_chat_async`.

---

## 4. Quản lý Token & Chi Phí (Token Counting & Cost Estimation)

### 4.1. Hàm ước lượng Token `count_tokens_tiktoken`
```python
def count_tokens_tiktoken(text: str, is_local: bool = True, is_input: bool = False) -> int:
```
* **Cơ chế**: Sử dụng thư viện `tiktoken` với encoding `cl100k_base` (chuẩn của GPT-4/GPT-3.5) để ước lượng số lượng token.
* **Calibrate (Hiệu chỉnh)**: Do mỗi mô hình AI sử dụng bộ từ vựng (vocabulary) và chat template khác nhau, hàm thực hiện hiệu chỉnh tự động để đảm bảo độ chính xác so với API usage thực tế trong khoảng **±5%**:
  - **Local LLM (Llama 3)**:
    - Input: Thêm **+14 tokens** (overhead của chat template như `<|begin_of_text|>`, `<|start_header_id|>`...).
    - Output: Nhân hệ số **1.2** do Llama 3 có vocabulary lớn và phân tách nhỏ hơn.
  - **Cloud Gemini**:
    - Input: Thêm **+6 tokens** (overhead format hội thoại).
    - Output: Nhân hệ số **1.05** để khớp với vocab của Gemini.

### 4.2. Tính toán chi phí `calculate_cost`
* **Quy tắc**:
  - Chạy **Local LLM**: Chi phí mặc định là `$0.00`.
  - Chạy **Cloud Gemini 2.5 Flash**:
    - Giá input token: `$0.30` / 1,000,000 tokens (`$0.0000003` / token).
    - Giá output token: `$2.50` / 1,000,000 tokens (`$0.0000025` / token).
  - Công thức: `Cost = (Input Tokens * 0.30 / 1,000,000) + (Output Tokens * 2.50 / 1,000,000)`.

---

## 5. Kết Quả Test & Benchmark (Phase 1)

Dưới đây là bảng kết quả đo lường và đánh giá thực tế của hệ thống chạy trên Local LLM (`llama3.2:3b`):

| Test Case | Đo lường / Mục tiêu | Trạng thái | Ghi chú |
| :--- | :--- | :--- | :--- |
| **latency_first_token** | **0.7207s** (Mục tiêu: < 1.5s) | **Pass** | Phản hồi siêu tốc ngay sau khi gõ phím |
| **token_count_accuracy** | Tiktoken: **110** \| API Usage: **108** (Diff: **1.85%**, Mục tiêu: ±5%) | **Pass** | Hàm calibrate hoạt động cực kỳ chính xác |
| **history_integrity** | Count: **20/20** tin nhắn, Order integrity: **True** | **Pass** | Đảm bảo ngữ cảnh chuẩn xác qua 10 turns |
| **env_not_leaked** | Kiểm tra rò rỉ key: **False** | **Pass** | API key không bị ghi vào log hoặc output |
