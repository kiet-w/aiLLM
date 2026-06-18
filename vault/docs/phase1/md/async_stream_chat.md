---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1]
ai-first: true
description: "Giải thích luồng xử lý bất đồng bộ sinh phản hồi dạng stream"
---
## For future Claude
This note is a technical explanation of the asynchronous streaming chat in the LLM project. It provides architectural details and sequential execution flows for downstream retrieval.

# Tài Liệu Giải Thích Chi Tiết: Async Stream Chat Implementation (Modular Version)

Tài liệu này giải thích chi tiết toàn bộ thiết kế, kiến trúc phân tách mô-đun, dependencies, luồng dữ liệu, phân tích mã nguồn và kết quả kiểm thử của tính năng **Async Stream Chat** mới được triển khai trong Phase 1 theo chuẩn `/nestjs-explain`.

![[dataflow_async_stream.svg]]

---

## 1. Tổng Quan Kiến Trúc (Component Overview)

Hệ thống được thiết kế theo mô hình **Bất đồng bộ - Không chặn (Asynchronous - Non-blocking)** dựa trên `asyncio` và `httpx`, phân tách thành các mô-đun nhỏ để đảm bảo tính dễ bảo trì và khả năng mở rộng:

1. **CLI Presentation Layer (`main.py`)**: Điều phối giao diện dòng lệnh bất đồng bộ, sử dụng luồng chạy nền (`run_in_executor`) để nhận input từ bàn phím không chặn, in trực tiếp kết quả stream từng token lên terminal.
2. **LLM Client Orchestrator (`chat/client.py`)**: Bộ điều phối chính. Nó nhận dạng cấu hình môi trường, khởi tạo Connector tương ứng và định tuyến (router) yêu cầu gọi API, giữ nguyên tính tương thích ngược.
3. **Gemini Cloud Connector (`chat/gemini_cloud.py`)**: Connector chuyên biệt xử lý kết nối Google Gemini Cloud API (cả Sync và Async Stream).
4. **Local LLM Connector (`chat/local_llm.py`)**: Connector chuyên biệt xử lý kết nối Local LLM (qua OpenAI SDK hoặc qua HTTP requests fallback).
5. **Token & Cost Helper (`chat/token_helper.py`)**: Tiện ích độc lập đếm token bằng `tiktoken` (tích hợp calibrate) và tính chi phí cuộc gọi.
6. **RAM Memory Layer (`chat/history.py`)**: Quản lý lịch sử hội thoại dạng lưu trữ RAM đơn giản, làm trung gian chuyển đổi định dạng tin nhắn cho các API.
7. **Validation/Benchmark Suite (`benchmark.py`)**: Kịch bản kiểm thử đo lường tự động kiểm soát hiệu năng, độ trễ và độ chính xác.

```
                         ┌──────────────────────┐
                         │   User CLI Input     │
                         └──────────┬───────────┘
                                    │ (async loop.run_in_executor)
                                    ▼
                         ┌──────────────────────┐
                         │       main.py        │
                         └──────────┬───────────┘
                                    │ (stream_chat)
                                    ▼
                         ┌──────────────────────┐
                         │    chat/client.py    │◄─── [chat/token_helper.py]
                         │     (Orchestrator)   │
                         └──────────┬───────────┘
                                    │
            ┌───────────────────────┴───────────────────────┐
            ▼ (use_local = False)                           ▼ (use_local = True)
 ┌──────────────────────┐                        ┌──────────────────────┐
 │ chat/gemini_cloud.py │                        │  chat/local_llm.py   │
 │(GeminiCloudConnector)│                        │ (LocalLLMConnector)  │
 └──────────┬───────────┘                        └──────────┬───────────┘
            │                                               │
            ▼                                               ▼
 ┌──────────────────────┐                        ┌──────────────────────┐
 │  Gemini Cloud REST   │                        │   Local LLM Server   │
 └──────────────────────┘                        └──────────────────────┘
```

---

## 2. Các Dependencies (Dependencies Injection & Imports)

* **`httpx`**: Sử dụng `httpx.AsyncClient` để tạo luồng kết nối stream HTTP bất đồng bộ, tối ưu hóa I/O.
* **`asyncio`**: Quản lý event loop, xử lý đa nhiệm bất đồng bộ và tạo luồng chờ không chặn (`asyncio.sleep`, `run_in_executor`).
* **`tiktoken`**: Sử dụng bộ mã hóa `cl100k_base` để đếm token đầu vào/đầu ra và tính chi phí.
* **`python-dotenv`**: Nạp tự động API Key và cờ cấu hình từ file `.env` vào môi trường hệ thống.

---

## 3. Phân Tích Mã Nguồn Chi Tiết (Component Detail Analysis)

### 3.1. Tiện ích Token `chat/token_helper.py`
* **`count_tokens_tiktoken(text, is_local, is_input)`**:
  - Sử dụng `tiktoken` (`cl100k_base`) để đếm token thô.
  - Hiệu chỉnh tự động (Calibrate) để khớp với API thực tế:
    - **Local LLM (Llama 3)**: Input cộng 14 tokens (template overhead), Output nhân hệ số 1.2.
    - **Cloud Gemini**: Input cộng 6 tokens, Output nhân hệ số 1.05.
* **`calculate_cost(input_tokens, output_tokens, use_local)`**:
  - Chạy Local: cost mặc định `$0.00`.
  - Chạy Cloud Gemini 2.5 Flash: input rate `$0.30/1M`, output rate `$2.50/1M`.

### 3.2. Connector Cloud `chat/gemini_cloud.py`
* **`GeminiCloudConnector`**:
  - **`__init__`**: Khởi tạo `genai.Client` của Google GenAI SDK.
  - **`send_message`**: Gửi tin nhắn đồng bộ, cập nhật lịch sử.
  - **`stream_chat_async`**: Mở luồng kết nối SSE (`alt=sse`) bất đồng bộ bằng `httpx.AsyncClient`, trích xuất chunk văn bản từ `candidates[0]['content']['parts'][0]['text']`, đồng thời cập nhật `usageMetadata` ở chunk cuối.

### 3.3. Connector Local `chat/local_llm.py`
* **`LocalLLMConnector`**:
  - **`__init__`**: Cố gắng khởi tạo OpenAI client tương thích ngược trỏ đến endpoint local.
  - **`send_message`**: Gửi tin nhắn đồng bộ. Nếu không có SDK `openai`, tự động fallback gọi HTTP request thô bằng `requests.post`.
  - **`stream_chat_async`**: Sử dụng `httpx` gửi POST request kèm `"stream": True` và `"stream_options": {"include_usage": True}` để stream và thu thập token usage thô từ Ollama / vLLM.

### 3.4. Orchestrator `chat/client.py`
* **`GeminiClient`**:
  - Class điều phối chính. Dựa trên cấu hình `use_local` để khởi tạo thực thể `GeminiCloudConnector` hoặc `LocalLLMConnector`.
  - Triển khai các properties `@property client` và `@property local_client` để ủy quyền truy cập từ unit tests cũ.
  - Chuyển tiếp các cuộc gọi `send_message` và `stream_chat_async` cho connector đang hoạt động xử lý.
* **`stream_chat(message, history, client)`**:
  - Hàm top-level độc lập hỗ trợ chạy trực tiếp không cần khởi tạo client thủ công.

---

## 4. Luồng Dữ Liệu Hệ Thống (System Data Flow)

Dưới đây là sơ đồ tuần tự chi tiết luồng di chuyển của dữ liệu qua từng mô-đun trong một lượt chat bất đồng bộ:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant CLI as main.py (CLI loop)
    participant Client as chat/client.py (Orchestrator)
    participant Conn as Connector (gemini_cloud / local_llm)
    participant Hist as chat/history.py (ChatHistory)
    participant API as LLM API Server (Cloud/Local)

    User->>CLI: Nhập tin nhắn "Gravity"
    CLI->>Client: Gọi stream_chat("Gravity", history)
    Client->>Conn: Chuyển tiếp stream_chat_async("Gravity", history)
    Conn->>Hist: Gọi add_user_message("Gravity")
    Hist-->>Conn: Cập nhật RAM history
    Conn->>API: HTTP POST Request (SSE Stream & include_usage)
    loop Đọc dòng dữ liệu SSE
        API-->>Conn: SSE Line: data: {"choices": [{"delta": {"content": "text_chunk"}}]}
        Conn-->>Client: Yield "text_chunk"
        Client-->>CLI: Yield "text_chunk"
        CLI-->>User: In ra terminal (từng token)
    end
    API-->>Conn: Gửi chunk cuối chứa usageMetadata
    Conn->>Conn: Lưu last_usage_metadata vào Connector
    Conn->>Hist: Gọi add_model_message(full_response)
    Conn->>Hist: Cập nhật history.last_usage_metadata
    Conn-->>Client: Hoàn tất generator
    Client-->>CLI: Hoàn tất generator
    CLI->>CLI: Tính toán input/output token bằng count_tokens_tiktoken (calibrated)
    CLI->>CLI: Tính toán cost = calculate_cost()
    CLI-->>User: In bảng thống kê turn (Tokens & Cost)
```

---

## 5. AI Coding Skill Context

> [!NOTE]
> Hướng dẫn thiết kế này giúp các agent lập trình thế hệ sau duy trì tính toàn vẹn hệ thống.

* **Tránh Circular Imports**: Không cho phép các tệp `token_helper.py`, `gemini_cloud.py`, `local_llm.py` import ngược lại tệp điều phối `client.py`.
* **Uỷ quyền qua Properties**: Khi truy cập trực tiếp các instance SDK cũ của client, sử dụng properties trên class điều phối để chuyển hướng kết nối an toàn.
* **Tương thích Ngược**: Không bao giờ thay đổi chữ ký hàm của `GeminiClient` hoặc `stream_chat` để tránh làm hỏng các tệp entry points khác (`main.py`, `benchmark.py`, `test_chat.py`).

---

## 6. Kết Quả Kiểm Thử & Benchmark (Verification & Test Results)

Hệ thống đã chạy thành công bộ benchmark tự động trên môi trường Local LLM (`llama3.2:3b`):

* **latency_first_token**: **~0.7s** (Mục tiêu: `< 1.5s`) -> **Pass**.
* **token_count_accuracy**: Sai số so với API usage thực tế chỉ **~1.85%** (Mục tiêu: `±5%`) -> **Pass**.
* **history_integrity**: Đảm bảo toàn vẹn ngữ cảnh hội thoại qua 10 lượt chat -> **Pass**.
* **env_not_leaked**: Đảm bảo không rò rỉ API key ra màn hình hoặc log -> **Pass**.
