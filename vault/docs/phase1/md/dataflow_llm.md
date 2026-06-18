---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1]
ai-first: true
description: "Chi tiết luồng dữ liệu hệ thống kèm theo các liên kết sơ đồ trực quan"
---
## For future Claude
This note is a technical explanation of the system dataflow diagrams in the LLM project. It provides architectural details and sequential execution flows for downstream retrieval.

# LLM Project System Data Flow

Tài liệu này chi tiết hóa luồng đi của dữ liệu qua từng chốt chặn trong hệ thống cho từng phương thức và chức năng cụ thể trong mô hình bất đồng bộ modular sau khi dự án đã được chia nhỏ tệp nguồn thành các thư mục package.

## Sơ đồ Tổng quan Toàn bộ Hệ thống (System Complete Overview Map)

![[../diagram/system_complete_overview.svg]]

👉 **[[../diagram/system_complete_overview.svg|Click vào đây để mở ảnh gốc và Zoom phóng to thoải mái]]**

---

## 1. Luồng khởi chạy ứng dụng (Application Bootstrapping & Input Loop)

![[../diagram/app_bootstrapping.svg]]
```
[User/Terminal] -> Khởi chạy `python main.py`
    │
    ▼ main() trong main.py
[main.py](file:///home/baudui/Downloads/llm/main.py) -> Gọi `asyncio.run(main_async())`
    │
    ▼ main_async() trong executor package
[src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> Gọi `cli_helper.print_banner()` để vẽ giao diện chào mừng
    │
    ▼ main_async()
[src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> Gọi `initialize_client()`
    │
    ▼ initialize_client()
[src/agent/executor/initialize_client.py](file:///home/baudui/Downloads/llm/src/agent/executor/initialize_client.py) -> Kiểm tra `USE_LOCAL_LLM` từ config để khởi tạo GeminiClient
    │
    ▼ main_async()
[src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> Khởi tạo `ChatHistory` và nạp lịch sử cũ từ `chat_history.json`
    │
    ▼ Vòng lặp CLI (while True)
[src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> Lấy user input không chặn qua `asyncio.to_thread(input, ...)`
    │
    ├─► [Nhập "exit" hoặc "quit"] -> In lời tạm biệt và thoát
    └─► [Nhập Tin nhắn khác] -> Chuyển đến Luồng gửi tin nhắn dạng Stream (stream_chat)
```

---

## 2. Chi tiết luồng dữ liệu cho stream_chat (Async Streaming)

### 2.1. Nhánh Cloud Gemini (`use_local = False`)

![[../diagram/dataflow_gemini_cloud.svg]]

```
User nhập: "Gravity"
    │
    ▼ main_async() (Vòng lặp CLI)
[src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> Gọi `stream_chat("Gravity", history, client)`
    │
    ▼ stream_chat() trong llm_client package
[src/models/llm_client/stream_chat.py](file:///home/baudui/Downloads/llm/src/models/llm_client/stream_chat.py) -> Gọi `client.stream_chat_async("Gravity", history)`
    │
    ▼ stream_chat_async() trong llm_client package
[src/models/llm_client/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/llm_client/stream_chat_async.py) -> Gọi `history.add_user_message("Gravity")`
    │
    ▼ add_user_message() trong memory package
[src/agent/memory/__init__.py](file:///home/baudui/Downloads/llm/src/agent/memory/__init__.py) -> Ghi nhận tin nhắn của user vào RAM history
    │
    ▼ stream_chat_async() trong llm_client package
[src/models/llm_client/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/llm_client/stream_chat_async.py) -> Gọi `connector.stream_chat_async("Gravity", history)`
    │
    ▼ stream_chat_async() trong gemini_cloud package
[src/models/gemini_cloud/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/gemini_cloud/stream_chat_async.py) -> Định dạng history sang cấu trúc content của Gemini API
    │
    ▼
[src/models/gemini_cloud/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/gemini_cloud/stream_chat_async.py) -> Thiết lập kết nối HTTP POST và gọi `httpx.AsyncClient().stream(...)`
    │
    ▼ (Kết nối HTTPS) -> Google Gemini API Server
    │
    ▼ (Mở luồng SSE stream) -> Trả về chunks dữ liệu liên tục dạng JSON
    │
    ▼ stream_chat_async() trong gemini_cloud package (Vòng lặp dòng dữ liệu)
[src/models/gemini_cloud/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/gemini_cloud/stream_chat_async.py) -> Trích xuất text chunk từ JSON payload của Google SSE
    │
    ▼
[src/models/gemini_cloud/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/gemini_cloud/stream_chat_async.py) -> Yield text chunk về cho `llm_client` -> Yield về cho `main_async.py`
    │
    ▼ main_async.py
[src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> In trực tiếp token ra console bằng `print(chunk, end="", flush=True)`
    │
    ▼ stream_chat_async() trong gemini_cloud package (Đọc chunk cuối chứa usageMetadata)
[src/models/gemini_cloud/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/gemini_cloud/stream_chat_async.py) -> Lưu `last_usage_metadata` vào Connector và cập nhật `history.last_usage_metadata`
    │
    ▼ stream_chat_async() trong gemini_cloud package
[src/models/gemini_cloud/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/gemini_cloud/stream_chat_async.py) -> Gọi `history.add_model_message(full_response)`
    │
    ▼ add_model_message() trong memory package
[src/agent/memory/__init__.py](file:///home/baudui/Downloads/llm/src/agent/memory/__init__.py) -> Cập nhật tin nhắn của model vào RAM history
    │
    ▼ main_async() (Kết thúc Generator)
[src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> Gọi `cli_helper.print_turn_stats(...)` và ghi đĩa qua `history.save_to_file("chat_history.json")`
    │
    ▼ print_turn_stats() trong cli_helper package
[src/utils/cli_helper/print_turn_stats.py](file:///home/baudui/Downloads/llm/src/utils/cli_helper/print_turn_stats.py) -> Gọi `count_tokens_tiktoken()` và `calculate_cost()` để hiển thị thông số
```

### 2.2. Nhánh Local LLM (`use_local = True`)

![[../diagram/dataflow_local_llm.svg]]

```
User nhập: "Gravity"
    │
    ▼ main_async() (Vòng lặp CLI)
[src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> Gọi `stream_chat("Gravity", history, client)`
    │
    ▼ stream_chat() trong llm_client package
[src/models/llm_client/stream_chat.py](file:///home/baudui/Downloads/llm/src/models/llm_client/stream_chat.py) -> Gọi `client.stream_chat_async("Gravity", history)`
    │
    ▼ stream_chat_async() trong llm_client package
[src/models/llm_client/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/llm_client/stream_chat_async.py) -> Gọi `history.add_user_message("Gravity")`
    │
    ▼ add_user_message() trong memory package
[src/agent/memory/__init__.py](file:///home/baudui/Downloads/llm/src/agent/memory/__init__.py) -> Ghi nhận tin nhắn vào RAM history
    │
    ▼ stream_chat_async() trong llm_client package
[src/models/llm_client/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/llm_client/stream_chat_async.py) -> Gọi `connector.stream_chat_async("Gravity", history)`
    │
    ▼ stream_chat_async() trong local_llm package
[src/models/local_llm/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/local_llm/stream_chat_async.py) -> Gửi yêu cầu POST tới local server `{local_base}/chat/completions` (ví dụ: http://localhost:11434/v1)
    │              - Payload: {"model": model, "messages": messages, "stream": True}
    │
    ▼ (Kết nối localhost) -> Ollama / vLLM Server
    │
    ▼ (Nhận SSE stream) -> Trả về các chunks dữ liệu JSON liên tiếp
    │
    ▼ stream_chat_async() trong local_llm package (Vòng lặp dòng dữ liệu)
[src/models/local_llm/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/local_llm/stream_chat_async.py) -> Trích xuất text chunk từ `choices[0]["delta"]["content"]`
    │
    ▼
[src/models/local_llm/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/local_llm/stream_chat_async.py) -> Yield text chunk về cho `llm_client` -> Yield về cho `main_async.py`
    │
    ▼ main_async.py
[src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> In trực tiếp ra console theo thời gian thực
    │
    ▼ stream_chat_async() trong local_llm package (Nhận chunk cuối chứa usage metadata)
[src/models/local_llm/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/local_llm/stream_chat_async.py) -> Lưu `last_usage_metadata` và cập nhật `history.last_usage_metadata`
    │
    ▼ stream_chat_async() trong local_llm package
[src/models/local_llm/stream_chat_async.py](file:///home/baudui/Downloads/llm/src/models/local_llm/stream_chat_async.py) -> Gọi `history.add_model_message(full_response)`
    │
    ▼ add_model_message() trong memory package
[src/agent/memory/__init__.py](file:///home/baudui/Downloads/llm/src/agent/memory/__init__.py) -> Lưu tin nhắn phản hồi của model vào RAM history
    │
    ▼ main_async() (Kết thúc Generator)
[src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> Gọi `cli_helper.print_turn_stats(...)` và ghi đĩa qua `history.save_to_file("chat_history.json")`
    │
    ▼ print_turn_stats() trong cli_helper package
[src/utils/cli_helper/print_turn_stats.py](file:///home/baudui/Downloads/llm/src/utils/cli_helper/print_turn_stats.py) -> Tính toán và in bảng turn stats ra CLI (chi phí ước tính $0.00 cho Local LLM)
```

---

## 3. Chi tiết luồng dữ liệu cho phương thức đếm token (count_tokens_tiktoken)

![[../diagram/helpers_dataflow.svg]]
```
Hàm gọi: `count_tokens_tiktoken(text, is_local, is_input)`
    │
    ▼ helpers package
[src/utils/helpers/count_tokens_tiktoken.py](file:///home/baudui/Downloads/llm/src/utils/helpers/count_tokens_tiktoken.py) -> Thử nạp bộ mã hóa `cl100k_base` từ thư viện `tiktoken`
    │
    ├─► [Thành công] -> Thực hiện `encoding.encode(text)` thu được `raw_count`
    │       │
    │       ├─► [is_local = True] (Local Llama 3)
    │       │       │
    │       │       ├─► [is_input = True] -> Trả về `raw_count + 14` (overhead chat template)
    │       │       └─► [is_input = False] -> Trả về `int(raw_count * 1.2)` (Vocabulary scale factor)
    │       │
    │       └─► [is_local = False] (Cloud Gemini)
    │               │
    │               ├─► [is_input = True] -> Trả về `raw_count + 6` (overhead Gemini template)
    │               └─► [is_input = False] -> Trả về `int(raw_count * 1.05)` (Vocabulary scale factor)
    │
    └─► [Thất bại / Exception] -> Fallback: Trả về `len(text.split())` (Ước lượng thô theo số từ)
```

---

## 4. Chi tiết luồng dữ liệu cho phương thức tính cost (calculate_cost)

*(Xem thêm sơ đồ logic chi tiết tại mục 3 ở trên)*
```
Hàm gọi: `calculate_cost(input_tokens, output_tokens, use_local)`
    │
    ▼ helpers package
[src/utils/helpers/calculate_cost.py](file:///home/baudui/Downloads/llm/src/utils/helpers/calculate_cost.py) -> Kiểm tra `use_local`
    │
    ├─► [use_local = True] -> Trả về `0.0` (Chạy cục bộ không mất phí)
    └─► [use_local = False] (Cloud Gemini API)
            │
            ▼ Tính toán theo đơn giá của Gemini 2.5 Flash:
            - Đơn giá Input: $0.30 / 1,000,000 tokens
            - Đơn giá Output: $2.50 / 1,000,000 tokens
            - Thực hiện: `(input_tokens * 0.30 / 1M) + (output_tokens * 2.50 / 1M)`
            │
            ▼
            Trả về giá trị chi phí ước lượng dạng `float` (USD)
```
