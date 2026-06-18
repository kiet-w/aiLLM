---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1]
ai-first: true
description: "Giải thích chi tiết lớp LLM model và các connector kết nối API"
---
## For future Claude
This note is a technical explanation of the LLM model connectors in the LLM project. It provides architectural details and sequential execution flows for downstream retrieval.

# LLM — AI Coding Skill Context

> File này dùng làm context cho AI coding agent khi làm việc với LLM.

---

## 1. Kiến trúc tổng thể — Tại sao tổ chức như vậy?

```
CLI User Input
     │ (async ainput() → asyncio.to_thread)
     ▼
  main.py          ← Nhận đầu vào CLI, quản lý vòng lặp bất đồng bộ và in kết quả
     │ (stream_chat)
     ▼
src/llm/client.py    ← Orchestrator chính (LLMClient / GeminiClient alias), định tuyến cuộc gọi
     │
     ├─► src/llm/base.py         ← Abstract Base Class (BaseLLMClient)
     ├─► src/llm/factory.py      ← Factory Pattern khởi tạo Client
     ├─► src/llm/cloud/gemini.py ← Connector độc lập gọi Cloud Gemini API (Sync/Stream)
     ├─► src/llm/local/openai_compatible.py ← Connector độc lập gọi Local LLM Server (Sync/Stream)
     └─► src/utils/helpers.py    ← Tiện ích đếm token, tính chi phí và ainput() phi chặn
```

**Tại sao tách các layer?**
* **Tách biệt kết nối mô hình**: Bằng việc tách các connector `cloud/gemini.py` và `local/openai_compatible.py` ra khỏi lớp điều phối chính `client.py`, chúng ta giảm thiểu sự phức tạp và loại bỏ nguy cơ lỗi import chéo. Nếu cấu trúc API của Google Gemini thay đổi, chúng ta chỉ cần cập nhật `cloud/gemini.py`, các file khác hoàn toàn không bị ảnh hưởng.
* **Tái sử dụng tiện ích đếm token**: Bộ tiện ích `src/utils/helpers.py` được tách biệt hoàn toàn để cả `main.py` (CLI stats), `benchmark.py` (bộ đo lường), hay `client.py` đều có thể import độc lập mà không cần phải khởi tạo toàn bộ kết nối mạng của `LLMClient`.
* **Bộ nhớ độc lập**: Lớp `ChatHistory` ([src/core/memory.py](file:///home/baudui/Downloads/llm/src/core/memory.py)) được giữ trên RAM làm kho lưu trữ hội thoại trung gian, hỗ trợ đọc/ghi file JSON, và tự động chuyển đổi định dạng tin nhắn riêng cho từng API. Phương thức `get_gemini_messages()` bọc nội dung thành `{"text": msg["content"]}` theo chuẩn Gemini API.

---

## 2. Các Dependencies

| Dependency | Vai trò |
|------------|---------|
| `httpx` | Thư viện HTTP bất đồng bộ dùng để kết nối và nhận Server-Sent Events (SSE) stream từ các API. |
| `tiktoken` | Dùng để đếm số lượng token thô trên bộ mã hóa `cl100k_base`. |
| `google-genai` | SDK chính thức của Google để kết nối và gọi Gemini API (dùng cho các luồng đồng bộ). |
| `python-dotenv` | Dùng để nạp tự động các cấu hình từ file `.env` vào bộ nhớ môi trường `os.environ`. |
| `openai` | SDK tương thích ngược để gọi các API Local LLM. |
| `requests` | Gọi HTTP request đồng bộ thô khi máy chưa cài đặt SDK `openai`. |

---

## 3. Entry Points — Đi đâu về đâu

### CLI /main.py (Vòng lặp CLI chat Loop)
```
Client gửi: Câu hỏi từ console qua ainput() (bọc asyncio.to_thread)
    │
    ▼ main.py → src/cli/main_loop.py (main_async)
    │   → Nhận câu hỏi, kiểm tra điều kiện thoát, in banner.
    │
    ▼ src/llm/client.py - stream_chat()
    │   1. Đưa câu hỏi vào RAM history qua ChatHistory.add_user_message().
    │   2. Ủy quyền cho Connector tương ứng thực hiện cuộc gọi.
    │   3. Nhận luồng phản hồi token qua SSE Stream bất đồng bộ (httpx.AsyncClient.stream).
    │   4. Yield từng token về main_loop.py hiển thị lên màn hình thời gian thực.
    │   5. Ở chunk cuối, lưu token usage thực tế, lưu file chat_history.json và cập nhật ChatHistory.add_model_message().
    │
    ▼ Trả về: In kết quả thống kê turn chat (Token count calibrated & Cost USD)
```

Lỗi có thể xảy ra:
- **HTTP 400 (INVALID_ARGUMENT)** -> Xảy ra khi API Key Gemini không hợp lệ hoặc model không đúng định dạng.
- **ConnectError** -> Xảy ra khi server Local LLM chưa được bật hoặc `LOCAL_API_BASE` bị cấu hình sai cổng.
- **KeyboardInterrupt** -> Người dùng nhấn Ctrl+C để thoát chương trình khẩn cấp.

---

## 4. Đánh giá — Đã tốt chưa?

### ✅ Đã làm tốt

| Điểm tốt | Lý do |
|----------|-------|
| Tách Connector chuyên biệt | Phân rã thành cloud/gemini.py và local/openai_compatible.py riêng biệt, mỗi file chứa toàn bộ methods inline giúp mã nguồn cực kỳ gọn gàng, giảm chéo liên kết và tăng tính dễ bảo trì. |
| Stream không chặn (Non-blocking Stream) | Tích hợp httpx + asyncio giúp CLI Loop có thể nhận và hiển thị các token phản hồi theo thời gian thực mà không gây đóng băng giao diện. |
| Đếm token Calibrate chính xác | Thuật toán hiệu chỉnh Calibrate giúp bộ đếm tiktoken đạt độ chính xác ~1.85% (lệch dưới 5%) so với usage thực tế của Llama 3 và Gemini. |
| Khả năng chịu lỗi cao | Giữ nguyên mock mode khi thiếu API Key và fallback HTTP requests thô khi thiếu thư viện `openai`. |

### ❌ Chưa tốt / Cần cải thiện

**1. Giới hạn ngữ cảnh hội thoại (Sliding Window)**
```python
# HIỆN TẠI — vấn đề:
# Lịch sử hội thoại trong ChatHistory vẫn lưu trữ vô hạn.
# Qua thời gian, dung lượng payload gửi lên API sẽ tăng dần và có thể vượt quá Context Window giới hạn của model.
history.add_user_message(message)

# NÊN SỬA — lý do:
# Cài đặt thuật toán Sliding Window (chỉ giữ N lượt chat gần nhất) hoặc tự động cắt bớt tin nhắn cũ dựa trên đếm token.
```

**2. Quản lý kết nối Client kéo dài (Persistent Client Session)**
```python
# HIỆN TẠI:
# Mỗi lượt stream_chat_async, connector lại khởi tạo một instance httpx.AsyncClient() mới và giải phóng ngay.
# Việc này gây tốn tài nguyên và tăng độ trễ do phải bắt tay TCP/TLS liên tục.
async with httpx.AsyncClient() as client:

# NÊN SỬA:
# Quản lý vòng đời httpx.AsyncClient ở cấp lớp client.py (khởi tạo một lần ở __init__ và tái sử dụng session).
```

---

## 5. API Design Review

### Endpoint Naming
```
POST /v1/chat/completions                             [✅] [Định dạng tương thích OpenAI, hỗ trợ stream_options]
POST /models/{model}:streamGenerateContent?alt=sse    [✅] [Định dạng chuẩn REST của Google Gemini API]
```

### Response Shape
```typescript
// Định dạng token usage metadata của turn lưu trong history/client:
{
  prompt_tokens: number,     // Số lượng token đầu vào (đã calibrated)
  completion_tokens: number, // Số lượng token sinh ra (đã calibrated)
  total_tokens: number,      // Tổng số lượng token tiêu thụ
}
```

### HTTP Status Codes
```
POST /chat/completions → 200 OK  [✅]
POST /streamGenerateContent → 200 OK  [✅]
```

---

## 6. Cách Debug khi gặp lỗi

### Lỗi Local LLM không phản hồi hoặc ConnectError

```
Checklist:
1. Đảm bảo Ollama/Server Local LLM đã chạy (gõ curl thử).
2. Kiểm tra xem model trong .env đã được pull về máy chưa (ví dụ: llama3.2:3b).
3. Xác minh cổng kết nối LOCAL_API_BASE trong .env trùng khớp với server.

Command debug:
→ curl http://localhost:11434/v1/models
```

### Lỗi Latency token đầu tiên quá cao (> 5.0s)

```
Checklist:
1. Đây thường là do cơ chế cold start khi mô hình Local LLM chưa được nạp vào RAM.
2. Kiểm tra log của Ollama xem có tiến trình tải model đang diễn ra không.

Log sẽ hiện:
→ "[Ollama] Loading model llama3.2:3b into memory"
```

---

## 7. Các Pattern quan trọng trong module này

### Pattern 1: Orchestration / Router Pattern
```typescript
// Tại sao dùng pattern này?
// → Giúp che giấu sự phức tạp của việc cấu hình nhiều Connector.
// → main.py hoặc benchmark.py chỉ cần tương tác duy nhất với LLMClient.

// Code ví dụ (src/llm/client.py):
if self.use_local:
    self.connector = LocalLLMConnector(...)
else:
    self.connector = GeminiCloudConnector(...)
```

### Pattern 2: Client property delegation
```typescript
// Tại sao dùng pattern này?
// → Cho phép thay đổi cấu trúc bên trong nhưng không làm hỏng các bài unit tests cũ truy cập trực tiếp client.

// Code ví dụ (src/llm/client.py):
@property
def client(self):
    return self.connector.client if not self.use_local else None
```

---

## 8. Biến môi trường cần thiết

```env
GEMINI_API_KEY=        # Khóa API để gọi dịch vụ Cloud Gemini của Google.
GEMINI_MODEL=          # Tên model Gemini muốn dùng (mặc định: gemini-2.5-flash).
USE_LOCAL_LLM=         # Cờ bật tắt chế độ chạy Local LLM (true/false).
LOCAL_API_BASE=        # Endpoint của Local LLM (mặc định: http://localhost:11434/v1).
LOCAL_MODEL=           # Tên model Local đang cài trên máy (ví dụ: llama3.2:3b).
```

---

## 9. Khi AI agent làm việc với module này

**Trước khi thêm feature mới:**
- Mọi logic giao tiếp trực tiếp mạng phải được đặt trong Connector tương ứng (`src/llm/cloud/gemini.py` hoặc `src/llm/local/openai_compatible.py`), tuyệt đối không viết thêm logic mạng trong `src/llm/client.py`.
- Các helper tính toán độc lập phải được thêm vào `src/utils/helpers.py` để tránh làm phình các file connector.

**Khi sửa các tệp tin:**
- Luôn giữ nguyên các property `@property client` và `@property local_client` trong `src/llm/client.py` để tránh làm hỏng các file test tự động.
- Không được thay đổi interface đồng bộ `send_message` khi nâng cấp stream.
