---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1]
ai-first: true
description: "Giải thích chi tiết lớp GeminiClient và Strategy Pattern"
---
## For future Claude
This note is a technical explanation of the GeminiClient and strategy pattern in the LLM project. It provides architectural details and sequential execution flows for downstream retrieval.

# Tài Liệu Giải Thích Chi Tiết: `src/models/llm_client/` (LLM Orchestrator)

Tài liệu này phân tích chi tiết cấu trúc, dependencies, luồng hoạt động và mổ xẻ chi tiết các phương thức của lớp `GeminiClient` trong package [src/models/llm_client/](file:///home/baudui/Downloads/llm/src/models/llm_client/).

---

## 1. Tổng Quan Kiến Trúc & Vai Trò (Strategy Pattern)

Lớp `GeminiClient` đóng vai trò là một **Orchestrator (Trình điều phối kết nối LLM)** sử dụng **Strategy Pattern (Mẫu chiến lược)**. Nhiệm vụ của nó là ẩn đi sự phức tạp của việc giao tiếp mạng, tự động nạp cấu hình và định tuyến các cuộc gọi sinh văn bản đến connector tương ứng:
- **`GeminiCloudConnector`**: Giao tiếp trực tiếp với Cloud Gemini API của Google.
- **`LocalLLMConnector`**: Giao tiếp với Local LLM Server (tương thích OpenAI, ví dụ: Ollama/vLLM).

Điều này giúp mã nguồn CLI chính hoặc kịch bản benchmark chỉ cần giao tiếp với duy nhất một giao diện thống nhất `GeminiClient` mà không cần quan tâm đến giao thức mạng bên dưới.

---

## 2. Cấu trúc Module của `src/models/llm_client/`

Package được phân tách thành các file mô-đun nhỏ để dễ bảo trì và tránh file quá dài:
- **`__init__.py`**: Định nghĩa lớp `GeminiClient`, khởi tạo cấu hình và chọn lựa connector (strategy).
- **`send_message.py`**: Chứa logic đồng bộ gửi tin nhắn `send_message()`.
- **`stream_chat_async.py`**: Chứa generator bất đồng bộ `stream_chat_async()`.
- **`stream_chat.py`**: Định nghĩa hàm top-level `stream_chat()` độc lập.
- **`client_prop.py` / `local_client_prop.py` / `last_usage_metadata_prop.py`**: Đóng gói các thuộc tính phục vụ khả năng tương thích ngược của client.

---

## 3. Phân Tích Mã Nguồn Chi Tiết (Component Detail Analysis)

### 3.1. Constructor `__init__` (trong `__init__.py`)
```python
def __init__(self, api_key: str | None = None, model: str | None = None, use_local: bool | None = None, local_base: str | None = None) -> None:
```
- **Xác định chế độ chạy (`self.use_local`)**: Lấy từ tham số truyền vào hoặc đọc biến môi trường `USE_LOCAL_LLM` (mặc định là `true`).
- **Khởi tạo Chiến lược (Strategy Injection)**:
  - **Nếu chạy Local LLM (`self.use_local = True`)**: Khởi tạo `LocalLLMConnector` với `local_base` (mặc định `http://localhost:11434/v1`) và model local tương ứng (mặc định `llama3.2:3b`).
  - **Nếu chạy Cloud Gemini (`self.use_local = False`)**: Khởi tạo `GeminiCloudConnector` với API Key và model Gemini tương ứng (mặc định `gemini-2.5-flash`).

### 3.2. Phương thức `send_message` (trong `send_message.py`)
```python
def send_message(self: "GeminiClient", message: str, history: "ChatHistory | None" = None) -> str:
```
- **Ghi nhận tin nhắn người dùng**: Nếu có `history`, gọi `history.add_user_message(message)` để đẩy tin nhắn vào lịch sử.
- **Ủy quyền (Delegation)**: Trả về kết quả từ phương thức `send_message()` của connector đang hoạt động (`self.connector.send_message()`).

### 3.3. Phương thức `stream_chat_async` (trong `stream_chat_async.py`)
```python
async def stream_chat_async(self: "GeminiClient", message: str, history: "ChatHistory | None" = None):
```
- **Ghi nhận tin nhắn người dùng**: Gọi `history.add_user_message(message)` nếu có `history`.
- **Định tuyến (Routing)**:
  - **Nếu chạy Local**: Bắt đầu stream không đồng bộ thông qua `self.connector.stream_chat_async(...)`.
  - **Nếu chạy Cloud**: 
    - Nếu không có API Key hợp lệ, chuyển sang **Mock Mode** sinh câu trả lời giả lập từng chữ kèm `asyncio.sleep(0.05)` để debug không cần mạng và tự động ghi nhận model message giả lập vào history.
    - Nếu có API Key, stream bất đồng bộ qua `self.connector.stream_chat_async(...)`.

### 3.4. Hàm độc lập `stream_chat` (trong `stream_chat.py`)
```python
async def stream_chat(message: str, history: "ChatHistory | None" = None, client: "GeminiClient | None" = None):
```
- **Mục đích**: Hàm độc lập giúp người dùng bên ngoài stream trực tiếp không cần khởi tạo client thủ công.
- **Khởi tạo tự động**: Nếu `client is None`, tự động import cấu hình từ `src/utils/config.py` và khởi tạo một `GeminiClient` mặc định, sau đó yield từng chunk từ `client.stream_chat_async()`.

---

## 4. Quản lý Properties & Tương thích ngược

Để đảm bảo các bộ kiểm thử unit test cũ không bị hỏng khi thay đổi cấu trúc bên trong của `GeminiClient`, các thuộc tính cũ được định nghĩa lại dưới dạng `@property`:
- **`self.client`**: Gọi `client_prop(self)` trả về Google GenAI SDK client thực tế nếu chạy Cloud.
- **`self.local_client`**: Gọi `local_client_prop(self)` trả về OpenAI SDK client thực tế nếu chạy Local.
- **`self.last_usage_metadata`**: Trả về `last_usage_metadata` thực tế từ connector đang chạy thông qua getter/setter định nghĩa trong `last_usage_metadata_prop.py`.

---

## 5. Kết Luận
Thiết kế Strategy Pattern kết hợp tách nhỏ module giúp lớp `GeminiClient` hoạt động như một Composition Root sạch sẽ, dễ mở rộng, tối ưu hoá hiệu năng nạp cấu hình và đảm bảo khả năng tương thích ngược hoàn hảo trong Phase 1.
