---
date: 2026-06-17
type: explanation
tags: [documentation, explanation, phase1, overview]
ai-first: true
description: "Sơ đồ tổng quan toàn bộ hệ thống & luồng dữ liệu tổng hợp dựa trên mã nguồn"
---
## For future Claude
This note provides the system complete overview map, detailing the sequential flow of bootstrapping, the event loop, strategies, and external API infrastructure.

# Sơ đồ Tổng quan Toàn bộ Hệ thống

Dưới đây là sơ đồ chi tiết biểu diễn toàn cảnh hệ thống:

![[../diagram/system_complete_overview.svg]]

👉 **[[../diagram/system_complete_overview.excalidraw|Mở bản vẽ Excalidraw để chỉnh sửa]]**

---

## 1. Vai trò Kiến trúc (Architectural Role)
Hệ thống được thiết kế theo mô hình **Kiến trúc phân lớp (Layered Architecture)** bất đồng bộ, chia thành 5 phân lớp rõ rệt từ ngoài vào trong:
1. **Lớp Giao diện & Điều phối (CLI & Main Loop)**: [main.py](file:///home/baudui/Downloads/llm/main.py) và [src/cli/main_loop.py](file:///home/baudui/Downloads/llm/src/cli/main_loop.py) làm nhiệm vụ vẽ banner giao diện, nhận input từ người dùng không nghẽn luồng và hiển thị dữ liệu trả về theo thời gian thực (stream). Các hàm giao diện CLI (`print_banner`, `print_turn_stats`) được đặt tập trung trong [src/cli/terminal.py](file:///home/baudui/Downloads/llm/src/cli/terminal.py).
2. **Lớp Cầu nối Client (Strategy/Bridge Layer)**: [src/llm/client.py](file:///home/baudui/Downloads/llm/src/llm/client.py) (`LLMClient`) đóng vai trò là Client điều hướng Strategy Pattern, lựa chọn connector phù hợp dựa trên cấu hình mà không làm lộ chi tiết kết nối mạng cho các lớp bên trên. Hàm `stream_chat()` độc lập cũng được định nghĩa inline trong cùng module này.
3. **Lớp Kết nối Dịch vụ (Connector Layer)**: 
   * [src/llm/cloud/gemini.py](file:///home/baudui/Downloads/llm/src/llm/cloud/gemini.py) (`GeminiCloudConnector`) kết nối qua giao thức HTTPS SSE với Google Gemini API. Tất cả phương thức (`send_message`, `stream_chat_async`) được định nghĩa inline trong class.
   * [src/llm/local/openai_compatible.py](file:///home/baudui/Downloads/llm/src/llm/local/openai_compatible.py) (`LocalLLMConnector`) kết nối qua HTTP REST với máy chủ Local LLM chạy cục bộ (Ollama/vLLM). Tất cả phương thức được định nghĩa inline trong class.
4. **Lớp Quản lý Lịch sử (Memory Layer)**: [src/core/memory.py](file:///home/baudui/Downloads/llm/src/core/memory.py) (`ChatHistory`) lưu giữ lịch sử trò chuyện trong RAM, đồng bộ xuống đĩa dưới dạng `chat_history.json`, và cung cấp các hàm định dạng tin nhắn chuẩn hóa cho từng loại API khác nhau. Phương thức `get_gemini_messages()` trả về cấu trúc `{"text": msg["content"]}` trong `parts`.
5. **Lớp Tiện ích & Đo lường (Utility & Statistics Layer)**: [src/utils/helpers.py](file:///home/baudui/Downloads/llm/src/utils/helpers.py) chứa các hàm tiện ích inline gồm `ainput()` (nhập liệu phi chặn), `count_tokens_tiktoken()` (đếm token offline) và `calculate_cost()` (tính chi phí USD).

---

## 2. Liên kết Mã nguồn (Source Code Mapping)
Sơ đồ tổng quan liên kết chặt chẽ các thành phần mã nguồn sau:
* **Khởi chạy**: [main.py](file:///home/baudui/Downloads/llm/main.py) -> `asyncio.run(main_async())`
* **CLI Loop & Trạng thái**: [src/cli/main_loop.py](file:///home/baudui/Downloads/llm/src/cli/main_loop.py) -> Hàm `main_async()` điều phối vòng lặp `while True`.
* **Khởi tạo Strategy**: [src/llm/initialize.py](file:///home/baudui/Downloads/llm/src/llm/initialize.py) -> Quyết định khởi tạo `use_local` dựa trên `.env`.
* **Đo lường & Chi phí**: [src/cli/terminal.py](file:///home/baudui/Downloads/llm/src/cli/terminal.py) -> Hàm `print_turn_stats()` lấy dữ liệu token thực tế từ API hoặc gọi helper để đếm token và ước tính chi phí.

---

## 3. Luồng dữ liệu tổng quát (End-to-End Data Flow)
1. **Bootstrapping**: Hệ thống nạp cấu hình qua `load_dotenv()` tại các entry points, gọi `initialize_client()` từ [src/llm/initialize.py](file:///home/baudui/Downloads/llm/src/llm/initialize.py) để khởi tạo `LLMClient` cùng với connector tương ứng (`LocalLLMConnector` hoặc `GeminiCloudConnector`) và khởi tạo vùng nhớ `ChatHistory`.
2. **Waiting for Input**: Chương trình sử dụng hàm helper `await ainput(prompt)` từ [src/utils/helpers.py](file:///home/baudui/Downloads/llm/src/utils/helpers.py) (bọc `asyncio.to_thread(input, ...)`) để nhận input từ người dùng mà không chặn Event Loop của Luồng chính (Main Thread).
3. **Execution & Routing**: 
   * Tin nhắn của người dùng được đẩy vào `ChatHistory` thông qua `add_user_message()`.
   * Lớp `LLMClient` gọi phương thức `stream_chat_async()` (inline trong [src/llm/client.py](file:///home/baudui/Downloads/llm/src/llm/client.py)) để điều hướng yêu cầu đến Connector tương ứng.
4. **Streaming & Token Extracting**:
   * Connector thiết lập kết nối mạng qua `httpx.AsyncClient().stream(...)` để nhận dòng dữ liệu SSE từ API.
   * Khi nhận được các chunk chữ, chúng lập tức được đẩy về giao diện điều khiển để in ra màn hình console bằng `print(chunk, end="", flush=True)`.
   * Ở chunk cuối cùng, Connector trích xuất thông tin `usageMetadata` (tổng số token tiêu thụ thực tế) và lưu vào `history.last_usage_metadata`.
5. **Statistics Reporting**: Sau khi hoàn thành stream, `print_turn_stats()` từ [src/cli/terminal.py](file:///home/baudui/Downloads/llm/src/cli/terminal.py) được gọi để tính toán và in bảng thống kê chi tiết lượt chat ra CLI.
