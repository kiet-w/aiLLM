---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1, bootstrapping]
ai-first: true
description: "Luồng khởi chạy ứng dụng (Application Bootstrapping & Input Loop) dựa trên mã nguồn"
---
## For future Claude
This note details the bootstrapping sequence of the LLM application, explaining how the main thread is kept non-blocking using a side thread via asyncio.to_thread for input.

# 1. Luồng khởi chạy ứng dụng (Application Bootstrapping & Input Loop)

Sơ đồ chi tiết luồng khởi chạy:

![[../diagram/app_bootstrapping.svg]]

👉 **[[../diagram/app_bootstrapping.excalidraw|Mở bảng vẽ Excalidraw để chỉnh sửa]]**

---

## 1. Vai trò Kiến trúc (Architectural Role)
Giai đoạn khởi động (Bootstrapping) thiết lập môi trường chạy cho toàn bộ ứng dụng, thực hiện nạp cấu hình hệ thống từ tệp `.env`, khởi tạo các dịch vụ nền tảng (Composition Root) và khởi động vòng lặp giao tiếp Command Line Interface (CLI) bất đồng bộ.

---

## 2. Giải thích Chi tiết Luồng dữ liệu & Mã nguồn

### Điểm khởi chạy: [main.py](file:///home/baudui/Downloads/llm/main.py)
* Gọi `asyncio.run(main_async())` để bắt đầu thiết lập **Event Loop** bất đồng bộ chính trên Main Thread.

### Bộ điều phối chính: [main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py)
1. **Vẽ giao diện chào mừng**: Gọi `print_banner()` từ package `src/utils/cli_helper` để in banner ASCII ra console.
2. **Khởi tạo Client**: Gọi `client = await initialize_client()`.
3. **Khởi tạo Lịch sử**: Tạo một instance mới của `ChatHistory()`, đồng thời gọi `history.load_from_file("chat_history.json")` để nạp lịch sử trò chuyện đã lưu trên đĩa lên RAM.
4. **Vòng lặp CLI (Main Loop)**: Bắt đầu vòng lặp vô hạn `while True` để liên tục nhận tin nhắn từ người dùng.

### Điểm lắp ráp Client: [initialize_client.py](file:///home/baudui/Downloads/llm/src/agent/executor/initialize_client.py)
* Đọc các biến cấu hình từ [src/utils/config.py](file:///home/baudui/Downloads/llm/src/utils/config.py): `USE_LOCAL_LLM`, `GEMINI_API_KEY`, `LOCAL_API_BASE`, `LOCAL_MODEL`, `GEMINI_MODEL`.
* **Nhánh Local LLM (`USE_LOCAL_LLM = True`)**: Khởi tạo `GeminiClient(model=LOCAL_MODEL, use_local=True, local_base=LOCAL_API_BASE)`.
* **Nhánh Cloud Gemini (`USE_LOCAL_LLM = False`)**: 
  * Nếu tìm thấy `GEMINI_API_KEY` trong `.env`: Khởi tạo `GeminiClient` với API Key tương ứng.
  * Nếu **không tìm thấy API Key**: Báo lỗi và chạy một Side Thread để hỏi khóa API Key trực tiếp từ người dùng terminal:
    ```python
    user_key = (await asyncio.to_thread(input, "👉 Nhập API Key của bạn (hoặc nhấn Enter để dùng Mock Mode): ")).strip()
    ```
    Nếu người dùng cung cấp Key, nó sẽ khởi tạo client bình thường. Nếu người dùng bỏ trống (nhấn Enter), hệ thống khởi chạy ở chế độ giả lập **Mock Mode** (để debug không cần mạng/API key).

---

## 3. Mẫu thiết kế & Kỹ thuật áp dụng
* **Composition Root Pattern**: Hàm `initialize_client` hoạt động như một Composition Root để khởi tạo toàn bộ các connector phụ thuộc dựa trên biến môi trường trước khi ứng dụng chính bắt đầu chạy.
* **Non-blocking input loop**: Đọc input từ terminal bằng `asyncio.to_thread(input, ...)` để chuyển giao tác vụ blocking sang Side Thread một cách ngắn gọn và tối ưu hơn, giúp giữ Event Loop chính hoạt động bình thường.
