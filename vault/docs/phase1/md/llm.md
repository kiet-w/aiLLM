---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1]
ai-first: true
description: "Tài liệu tổng quan về luồng dữ liệu LLM và các mô hình"
---
## For future Claude
This note is a technical explanation of the LLM dataflow and models in the LLM project. It provides architectural details and sequential execution flows for downstream retrieval.

# LLM Project Documentation

![[../diagram/architecture_overview.svg]]

## 1. Tổng quan Kiến trúc (Component Overview)

Dự án được cấu trúc theo mô hình bất đồng bộ phân lớp chuyên biệt, bao gồm các thành phần sau:
1. **CLI Presentation Layer (`main.py` & `src/cli/main_loop.py`)**: Composition Root chứa điểm khởi chạy ứng dụng. Nó điều phối vòng lặp chính CLI bất đồng bộ, khởi tạo client, nhận input không chặn từ user qua helper `ainput()` (bọc `asyncio.to_thread`) và gọi Helper in ấn giao diện/kết quả.
2. **Presentation Helper (`src/cli/terminal.py`)**: Chứa các hàm giao diện phụ trách in ấn tiêu đề (`print_banner`) và tính toán, định dạng, in ấn bảng thống kê token/cost của lượt chat (`print_turn_stats`).
3. **Orchestrator Client Facade (`src/llm/client.py`)**: Đóng vai trò là cổng điều phối chính (`LLMClient` / `GeminiClient` alias). Nó có nhiệm vụ làm cầu nối, định tuyến các lệnh gọi và duy trì tương thích ngược cho unit tests. Hàm độc lập `stream_chat()` cũng nằm inline trong file này.
4. **Base LLM Client (`src/llm/base.py`)**: Định nghĩa Abstract Base Class `BaseLLMClient` chứa giao diện chung và các thuộc tính bắt buộc cho toàn bộ LLM Connectors.
5. **Gemini Cloud Connector (`src/llm/cloud/gemini.py`)**: Đóng gói các phương thức kết nối với dịch vụ Cloud Gemini của Google qua `google-genai` SDK, kế thừa `BaseLLMClient`.
6. **Local LLM Connector (`src/llm/local/openai_compatible.py`)**: Đóng gói các phương thức kết nối với Local LLM Server (Ollama, vLLM, LM Studio) qua OpenAI SDK hoặc HTTP requests fallback, kế thừa `BaseLLMClient`.
7. **Client Factory (`src/llm/factory.py`)**: Triển khai Factory Pattern (`create_llm_client()`) để sinh Connector phù hợp dựa vào cấu hình môi trường.
8. **Custom Exceptions (`src/llm/exceptions.py`)**: Định nghĩa các lỗi tuỳ chỉnh (`LLMError`, `LocalLLMConnectionError`, `CloudLLMError`).
9. **Token & Cost Helper (`src/utils/helpers.py`)**: Cung cấp các hàm xử lý độc lập để đếm token (`count_tokens_tiktoken`) và ước tính chi phí (`calculate_cost`), cùng helper `ainput()` để đọc input phi chặn — tất cả gộp trong một file duy nhất.
10. **RAM & Disk History Layer (`src/core/memory.py`)**: Quản lý bộ nhớ RAM lưu lịch sử tin nhắn và đồng bộ xuống đĩa dưới dạng tệp `chat_history.json` qua `ChatHistory`.

---

## 2. Các Dependencies (Dependencies Injection)

Dự án thực hiện manual injection các đối tượng phụ thuộc qua hàm khởi tạo `__init__` hoặc tham số phương thức:
* **`ChatHistory`**: Được inject vào tham số `history` của các phương thức gửi tin nhắn/stream tin nhắn để lưu trữ và duy trì ngữ cảnh.
* **`httpx`**: Dùng để mở kết nối stream HTTP (SSE) bất đồng bộ cho cả Cloud và Local.
* **`tiktoken`**: Inject bộ mã hóa `cl100k_base` để ước lượng số lượng token.
* **`google-genai`**: SDK chính thức của Google để kết nối và gọi Gemini API.
* **`openai`**: SDK tương thích ngược để gọi các API Local LLM.
* **`requests`**: Fallback khi chưa cài đặt SDK `openai`.

---

## 3. Phân tích chi tiết các file và phương thức (Component Detail)

### 3.1. [main.py](file:///home/baudui/Downloads/llm/main.py) & [main_loop.py](file:///home/baudui/Downloads/llm/src/cli/main_loop.py)
* **`initialize_client()`** (trong `src/llm/initialize.py`):
  - **Tham số**: Không.
  - **Logic**: Nạp cấu hình từ `.env` qua `src/utils/config.py`. Trả về đối tượng `LLMClient` thích hợp dựa trên cờ chạy local hay cloud. Cho phép người dùng nhập API Key thủ công qua helper `ainput()` phi chặn (bọc `asyncio.to_thread(input, ...)`) nếu thiếu biến môi trường.
  - **Giá trị trả về**: `LLMClient`.
* **`main_async()`**:
  - **Tham số**: Không.
  - **Logic**:
    1. Gọi `print_banner()` từ `src/cli/terminal.py`.
    2. Khởi tạo `LLMClient` bằng `await initialize_client()`.
    3. Nạp lịch sử cũ từ đĩa `history.load_from_file("chat_history.json")`.
    4. Tạo vòng lặp vô hạn `while True`. Nhận dữ liệu input từ bàn phím bằng `await ainput(...)` (helper phi chặn từ `src/utils/helpers.py`) để tránh chặn event loop.
    5. Kiểm tra từ khóa thoát `'exit'` hoặc `'quit'` để dừng vòng lặp.
    6. Gọi `stream_chat(user_msg, history, client)` để bắt đầu stream response và in trực tiếp từng token ra terminal.
    7. Sau khi stream xong, gọi `print_turn_stats(user_msg, response_text, history, client)` để in bảng stats.
    8. Gọi `history.save_to_file("chat_history.json")` để đồng bộ lịch sử hội thoại xuống đĩa dưới dạng JSON.
  - **Giá trị trả về**: `None`.
* **`main()`** (trong `main.py`):
  - **Tham số**: Không.
  - **Logic**: Gọi `asyncio.run(main_async())` để khởi động ứng dụng bất đồng bộ và bắt tín hiệu ngắt `KeyboardInterrupt` để thoát sạch.
  - **Giá trị trả về**: `None`.

### 3.2. [src/cli/terminal.py](file:///home/baudui/Downloads/llm/src/cli/terminal.py)
* **`print_banner()`**:
  - **Tham số**: Không.
  - **Logic**: In banner chào mừng của CLI.
  - **Giá trị trả về**: `None`.
* **`print_turn_stats(user_msg, response_text, history, client)`**:
  - **Tham số**: `user_msg` (`str`), `response_text` (`str`), `history` (`ChatHistory`), `client` (`LLMClient`).
  - **Logic**:
    1. Tính số lượng input token thực tế (hoặc lịch sử tin nhắn) bằng `count_tokens_tiktoken`.
    2. Tính số lượng output token của `response_text` bằng `count_tokens_tiktoken`.
    3. Ước tính chi phí USD qua `calculate_cost`.
    4. Lấy siêu dữ liệu `last_usage_metadata` thực tế từ API để đối soát.
    5. In bảng kết quả thống kê chi tiết ra terminal.
  - **Giá trị trả về**: `None`.

### 3.3. [src/llm/client.py](file:///home/baudui/Downloads/llm/src/llm/client.py)
* **`LLMClient.__init__(api_key, model, use_local, local_base)`**:
  - **Tham số**:
    - `api_key` (`str`, optional): Khóa API cho Cloud Gemini.
    - `model` (`str`, optional): Tên model LLM.
    - `use_local` (`bool`, optional): Cờ kích hoạt chạy local.
    - `local_base` (`str`, optional): Base URL cho API Local.
  - **Logic**: Xác định chế độ chạy. Nếu local, khởi tạo `LocalLLMConnector`. Nếu cloud, khởi tạo `GeminiCloudConnector`.
* **`@property client` / `@property local_client`**:
  - **Logic**: Các properties trả về thực thể client bên trong connector tương ứng (phục vụ khả năng tương thích ngược cho unit tests).
* **`@property last_usage_metadata` / `@last_usage_metadata.setter`**:
  - **Logic**: Getter/Setter cho siêu dữ liệu token từ Connector.
* **`send_message(message, history)`**:
  - **Tham số**: `message` (`str`), `history` (`ChatHistory`).
  - **Logic**: Ghi nhận tin nhắn người dùng vào `history`, sau đó chuyển tiếp tin nhắn cho phương thức `send_message` của Connector đang hoạt động.
  - **Giá trị trả về**: `str` phản hồi đầy đủ.
* **`stream_chat_async(message, history)`**:
  - **Tham số**: `message` (`str`), `history` (`ChatHistory`).
  - **Logic**: `async generator` ghi nhận tin user vào `history`. Gọi stream từ Connector tương ứng và yield ra từng chunk. Hỗ trợ sinh mock response nếu không cấu hình API Key ở Cloud.
  - **Giá trị trả về**: `async generator` trả về các token phản hồi (`str`).
* **`stream_chat(message, history, client)`**:
  - **Tham số**: `message` (`str`), `history` (`ChatHistory`), `client` (`LLMClient`).
  - **Logic**: Hàm độc lập bất đồng bộ (inline trong cùng file `client.py`). Tự động khởi tạo `LLMClient` mặc định từ `.env` nếu `client` là `None`, sau đó stream phản hồi.

### 3.4. [src/llm/cloud/gemini.py](file:///home/baudui/Downloads/llm/src/llm/cloud/gemini.py)
* **`GeminiCloudConnector.__init__(api_key, model)`**: Lưu cấu hình API client.
* **`send_message(message, history)`**: Gửi tin nhắn đồng bộ đến Gemini API. Cập nhật lịch sử và trả về văn bản phản hồi.
* **`stream_chat_async(message, history)`** (inline trong cùng file):
  - **Logic**:
    1. Chuyển lịch sử sang định dạng tin nhắn của Gemini (sử dụng `get_gemini_messages()` trả về `[{"role": ..., "parts": [{"text": ...}]}]`).
    2. Thiết lập URL stream REST: `https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse&key={api_key}`.
    3. Mở kết nối stream bất đồng bộ qua `httpx.AsyncClient().stream("POST", ...)`.
    4. Parse dòng SSE (`data: `), trích xuất text chunk từ `candidates[0]['content']['parts'][0]['text']` và yield.
    5. Đọc `usageMetadata` ở chunk cuối cùng để cập nhật token thực tế.
    6. Khi kết thúc stream, ghi nhận câu trả lời đầy đủ của model vào `history`.
  - **Giá trị trả về**: `async generator` (`str`).

### 3.5. [src/llm/local/openai_compatible.py](file:///home/baudui/Downloads/llm/src/llm/local/openai_compatible.py)
* **`LocalLLMConnector.__init__(local_base, model, api_key)`**: Cố gắng khởi tạo OpenAI client `OpenAI` trỏ tới `local_base`.
* **`send_message(message, history)`**: Gửi tin nhắn đồng bộ. Nếu có OpenAI client thì dùng SDK, ngược lại dùng `requests.post` thô (fallback).
* **`stream_chat_async(message, history)`** (inline trong cùng file):
  - **Logic**:
    1. Gửi request `POST` tới `{local_base}/chat/completions` cục bộ kèm `"stream": True` và `"stream_options": {"include_usage": True}`.
    2. Đọc dòng SSE, trích xuất text chunk từ `choices[0]["delta"]["content"]` và yield.
    3. Đọc thông tin `usage` từ chunk cuối để cập nhật token usage thực tế.
    4. Khi kết thúc stream, ghi nhận câu trả lời đầy đủ của model vào `history`.
  - **Giá trị trả về**: `async generator` (`str`).

### 3.6. [src/utils/helpers.py](file:///home/baudui/Downloads/llm/src/utils/helpers.py)
* **`ainput(prompt)`**:
  - **Tham số**: `prompt` (`str`).
  - **Logic**: Helper bất đồng bộ bọc `asyncio.to_thread(input, prompt)` để đọc input từ bàn phím mà không chặn Event Loop. Tự động gọi `.strip()` để loại bỏ khoảng trắng.
  - **Giá trị trả về**: `str` (chuỗi input đã strip).
* **`count_tokens_tiktoken(text, is_local, is_input)`**:
  - **Tham số**: `text` (`str`), `is_local` (`bool`), `is_input` (`bool`).
  - **Logic**: Sử dụng `tiktoken` với encoder `cl100k_base` để đếm token. Áp dụng hiệu chỉnh calibrate theo mô hình (Local Llama 3/Cloud Gemini) và vai trò (Input/Output) để tăng độ chính xác trong khoảng ±5%.
  - **Giá trị trả về**: `int` (số lượng token).
* **`calculate_cost(input_tokens, output_tokens, use_local)`**:
  - **Tham số**: `input_tokens` (`int`), `output_tokens` (`int`), `use_local` (`bool`).
  - **Logic**: Tính chi phí USD dựa trên giá Cloud Gemini ($0.30/1M input, $2.50/1M output). Local LLM mặc định là 0.0.
  - **Giá trị trả về**: `float` (giá USD).
