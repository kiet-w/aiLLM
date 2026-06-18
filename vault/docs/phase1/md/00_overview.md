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
1. **Lớp Giao diện & Điều phối (CLI & Main Loop)**: [main.py](file:///home/baudui/Downloads/llm/main.py) và [src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) làm nhiệm vụ vẽ banner giao diện, nhận input từ người dùng không nghẽn luồng và hiển thị dữ liệu trả về theo thời gian thực (stream).
2. **Lớp Cầu nối Client (Strategy/Bridge Layer)**: [src/models/llm_client/__init__.py](file:///home/baudui/Downloads/llm/src/models/llm_client/__init__.py) (`GeminiClient`) đóng vai trò là Client điều hướng Strategy Pattern, lựa chọn connector phù hợp dựa trên cấu hình mà không làm lộ chi tiết kết nối mạng cho các lớp bên trên.
3. **Lớp Kết nối Dịch vụ (Connector Layer)**: 
   * [src/models/gemini_cloud/](file:///home/baudui/Downloads/llm/src/models/gemini_cloud/) (`GeminiCloudConnector`) kết nối qua giao thức HTTPS SSE với Google Gemini API.
   * [src/models/local_llm/](file:///home/baudui/Downloads/llm/src/models/local_llm/) (`LocalLLMConnector`) kết nối qua HTTP REST với máy chủ Local LLM chạy cục bộ (Ollama/vLLM).
4. **Lớp Quản lý Lịch sử (Memory Layer)**: [src/agent/memory/](file:///home/baudui/Downloads/llm/src/agent/memory/) (`ChatHistory`) lưu giữ lịch sử trò chuyện trong RAM, đồng bộ xuống đĩa dưới dạng `chat_history.json`, và cung cấp các hàm định dạng tin nhắn chuẩn hóa cho từng loại API khác nhau.
5. **Lớp Tiện ích & Đo lường (Utility & Statistics Layer)**: [src/utils/helpers/](file:///home/baudui/Downloads/llm/src/utils/helpers/) thực hiện các tính toán đo lường token (`count_tokens_tiktoken.py`) và chi phí (`calculate_cost.py`).

---

## 2. Liên kết Mã nguồn (Source Code Mapping)
Sơ đồ tổng quan liên kết chặt chẽ các thành phần mã nguồn sau:
* **Khởi chạy**: [main.py](file:///home/baudui/Downloads/llm/main.py) -> `asyncio.run(main_async())`
* **CLI Loop & Trạng thái**: [src/agent/executor/main_async.py](file:///home/baudui/Downloads/llm/src/agent/executor/main_async.py) -> Hàm `main_async()` điều phối vòng lặp `while True`.
* **Khởi tạo Strategy**: [src/agent/executor/initialize_client.py](file:///home/baudui/Downloads/llm/src/agent/executor/initialize_client.py) -> Quyết định khởi tạo `use_local` dựa trên `.env`.
* **Đo lường & Chi phí**: [src/utils/cli_helper/print_turn_stats.py](file:///home/baudui/Downloads/llm/src/utils/cli_helper/print_turn_stats.py) -> Lấy dữ liệu token thực tế từ API hoặc gọi helper để đếm token và ước tính chi phí.

---

## 3. Luồng dữ liệu tổng quát (End-to-End Data Flow)
1. **Bootstrapping**: Hệ thống nạp cấu hình qua `load_dotenv()` tại các entry points, gọi `initialize_client` để khởi tạo `GeminiClient` cùng với connector tương ứng (`LocalLLMConnector` hoặc `GeminiCloudConnector`) và khởi tạo vùng nhớ `ChatHistory`.
2. **Waiting for Input**: Chương trình sử dụng `asyncio.to_thread(input, ...)` để nhận input từ người dùng mà không chặn Event Loop của Luồng chính (Main Thread).
3. **Execution & Routing**: 
   * Tin nhắn của người dùng được đẩy vào `ChatHistory` thông qua `add_user_message()`.
   * Lớp `GeminiClient` gọi phương thức `stream_chat_async` để điều hướng yêu cầu đến Connector tương ứng.
4. **Streaming & Token Extracting**:
   * Connector thiết lập kết nối mạng qua `httpx.AsyncClient().stream(...)` để nhận dòng dữ liệu SSE từ API.
   * Khi nhận được các chunk chữ, chúng lập tức được đẩy về giao diện điều khiển để in ra màn hình console bằng `print(chunk, end="", flush=True)`.
   * Ở chunk cuối cùng, Connector trích xuất thông tin `usageMetadata` (tổng số token tiêu thụ thực tế) và lưu vào `ChatHistory.last_usage_metadata`.
5. **Statistics Reporting**: Sau khi hoàn thành stream, `print_turn_stats()` được gọi để tính toán và in bảng thống kê chi tiết lượt chat ra CLI.
